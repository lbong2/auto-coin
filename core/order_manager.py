"""주문 관리 - 진입/청산/미체결 처리"""

import logging
from datetime import datetime, timezone

from config import settings
from core.exchange import Exchange
from core.strategy import Signal
from data import database as db

logger = logging.getLogger(__name__)


class OrderManager:
    def __init__(self, exchange: Exchange, notifier=None):
        self.exchange = exchange
        self.notifier = notifier
        self.pending_order_id: str | None = None
        self.pending_order_bars: int = 0
        self.current_trade_id: int | None = None

    def place_entry_order(
        self, signal: Signal, close_price: float, qty: float, sl: float, tp: float
    ) -> bool:
        """진입 Limit 주문 생성"""
        if signal == Signal.LONG:
            price = round(close_price * (1 - settings.LIMIT_OFFSET_PCT), 2)
            side = "buy"
        else:
            price = round(close_price * (1 + settings.LIMIT_OFFSET_PCT), 2)
            side = "sell"

        if settings.DRY_RUN:
            logger.info(
                f"[DRY_RUN] {signal.value} 진입: {qty} ETH @ ${price:.2f} "
                f"(SL=${sl:.2f}, TP=${tp:.2f}) → 주문 생략"
            )
            return False

        try:
            order = self.exchange.create_limit_order(side, qty, price)
            self.pending_order_id = order["id"]
            self.pending_order_bars = 0

            # DB에 거래 기록 (OPEN 상태)
            self.current_trade_id = db.save_trade({
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "side": signal.value,
                "entry_price": price,
                "quantity": qty,
                "leverage": settings.LEVERAGE,
                "sl_price": sl,
                "tp_price": tp,
                "order_id": order["id"],
            })

            logger.info(
                f"{signal.value} 진입 주문: {qty} ETH @ ${price:.2f} "
                f"(SL=${sl:.2f}, TP=${tp:.2f})"
            )
            if self.notifier:
                balance = self.exchange.get_balance()
                self.notifier.notify_entry(signal.value, price, qty, sl, tp, balance)
            return True
        except Exception as e:
            logger.error(f"진입 주문 실패: {e}")
            return False

    def check_pending_order(self) -> str:
        """미체결 주문 상태 체크. 반환: 'filled', 'pending', 'canceled', 'none'"""
        if not self.pending_order_id:
            return "none"

        status = self.exchange.get_order_status(self.pending_order_id)

        if status == "closed":
            # 체결됨 → SL/TP 설정
            trade = db.get_open_trade()
            if trade:
                self._set_sl_tp(trade)
            self.pending_order_id = None
            self.pending_order_bars = 0
            logger.info("진입 주문 체결 완료")
            return "filled"

        if status == "canceled" or status == "not_found":
            self._cancel_pending()
            return "canceled"

        # 미체결 상태
        self.pending_order_bars += 1
        if self.pending_order_bars >= settings.UNFILLED_CANCEL_BARS:
            logger.info(f"미체결 {self.pending_order_bars}봉 경과 → 주문 취소")
            self.exchange.cancel_order(self.pending_order_id)
            self._cancel_pending()
            return "canceled"

        logger.info(f"주문 대기 중 ({self.pending_order_bars}/{settings.UNFILLED_CANCEL_BARS}봉)")
        return "pending"

    def handle_exit(self, position: dict, exit_reason: str):
        """포지션 청산 (Market 주문)"""
        side = "sell" if position["side"] == "LONG" else "buy"
        qty = position["size"]

        if settings.DRY_RUN:
            logger.info(
                f"[DRY_RUN] {exit_reason} 청산: {qty} ETH "
                f"({position['side']} @ ${position['entry_price']:.2f}) → 주문 생략"
            )
            return False

        try:
            order = self.exchange.create_market_order(side, qty)
            exit_price = float(order.get("average", 0) or order.get("price", 0))

            # PnL 계산
            if position["side"] == "LONG":
                pnl = (exit_price - position["entry_price"]) * qty
            else:
                pnl = (position["entry_price"] - exit_price) * qty

            fee = qty * exit_price * settings.FEE_TAKER

            # DB 업데이트
            if self.current_trade_id:
                db.close_trade(self.current_trade_id, exit_price, pnl - fee, fee, exit_reason)
                self.current_trade_id = None

            logger.info(
                f"{exit_reason} 청산: {qty} ETH @ ${exit_price:.2f} "
                f"PnL=${pnl - fee:+.2f}"
            )
            if self.notifier:
                balance = self.exchange.get_balance()
                self.notifier.notify_exit(
                    position["side"], position["entry_price"],
                    exit_price, pnl - fee, fee, exit_reason, balance,
                )
            return True
        except Exception as e:
            logger.error(f"청산 실패: {e}")
            return False

    def sync_state(self):
        """봇 재시작 시 상태 동기화 (DB ↔ 거래소 교차검증)"""
        open_trade = db.get_open_trade()
        position = self.exchange.get_position()

        if open_trade:
            self.current_trade_id = open_trade["id"]
            order_id = open_trade.get("order_id", "")

            if position:
                # DB에 OPEN 거래 + 거래소에 포지션 있음 → SL/TP 재설정
                logger.info(
                    f"포지션 복구: {position['side']} {position['size']} ETH "
                    f"@ ${position['entry_price']:.2f}"
                )
                self._set_sl_tp(open_trade)
                logger.info("SL/TP 재설정 완료")
            else:
                # DB에 OPEN 거래 있지만 거래소에 포지션 없음
                if order_id:
                    status = self.exchange.get_order_status(order_id)
                    if status == "open":
                        # 아직 미체결 주문
                        self.pending_order_id = order_id
                        logger.info(f"미체결 주문 복구: {order_id}")
                    elif status == "closed":
                        # 체결 후 청산됨 → EXCHANGE_CLOSED 처리 (main.py에서 사후정산)
                        logger.info(
                            "주문 체결 후 거래소에서 청산됨 (SL/TP) → "
                            "다음 사이클에서 사후정산 처리"
                        )
                    else:
                        # 취소된 주문 → DB 정리
                        db.close_trade(open_trade["id"], 0, 0, 0, "CANCELED")
                        self.current_trade_id = None
                        logger.info("취소된 주문 정리 완료")
                else:
                    # order_id 없는 OPEN 거래 → 비정상, 정리
                    db.close_trade(open_trade["id"], 0, 0, 0, "CANCELED")
                    self.current_trade_id = None
                    logger.warning("order_id 없는 열린 거래 정리")

        elif position:
            # DB에 OPEN 거래 없지만 거래소에 포지션 있음 → 미추적 포지션
            logger.warning(
                f"DB에 없는 거래소 포지션 발견: {position['side']} "
                f"{position['size']} ETH @ ${position['entry_price']:.2f} "
                "→ 수동 확인 필요"
            )

    def _set_sl_tp(self, trade: dict, _max_retries: int = 2):
        """체결된 거래에 SL/TP 설정 (실패 시 재시도 → 최종 실패 시 포지션 청산)"""
        import time as _time

        last_error = None
        for attempt in range(1, _max_retries + 1):
            try:
                self.exchange.set_sl_tp(
                    sl_price=trade["sl_price"],
                    tp_price=trade["tp_price"],
                    side=trade["side"].lower(),
                    qty=trade["quantity"],
                )
                if attempt > 1:
                    logger.info(f"SL/TP 설정 성공 (재시도 {attempt}/{_max_retries})")
                return  # 성공
            except Exception as e:
                last_error = e
                logger.warning(
                    f"SL/TP 설정 실패 (시도 {attempt}/{_max_retries}): {e}"
                )
                if attempt < _max_retries:
                    _time.sleep(1)

        # 모든 재시도 실패 → fail-safe: 포지션 즉시 시장가 청산
        logger.critical(
            f"SL/TP 설정 최종 실패: {last_error} → "
            "무방비 포지션 방지를 위해 즉시 시장가 청산 시도"
        )
        if self.notifier:
            self.notifier.notify_error(
                f"⚠️ SL/TP 설정 실패 → 포지션 강제 청산: {last_error}"
            )
        try:
            close_side = "sell" if trade["side"].upper() == "LONG" else "buy"
            self.exchange.create_market_order(close_side, trade["quantity"])
            logger.info("Fail-safe 시장가 청산 완료")
            if self.current_trade_id:
                db.close_trade(
                    self.current_trade_id, 0, 0, 0, "SL_TP_FAILSAFE"
                )
                self.current_trade_id = None
        except Exception as close_err:
            logger.critical(
                f"Fail-safe 청산마저 실패: {close_err} → 수동 개입 필요!"
            )
            if self.notifier:
                self.notifier.notify_error(
                    f"🚨 CRITICAL: 포지션 청산도 실패! 수동 개입 필요: {close_err}"
                )

    def _cancel_pending(self):
        """미체결 주문 정리"""
        if self.current_trade_id:
            db.close_trade(self.current_trade_id, 0, 0, 0, "UNFILLED")
            self.current_trade_id = None
        self.pending_order_id = None
        self.pending_order_bars = 0

    @property
    def has_pending_order(self) -> bool:
        return self.pending_order_id is not None
