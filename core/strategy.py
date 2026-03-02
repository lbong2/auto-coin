"""Trading signal module.

MVP01 + P1 + P1.5:
- Score-based entries (LONG/SHORT)
- ADX lock
- EMA slope/gap filter
- P1 volume/regime/confirmation filter
- P1.5 CHOP score-min gate
- P2 dynamic confirmation policy
- Soft stop support for exit
"""

from dataclasses import dataclass
from enum import Enum

import pandas as pd

from config import settings


class Signal(Enum):
    LONG = "LONG"
    SHORT = "SHORT"
    HOLD = "HOLD"


class ExitReason(Enum):
    SL = "SL"
    TP = "TP"
    SOFT_STOP = "SOFT_STOP"
    SIGNAL = "SIGNAL"
    RSI_EXTREME = "RSI_EXTREME"
    NONE = "NONE"


@dataclass
class SignalAnalysis:
    signal: Signal
    trigger_signal: Signal
    long_score: int
    short_score: int
    long_score_min: int
    short_score_min: int
    adx: float
    ema_gap_pct: float
    ema_fast_slope_pct: float
    ema_slow_slope_pct: float
    volume_ratio: float
    atr_expand_ratio: float
    regime: str
    confirm_mode: str
    confirm_bars: int
    confirm_state: str
    blockers: tuple[str, ...]


@dataclass
class _BaseEval:
    ok: bool
    long_score: int
    short_score: int
    long_score_min: int
    short_score_min: int
    long_ready: bool
    short_ready: bool
    adx: float
    ema_gap_pct: float
    ema_fast_slope_pct: float
    ema_slow_slope_pct: float
    volume_ratio: float
    atr_expand_ratio: float
    regime: str
    blockers: tuple[str, ...]


def _pct_change(current: float, previous: float) -> float:
    if previous == 0:
        return 0.0
    return (current - previous) / abs(previous)


def _fail_eval(*blockers: str) -> _BaseEval:
    return _BaseEval(
        ok=False,
        long_score=0,
        short_score=0,
        long_score_min=settings.SIGNAL_SCORE_LONG_MIN,
        short_score_min=settings.SIGNAL_SCORE_SHORT_MIN,
        long_ready=False,
        short_ready=False,
        adx=float("nan"),
        ema_gap_pct=float("nan"),
        ema_fast_slope_pct=float("nan"),
        ema_slow_slope_pct=float("nan"),
        volume_ratio=float("nan"),
        atr_expand_ratio=float("nan"),
        regime="UNKNOWN",
        blockers=tuple(blockers),
    )


def _pick_4h_row(df_4h: pd.DataFrame, ts) -> pd.Series | None:
    if df_4h.empty:
        return None
    if ts is None or "timestamp" not in df_4h.columns:
        return df_4h.iloc[-1]

    try:
        sliced = df_4h[df_4h["timestamp"] <= ts]
    except Exception:
        return df_4h.iloc[-1]

    if sliced.empty:
        return None
    return sliced.iloc[-1]


def _evaluate_at_index(df_1h: pd.DataFrame, df_4h: pd.DataFrame, idx: int) -> _BaseEval:
    if df_1h.empty:
        return _fail_eval("NO_DATA")

    lookback = max(1, int(settings.EMA_SLOPE_LOOKBACK))
    pos = idx if idx >= 0 else len(df_1h) + idx
    if pos < lookback or pos < 0:
        return _fail_eval("WARMUP")

    latest_1h = df_1h.iloc[pos]
    prev_1h = df_1h.iloc[pos - lookback]
    ts = latest_1h.get("timestamp", None)

    latest_4h = _pick_4h_row(df_4h, ts)
    if latest_4h is None:
        return _fail_eval("NO_TREND_DATA")

    price = latest_1h.get("close", float("nan"))
    ema_fast = latest_1h.get("ema_fast", float("nan"))
    ema_slow = latest_1h.get("ema_slow", float("nan"))
    rsi = latest_1h.get("rsi", float("nan"))
    adx = latest_1h.get("adx", float("nan"))
    volume_ratio = latest_1h.get("volume_ratio", float("nan"))
    atr_expand_ratio = latest_1h.get("atr_expand_ratio", float("nan"))
    ema_trend = latest_4h.get("ema_trend", float("nan"))
    prev_ema_fast = prev_1h.get("ema_fast", float("nan"))
    prev_ema_slow = prev_1h.get("ema_slow", float("nan"))

    required = [
        price, ema_fast, ema_slow, rsi, adx, volume_ratio, atr_expand_ratio,
        ema_trend, prev_ema_fast, prev_ema_slow,
    ]
    if any(pd.isna(required)):
        return _fail_eval("NO_INDICATOR")

    ema_fast_slope_pct = _pct_change(float(ema_fast), float(prev_ema_fast))
    ema_slow_slope_pct = _pct_change(float(ema_slow), float(prev_ema_slow))
    ema_gap_pct = abs(float(ema_fast) - float(ema_slow)) / float(price) if price > 0 else float("nan")

    trend_long = price > ema_trend
    trend_short = price < ema_trend
    ema_align_long = ema_fast > ema_slow
    ema_align_short = ema_fast < ema_slow

    slope_long_ok = (
        ema_fast_slope_pct >= settings.EMA_FAST_SLOPE_MIN_PCT
        and ema_slow_slope_pct >= settings.EMA_SLOW_SLOPE_MIN_PCT
    )
    slope_short_ok = (
        ema_fast_slope_pct <= -settings.EMA_FAST_SLOPE_MIN_PCT
        and ema_slow_slope_pct <= -settings.EMA_SLOW_SLOPE_MIN_PCT
    )

    gap_ok = settings.EMA_GAP_MIN_PCT <= ema_gap_pct <= settings.EMA_GAP_MAX_PCT
    adx_ok = adx >= settings.ADX_MIN
    volume_ok = volume_ratio >= settings.VOLUME_RATIO_MIN

    # Keep RSI around the center line while preserving classic bounds.
    rsi_long_ok = max(settings.RSI_LOWER, 50) <= rsi < settings.RSI_UPPER
    rsi_short_ok = settings.RSI_LOWER < rsi <= min(settings.RSI_UPPER, 50)

    regime = (
        "TREND"
        if adx_ok and atr_expand_ratio >= settings.REGIME_ATR_EXPAND_MIN
        else "CHOP"
    )

    long_score = (
        int(ema_align_long)
        + int(slope_long_ok)
        + int(gap_ok)
        + int(rsi_long_ok)
        + int(adx_ok)
        + int(volume_ok)
    )
    short_score = (
        int(ema_align_short)
        + int(slope_short_ok)
        + int(gap_ok)
        + int(rsi_short_ok)
        + int(adx_ok)
        + int(volume_ok)
    )

    if regime == "CHOP" and settings.CHOP_SCORE_PENALTY > 0:
        long_score = max(0, long_score - settings.CHOP_SCORE_PENALTY)
        short_score = max(0, short_score - settings.CHOP_SCORE_PENALTY)

    long_score_min = settings.SIGNAL_SCORE_LONG_MIN
    short_score_min = settings.SIGNAL_SCORE_SHORT_MIN
    if regime == "CHOP":
        if settings.CHOP_SIGNAL_SCORE_LONG_MIN > 0:
            long_score_min = max(long_score_min, settings.CHOP_SIGNAL_SCORE_LONG_MIN)
        if settings.CHOP_SIGNAL_SCORE_SHORT_MIN > 0:
            short_score_min = max(short_score_min, settings.CHOP_SIGNAL_SCORE_SHORT_MIN)

    long_ready = trend_long and adx_ok and long_score >= long_score_min
    short_ready = trend_short and adx_ok and short_score >= short_score_min

    blockers: list[str] = []
    if not adx_ok:
        blockers.append("ADX_LOCK")
    if not volume_ok:
        blockers.append("LOW_VOLUME")
    if not gap_ok:
        blockers.append("GAP_TOO_NARROW" if ema_gap_pct < settings.EMA_GAP_MIN_PCT else "GAP_TOO_WIDE")
    if regime == "CHOP" and settings.CHOP_LOCK_ENABLED:
        blockers.append("CHOP_LOCK")
        long_ready = False
        short_ready = False
    elif regime == "CHOP" and settings.CHOP_SCORE_PENALTY > 0:
        blockers.append("CHOP_PENALTY")
    if regime == "CHOP" and (long_score_min > settings.SIGNAL_SCORE_LONG_MIN or short_score_min > settings.SIGNAL_SCORE_SHORT_MIN):
        blockers.append("CHOP_SCORE_MIN_UP")
    if trend_long and long_score < long_score_min:
        blockers.append("LONG_SCORE_LOW")
    if trend_short and short_score < short_score_min:
        blockers.append("SHORT_SCORE_LOW")
    if not trend_long and not trend_short:
        blockers.append("TREND_NEUTRAL")

    return _BaseEval(
        ok=True,
        long_score=long_score,
        short_score=short_score,
        long_score_min=long_score_min,
        short_score_min=short_score_min,
        long_ready=long_ready,
        short_ready=short_ready,
        adx=float(adx),
        ema_gap_pct=float(ema_gap_pct),
        ema_fast_slope_pct=float(ema_fast_slope_pct),
        ema_slow_slope_pct=float(ema_slow_slope_pct),
        volume_ratio=float(volume_ratio),
        atr_expand_ratio=float(atr_expand_ratio),
        regime=regime,
        blockers=tuple(blockers),
    )


def _is_confirmed(df_1h: pd.DataFrame, df_4h: pd.DataFrame, side: str, bars: int) -> bool:
    check_count = bars + 1
    if len(df_1h) < check_count:
        return False

    for i in range(check_count):
        ev = _evaluate_at_index(df_1h, df_4h, -1 - i)
        if not ev.ok:
            return False
        if side == "LONG" and not ev.long_ready:
            return False
        if side == "SHORT" and not ev.short_ready:
            return False
    return True


def _normalize_confirm_mode() -> str:
    mode = str(getattr(settings, "CONFIRM_MODE", "LEGACY") or "LEGACY").upper().strip()
    if mode in {"LEGACY", "OFF", "CHOP_ONLY", "ATR_EXPAND_ONLY"}:
        return mode
    return "LEGACY"


def _resolve_confirm_bars(ev: _BaseEval) -> tuple[str, int]:
    mode = _normalize_confirm_mode()
    legacy_bars = max(0, int(getattr(settings, "CONFIRM_BARS", 0)))
    trend_bars = max(0, int(getattr(settings, "CONFIRM_BARS_TREND", legacy_bars)))
    chop_bars = max(0, int(getattr(settings, "CONFIRM_BARS_CHOP", legacy_bars)))

    if mode == "OFF":
        return mode, 0
    if mode == "CHOP_ONLY":
        return mode, (chop_bars if ev.regime == "CHOP" else trend_bars)
    if mode == "ATR_EXPAND_ONLY":
        if ev.atr_expand_ratio >= settings.REGIME_ATR_EXPAND_MIN:
            return mode, trend_bars
        return mode, 0
    return mode, legacy_bars


def analyze_signal(df_1h: pd.DataFrame, df_4h: pd.DataFrame) -> SignalAnalysis:
    """Return signal plus diagnostics for logging/analysis."""
    ev = _evaluate_at_index(df_1h, df_4h, -1)

    if not ev.ok:
        confirm_mode = _normalize_confirm_mode()
        return SignalAnalysis(
            signal=Signal.HOLD,
            trigger_signal=Signal.HOLD,
            long_score=ev.long_score,
            short_score=ev.short_score,
            long_score_min=ev.long_score_min,
            short_score_min=ev.short_score_min,
            adx=ev.adx,
            ema_gap_pct=ev.ema_gap_pct,
            ema_fast_slope_pct=ev.ema_fast_slope_pct,
            ema_slow_slope_pct=ev.ema_slow_slope_pct,
            volume_ratio=ev.volume_ratio,
            atr_expand_ratio=ev.atr_expand_ratio,
            regime=ev.regime,
            confirm_mode=confirm_mode,
            confirm_bars=0,
            confirm_state="N/A",
            blockers=ev.blockers,
        )

    blockers = list(ev.blockers)
    confirm_mode, confirm_bars = _resolve_confirm_bars(ev)
    confirm_state = "DISABLED" if confirm_bars <= 0 else "N/A"
    trigger_signal = Signal.HOLD

    if ev.long_ready and not ev.short_ready:
        trigger_signal = Signal.LONG
        if confirm_bars > 0 and not _is_confirmed(df_1h, df_4h, "LONG", confirm_bars):
            signal = Signal.HOLD
            confirm_state = "PENDING"
            blockers.append("CONFIRM_PENDING")
        else:
            signal = Signal.LONG
            if confirm_bars > 0:
                confirm_state = "CONFIRMED"
    elif ev.short_ready and not ev.long_ready:
        trigger_signal = Signal.SHORT
        if confirm_bars > 0 and not _is_confirmed(df_1h, df_4h, "SHORT", confirm_bars):
            signal = Signal.HOLD
            confirm_state = "PENDING"
            blockers.append("CONFIRM_PENDING")
        else:
            signal = Signal.SHORT
            if confirm_bars > 0:
                confirm_state = "CONFIRMED"
    else:
        signal = Signal.HOLD
        if ev.long_ready and ev.short_ready:
            blockers.append("SIGNAL_CONFLICT")

    return SignalAnalysis(
        signal=signal,
        trigger_signal=trigger_signal,
        long_score=ev.long_score,
        short_score=ev.short_score,
        long_score_min=ev.long_score_min,
        short_score_min=ev.short_score_min,
        adx=ev.adx,
        ema_gap_pct=ev.ema_gap_pct,
        ema_fast_slope_pct=ev.ema_fast_slope_pct,
        ema_slow_slope_pct=ev.ema_slow_slope_pct,
        volume_ratio=ev.volume_ratio,
        atr_expand_ratio=ev.atr_expand_ratio,
        regime=ev.regime,
        confirm_mode=confirm_mode,
        confirm_bars=confirm_bars,
        confirm_state=confirm_state,
        blockers=tuple(blockers),
    )


def generate_signal(df_1h: pd.DataFrame, df_4h: pd.DataFrame) -> Signal:
    """Return only the final signal (compat wrapper)."""
    return analyze_signal(df_1h, df_4h).signal


def _soft_stop_triggered(side: str, sl_price: float, df_1h: pd.DataFrame) -> bool:
    bars = max(1, int(settings.SOFT_STOP_CONFIRM_BARS))
    if len(df_1h) < bars:
        return False

    recent_close = df_1h["close"].tail(bars)
    if recent_close.isna().any():
        return False

    if side == "LONG":
        return bool((recent_close <= sl_price).all())
    if side == "SHORT":
        return bool((recent_close >= sl_price).all())
    return False


def check_exit_signal(
    side: str,
    entry_price: float,
    sl_price: float,
    tp_price: float,
    df_1h: pd.DataFrame,
    check_bar_hl: bool = True,
) -> tuple[ExitReason, float]:
    """Check exit conditions on the latest bar."""
    _ = entry_price
    latest = df_1h.iloc[-1]
    high = latest["high"]
    low = latest["low"]
    close = latest["close"]
    rsi = latest.get("rsi", float("nan"))
    ema_fast = latest.get("ema_fast", float("nan"))
    ema_slow = latest.get("ema_slow", float("nan"))

    if side == "LONG":
        if check_bar_hl and low <= sl_price:
            return ExitReason.SL, sl_price
        if check_bar_hl and high >= tp_price:
            return ExitReason.TP, tp_price
        if settings.SOFT_STOP_ENABLED and _soft_stop_triggered(side, sl_price, df_1h):
            return ExitReason.SOFT_STOP, close
        if not pd.isna(ema_fast) and not pd.isna(ema_slow) and ema_fast < ema_slow:
            return ExitReason.SIGNAL, close
        if not pd.isna(rsi) and rsi > settings.RSI_EXIT_LONG:
            return ExitReason.RSI_EXTREME, close

    elif side == "SHORT":
        if check_bar_hl and high >= sl_price:
            return ExitReason.SL, sl_price
        if check_bar_hl and low <= tp_price:
            return ExitReason.TP, tp_price
        if settings.SOFT_STOP_ENABLED and _soft_stop_triggered(side, sl_price, df_1h):
            return ExitReason.SOFT_STOP, close
        if not pd.isna(ema_fast) and not pd.isna(ema_slow) and ema_fast > ema_slow:
            return ExitReason.SIGNAL, close
        if not pd.isna(rsi) and rsi < settings.RSI_EXIT_SHORT:
            return ExitReason.RSI_EXTREME, close

    return ExitReason.NONE, 0.0
