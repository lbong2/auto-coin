"""Backtest engine."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

import ccxt
import pandas as pd

from config import settings
from core.risk_manager import calc_position_size, validate_entry
from core.strategy import ExitReason, Signal, analyze_signal, check_exit_signal
from data.indicators import add_indicators_1h, add_indicators_4h


@dataclass
class Trade:
    timestamp: str
    side: str
    entry_price: float
    quantity: float
    sl_price: float
    tp_price: float
    exit_price: float = 0.0
    exit_timestamp: str = ""
    pnl: float = 0.0
    fee: float = 0.0
    exit_reason: str = ""
    status: str = "OPEN"
    confirm_delay_bars: int = 0
    confirm_slippage_atr: float = 0.0


@dataclass
class BacktestResult:
    trades: list[Trade] = field(default_factory=list)
    equity_curve: list[dict] = field(default_factory=list)
    initial_balance: float = 0.0
    final_balance: float = 0.0
    confirm_delay_bars: list[int] = field(default_factory=list)
    confirm_slippage_atr: list[float] = field(default_factory=list)
    requested_days: int = 0
    effective_bars: int = 0
    source_1h_bars: int = 0
    source_4h_bars: int = 0
    data_start: str = ""
    data_end: str = ""


class BacktestEngine:
    def __init__(self, days: int = settings.BACKTEST_DAYS):
        self.days = days
        self.balance = settings.INITIAL_BALANCE
        self.peak_balance = self.balance
        self.position: Trade | None = None
        self.trades: list[Trade] = []
        self.equity_curve: list[dict] = []
        self.confirm_delay_bars: list[int] = []
        self.confirm_slippage_atr: list[float] = []
        self._confirm_anchor: dict | None = None
        self.daily_pnl = 0.0
        self.current_date: str = ""

    @staticmethod
    def _entry_price_from_close(side: str, close: float) -> float:
        if side == Signal.LONG.value:
            return close * (1 - settings.LIMIT_OFFSET_PCT)
        return close * (1 + settings.LIMIT_OFFSET_PCT)

    def _update_confirm_anchor(self, signal_info, latest: pd.Series, idx_1h: int):
        if int(getattr(signal_info, "confirm_bars", 0)) <= 0:
            self._confirm_anchor = None
            return

        trigger_side = signal_info.trigger_signal.value
        if trigger_side not in (Signal.LONG.value, Signal.SHORT.value):
            self._confirm_anchor = None
            return

        if signal_info.confirm_state == "PENDING":
            if self._confirm_anchor is not None and self._confirm_anchor.get("side") == trigger_side:
                return

            close = float(latest.get("close", float("nan")))
            atr = float(latest.get("atr", float("nan")))
            if pd.isna(close) or pd.isna(atr) or close <= 0 or atr <= 0:
                self._confirm_anchor = None
                return

            self._confirm_anchor = {
                "side": trigger_side,
                "idx": idx_1h,
                "entry": self._entry_price_from_close(trigger_side, close),
                "atr": atr,
            }
            return

        if signal_info.confirm_state not in ("CONFIRMED",):
            self._confirm_anchor = None

    def _consume_confirm_slippage(self, side: str, entry_price: float, idx_1h: int) -> tuple[int, float]:
        anchor = self._confirm_anchor
        if anchor is None or anchor.get("side") != side:
            return 0, 0.0

        try:
            trigger_entry = float(anchor["entry"])
            trigger_atr = float(anchor["atr"])
            trigger_idx = int(anchor["idx"])
        except (KeyError, TypeError, ValueError):
            self._confirm_anchor = None
            return 0, 0.0

        self._confirm_anchor = None
        if trigger_atr <= 0:
            return 0, 0.0

        delay_bars = max(0, idx_1h - trigger_idx)
        if side == Signal.LONG.value:
            slippage_atr = (entry_price - trigger_entry) / trigger_atr
        else:
            slippage_atr = (trigger_entry - entry_price) / trigger_atr

        self.confirm_delay_bars.append(delay_bars)
        self.confirm_slippage_atr.append(float(slippage_atr))
        return delay_bars, float(slippage_atr)

    def fetch_ohlcv(self, timeframe: str, since_ms: int) -> pd.DataFrame:
        """Fetch OHLCV from Bybit public API."""
        exchange = ccxt.bybit({"enableRateLimit": True})
        all_data = []
        limit = 1000

        since = since_ms
        while True:
            candles = exchange.fetch_ohlcv(settings.SYMBOL, timeframe, since=since, limit=limit)
            if not candles:
                break
            all_data.extend(candles)
            since = candles[-1][0] + 1
            if len(candles) < limit:
                break

        df = pd.DataFrame(all_data, columns=["timestamp", "open", "high", "low", "close", "volume"])
        if df.empty:
            return df

        df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
        df = df.drop_duplicates(subset="timestamp").sort_values("timestamp").reset_index(drop=True)
        return df

    def _empty_result(self, source_1h_bars: int, source_4h_bars: int) -> BacktestResult:
        return BacktestResult(
            trades=[],
            equity_curve=[],
            initial_balance=settings.INITIAL_BALANCE,
            final_balance=settings.INITIAL_BALANCE,
            confirm_delay_bars=[],
            confirm_slippage_atr=[],
            requested_days=self.days,
            effective_bars=0,
            source_1h_bars=source_1h_bars,
            source_4h_bars=source_4h_bars,
        )

    def run(self) -> BacktestResult:
        """Run backtest."""
        now = datetime.now(timezone.utc)
        since_ms = int((now - timedelta(days=self.days + 60)).timestamp() * 1000)

        print(f"데이터 수집 중... (최근 {self.days}일 + 지표 워밍업 60일)")
        df_1h_raw = self.fetch_ohlcv("1h", since_ms)
        df_4h_raw = self.fetch_ohlcv("4h", since_ms)
        print(f"  1H 봉: {len(df_1h_raw)}개, 4H 봉: {len(df_4h_raw)}개")

        if df_1h_raw.empty or df_4h_raw.empty:
            print("Warning: empty OHLCV dataset, skipping simulation.")
            return self._empty_result(len(df_1h_raw), len(df_4h_raw))

        # Calculate indicators.
        df_1h = add_indicators_1h(df_1h_raw)
        df_4h = add_indicators_4h(df_4h_raw)

        # Requested window.
        start_time = now - timedelta(days=self.days)
        df_1h_bt = df_1h[df_1h["timestamp"] >= start_time].copy()

        # Fallback when requested window has no overlap with available candles.
        if df_1h_bt.empty:
            requested_bars = max(1, int(self.days) * 24)
            df_1h_bt = df_1h.tail(requested_bars).copy()
            if df_1h_bt.empty:
                print("Warning: no 1H candles available after indicator warmup.")
                return self._empty_result(len(df_1h), len(df_4h))
            print(
                f"Requested window ({self.days}d) not available; "
                f"fallback to latest {len(df_1h_bt)} 1H candles."
            )

        print(f"백테스트 시작: {df_1h_bt.iloc[0]['timestamp']} ~ {df_1h_bt.iloc[-1]['timestamp']}")
        print(f"시뮬레이션 봉 수: {len(df_1h_bt)}개\n")

        self.balance = settings.INITIAL_BALANCE
        self.peak_balance = self.balance
        self.confirm_delay_bars = []
        self.confirm_slippage_atr = []
        self._confirm_anchor = None

        for i in range(len(df_1h_bt)):
            idx_1h = df_1h.index[df_1h["timestamp"] == df_1h_bt.iloc[i]["timestamp"]][0]
            ts = df_1h_bt.iloc[i]["timestamp"]

            # Reset daily pnl on date change.
            date_str = str(ts.date())
            if date_str != self.current_date:
                self.daily_pnl = 0.0
                self.current_date = date_str

            # 4H candles up to current 1H timestamp.
            df_4h_slice = df_4h[df_4h["timestamp"] <= ts]
            if len(df_4h_slice) < settings.EMA_TREND:
                continue

            # 1H candles up to current timestamp.
            df_1h_slice = df_1h.iloc[: idx_1h + 1]
            if len(df_1h_slice) < settings.EMA_SLOW:
                continue

            # Exit check when position exists.
            if self.position is not None:
                exit_reason, exit_price = check_exit_signal(
                    self.position.side,
                    self.position.entry_price,
                    self.position.sl_price,
                    self.position.tp_price,
                    df_1h_slice,
                    check_bar_hl=True,
                )
                if exit_reason != ExitReason.NONE:
                    self._close_position(exit_price, exit_reason.value, str(ts))

            # Entry check when no position.
            if self.position is None:
                signal_info = analyze_signal(df_1h_slice, df_4h_slice)
                self._update_confirm_anchor(signal_info, df_1h_slice.iloc[-1], idx_1h)
                signal = signal_info.signal
                if signal != Signal.HOLD:
                    self._try_entry(signal, df_1h_slice, str(ts), idx_1h)

            # Equity curve.
            unrealized = self._calc_unrealized(df_1h_bt.iloc[i]["close"])
            self.equity_curve.append(
                {
                    "timestamp": str(ts),
                    "balance": self.balance,
                    "equity": self.balance + unrealized,
                }
            )

        # Force close at the end.
        if self.position is not None:
            last_close = df_1h_bt.iloc[-1]["close"]
            self._close_position(last_close, "END", str(df_1h_bt.iloc[-1]["timestamp"]))

        return BacktestResult(
            trades=self.trades,
            equity_curve=self.equity_curve,
            initial_balance=settings.INITIAL_BALANCE,
            final_balance=self.balance,
            confirm_delay_bars=self.confirm_delay_bars,
            confirm_slippage_atr=self.confirm_slippage_atr,
            requested_days=self.days,
            effective_bars=len(df_1h_bt),
            source_1h_bars=len(df_1h),
            source_4h_bars=len(df_4h),
            data_start=str(df_1h_bt.iloc[0]["timestamp"]),
            data_end=str(df_1h_bt.iloc[-1]["timestamp"]),
        )

    def _try_entry(self, signal: Signal, df_1h: pd.DataFrame, timestamp: str, idx_1h: int):
        """Try entry."""
        latest = df_1h.iloc[-1]
        atr = latest["atr"]
        close = latest["close"]

        if pd.isna(atr) or atr <= 0:
            return

        # Risk check.
        recent_results = [t.pnl > 0 for t in self.trades[-10:]]
        risk = validate_entry(self.balance, self.peak_balance, self.daily_pnl, recent_results)
        if not risk.allowed:
            return

        # Position sizing.
        qty = calc_position_size(self.balance, atr)
        if qty <= 0:
            return

        required_margin = qty * close / settings.LEVERAGE
        if required_margin > self.balance * 0.95:
            return

        # Limit entry simulation.
        if signal == Signal.LONG:
            entry_price = close * (1 - settings.LIMIT_OFFSET_PCT)
            sl = entry_price - atr * settings.ATR_SL_MULTIPLIER
            tp = entry_price + atr * settings.ATR_TP_MULTIPLIER
        else:
            entry_price = close * (1 + settings.LIMIT_OFFSET_PCT)
            sl = entry_price + atr * settings.ATR_SL_MULTIPLIER
            tp = entry_price - atr * settings.ATR_TP_MULTIPLIER

        fee = qty * entry_price * settings.FEE_MAKER
        self.balance -= fee
        confirm_delay_bars, confirm_slippage_atr = self._consume_confirm_slippage(
            signal.value, entry_price, idx_1h
        )

        self.position = Trade(
            timestamp=timestamp,
            side=signal.value,
            entry_price=entry_price,
            quantity=qty,
            sl_price=sl,
            tp_price=tp,
            fee=fee,
            confirm_delay_bars=confirm_delay_bars,
            confirm_slippage_atr=confirm_slippage_atr,
        )

    def _close_position(self, exit_price: float, reason: str, timestamp: str):
        """Close position."""
        pos = self.position
        if pos is None:
            return

        if pos.side == "LONG":
            pnl = (exit_price - pos.entry_price) * pos.quantity
        else:
            pnl = (pos.entry_price - exit_price) * pos.quantity

        fee_rate = settings.FEE_TAKER if reason == "SL" else settings.FEE_MAKER
        exit_fee = pos.quantity * exit_price * fee_rate

        pnl -= exit_fee
        pos.exit_price = exit_price
        pos.exit_timestamp = timestamp
        pos.pnl = round(pnl, 4)
        pos.fee = round(pos.fee + exit_fee, 4)
        pos.exit_reason = reason
        pos.status = "CLOSED"

        self.balance += pnl
        self.daily_pnl += pnl
        self.peak_balance = max(self.peak_balance, self.balance)

        self.trades.append(pos)
        self.position = None

    def _calc_unrealized(self, current_price: float) -> float:
        """Calculate unrealized pnl."""
        if self.position is None:
            return 0.0

        pos = self.position
        if pos.side == "LONG":
            return (current_price - pos.entry_price) * pos.quantity
        return (pos.entry_price - current_price) * pos.quantity
