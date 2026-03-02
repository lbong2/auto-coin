"""텔레그램 알림 모듈"""

import logging

import requests

from config import settings

logger = logging.getLogger(__name__)

TELEGRAM_API_URL = "https://api.telegram.org/bot{token}/sendMessage"


class TelegramNotifier:
    def __init__(self):
        self.token = settings.TELEGRAM_BOT_TOKEN
        self.chat_id = settings.TELEGRAM_CHAT_ID
        self.enabled = bool(self.token and self.chat_id)
        if not self.enabled:
            logger.warning("텔레그램 설정 없음 (TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID). 알림 비활성화.")

    def send_message(self, text: str):
        """텔레그램 메시지 전송"""
        if not self.enabled:
            return
        try:
            url = TELEGRAM_API_URL.format(token=self.token)
            resp = requests.post(
                url,
                json={"chat_id": self.chat_id, "text": text, "parse_mode": "HTML"},
                timeout=10,
            )
            if not resp.ok:
                logger.warning(f"텔레그램 전송 실패: {resp.status_code} {resp.text}")
        except Exception as e:
            logger.warning(f"텔레그램 전송 에러: {e}")

    def notify_entry(
        self,
        side: str,
        price: float,
        qty: float,
        sl: float,
        tp: float,
        balance: float,
    ):
        """진입 알림"""
        emoji = "\U0001f7e2" if side == "LONG" else "\U0001f534"
        sl_pct = abs(sl - price) / price * 100
        tp_pct = abs(tp - price) / price * 100
        text = (
            f"{emoji} <b>{side} 진입</b> | ETHUSDT\n"
            f"━━━━━━━━━━━━━━━\n"
            f"진입가: ${price:,.2f}\n"
            f"수량: {qty} ETH\n"
            f"레버리지: {settings.LEVERAGE}x\n"
            f"SL: ${sl:,.2f} (-{sl_pct:.2f}%)\n"
            f"TP: ${tp:,.2f} (+{tp_pct:.2f}%)\n"
            f"━━━━━━━━━━━━━━━\n"
            f"잔고: ${balance:,.2f}"
        )
        self.send_message(text)

    def notify_exit(
        self,
        side: str,
        entry_price: float,
        exit_price: float,
        pnl: float,
        fee: float,
        reason: str,
        balance: float,
    ):
        """청산 알림"""
        emoji = "\u2705" if pnl > 0 else "\u274c"
        pnl_pct = pnl / balance * 100 if balance > 0 else 0
        text = (
            f"{emoji} <b>{side} 청산</b> | ETHUSDT\n"
            f"━━━━━━━━━━━━━━━\n"
            f"진입가: ${entry_price:,.2f} → 청산가: ${exit_price:,.2f}\n"
            f"PnL: ${pnl:+,.2f} ({pnl_pct:+.2f}%)\n"
            f"수수료: ${fee:,.2f}\n"
            f"청산 사유: {reason}\n"
            f"━━━━━━━━━━━━━━━\n"
            f"잔고: ${balance:,.2f}"
        )
        self.send_message(text)

    def notify_daily_report(
        self,
        date: str,
        total_trades: int,
        wins: int,
        losses: int,
        pnl: float,
        fees: float,
        balance: float,
        total_return: float,
    ):
        """일일 리포트"""
        win_rate = wins / total_trades * 100 if total_trades > 0 else 0
        pnl_pct = pnl / balance * 100 if balance > 0 else 0
        text = (
            f"\U0001f4ca <b>일일 리포트</b> | {date}\n"
            f"━━━━━━━━━━━━━━━\n"
            f"총 거래: {total_trades}회 (승 {wins} / 패 {losses})\n"
            f"승률: {win_rate:.0f}%\n"
            f"일일 PnL: ${pnl:+,.2f} ({pnl_pct:+.2f}%)\n"
            f"수수료 합계: ${fees:,.2f}\n"
            f"━━━━━━━━━━━━━━━\n"
            f"현재 잔고: ${balance:,.2f}\n"
            f"총 수익률: {total_return:+.2f}%"
        )
        self.send_message(text)

    def notify_error(self, message: str):
        """에러 알림"""
        text = f"\u26a0\ufe0f <b>봇 에러</b>\n━━━━━━━━━━━━━━━\n{message}"
        self.send_message(text)

    def notify_bot_start(self, env: str, balance: float):
        """봇 시작 알림"""
        text = (
            f"\U0001f680 <b>봇 시작</b> ({env})\n"
            f"━━━━━━━━━━━━━━━\n"
            f"심볼: {settings.SYMBOL}\n"
            f"레버리지: {settings.LEVERAGE}x\n"
            f"잔고: ${balance:,.2f}"
        )
        self.send_message(text)

    def notify_bot_stop(self):
        """봇 종료 알림"""
        self.send_message("\U0001f6d1 <b>봇 종료</b>")
