"""core/strategy.py 단위 테스트"""

import numpy as np
import pandas as pd
import pytest

from core.strategy import (
    ExitReason,
    Signal,
    SignalAnalysis,
    analyze_signal,
    check_exit_signal,
    generate_signal,
)


def _make_1h_df(
    close=2000.0,
    ema_fast=2010.0,
    ema_slow=1990.0,
    rsi=55.0,
    adx=30.0,
    volume_ratio=1.2,
    atr_expand_ratio=1.1,
    high=2020.0,
    low=1980.0,
    n=5,
):
    """테스트용 1H DataFrame 생성 (n봉, 마지막 봉이 지정 값)"""
    rows = []
    for i in range(n):
        rows.append({
            "timestamp": pd.Timestamp("2026-01-01", tz="UTC") + pd.Timedelta(hours=i),
            "open": close,
            "high": high,
            "low": low,
            "close": close,
            "volume": 500,
            "ema_fast": ema_fast,
            "ema_slow": ema_slow,
            "rsi": rsi,
            "adx": adx,
            "atr": 50.0,
            "volume_ratio": volume_ratio,
            "atr_expand_ratio": atr_expand_ratio,
        })
    return pd.DataFrame(rows)


def _make_4h_df(ema_trend=1950.0):
    """테스트용 4H DataFrame 생성"""
    return pd.DataFrame([{
        "timestamp": pd.Timestamp("2026-01-01", tz="UTC"),
        "close": 2000.0,
        "ema_trend": ema_trend,
    }])


class TestAnalyzeSignal:
    def test_long_signal(self, monkeypatch):
        """롱 조건 충족 시 LONG 신호"""
        monkeypatch.setattr("config.settings.CONFIRM_MODE", "OFF")
        monkeypatch.setattr("config.settings.ADX_MIN", 27.5)
        monkeypatch.setattr("config.settings.SIGNAL_SCORE_LONG_MIN", 4)
        monkeypatch.setattr("config.settings.EMA_GAP_MIN_PCT", 0.0002)
        monkeypatch.setattr("config.settings.EMA_GAP_MAX_PCT", 0.015)

        # price > ema_trend (롱 추세), ema_fast > ema_slow (정렬)
        df_1h = _make_1h_df(
            close=2000.0, ema_fast=2010.0, ema_slow=1990.0,
            rsi=55.0, adx=30.0, volume_ratio=1.2, atr_expand_ratio=1.1,
        )
        df_4h = _make_4h_df(ema_trend=1950.0)

        result = analyze_signal(df_1h, df_4h)
        assert result.signal == Signal.LONG

    def test_short_signal(self, monkeypatch):
        """숏 조건 충족 시 SHORT 신호"""
        monkeypatch.setattr("config.settings.CONFIRM_MODE", "OFF")
        monkeypatch.setattr("config.settings.ADX_MIN", 27.5)
        monkeypatch.setattr("config.settings.SIGNAL_SCORE_SHORT_MIN", 4)
        monkeypatch.setattr("config.settings.EMA_GAP_MIN_PCT", 0.0002)
        monkeypatch.setattr("config.settings.EMA_GAP_MAX_PCT", 0.015)

        # price < ema_trend (숏 추세), ema_fast < ema_slow (역정렬)
        df_1h = _make_1h_df(
            close=2000.0, ema_fast=1990.0, ema_slow=2010.0,
            rsi=45.0, adx=30.0, volume_ratio=1.2, atr_expand_ratio=1.1,
        )
        df_4h = _make_4h_df(ema_trend=2050.0)

        result = analyze_signal(df_1h, df_4h)
        assert result.signal == Signal.SHORT

    def test_hold_low_score(self, monkeypatch):
        """점수 미달 → HOLD"""
        monkeypatch.setattr("config.settings.CONFIRM_MODE", "OFF")
        monkeypatch.setattr("config.settings.ADX_MIN", 27.5)
        monkeypatch.setattr("config.settings.SIGNAL_SCORE_LONG_MIN", 4)

        # ADX < threshold → 점수 부족
        df_1h = _make_1h_df(
            close=2000.0, ema_fast=2010.0, ema_slow=1990.0,
            rsi=55.0, adx=20.0, volume_ratio=0.8, atr_expand_ratio=0.9,
        )
        df_4h = _make_4h_df(ema_trend=1950.0)

        result = analyze_signal(df_1h, df_4h)
        assert result.signal == Signal.HOLD

    def test_hold_adx_lock(self, monkeypatch):
        """ADX < 27.5 → ADX_LOCK blocker"""
        monkeypatch.setattr("config.settings.CONFIRM_MODE", "OFF")
        monkeypatch.setattr("config.settings.ADX_MIN", 27.5)

        df_1h = _make_1h_df(adx=20.0)
        df_4h = _make_4h_df()

        result = analyze_signal(df_1h, df_4h)
        assert "ADX_LOCK" in result.blockers

    def test_warmup_hold(self):
        """초기 NaN 구간 → HOLD"""
        df_1h = pd.DataFrame([{
            "timestamp": pd.Timestamp("2026-01-01", tz="UTC"),
            "close": 2000.0, "high": 2010.0, "low": 1990.0,
            "ema_fast": float("nan"), "ema_slow": float("nan"),
            "rsi": float("nan"), "adx": float("nan"),
            "volume_ratio": float("nan"), "atr_expand_ratio": float("nan"),
        }])
        df_4h = _make_4h_df()

        result = analyze_signal(df_1h, df_4h)
        assert result.signal == Signal.HOLD

    def test_generate_signal_wrapper(self, monkeypatch):
        """generate_signal은 analyze_signal의 signal 래퍼"""
        monkeypatch.setattr("config.settings.CONFIRM_MODE", "OFF")
        monkeypatch.setattr("config.settings.ADX_MIN", 27.5)

        df_1h = _make_1h_df(adx=20.0)
        df_4h = _make_4h_df()

        result = generate_signal(df_1h, df_4h)
        assert isinstance(result, Signal)


class TestCheckExitSignal:
    def _exit_df(self, high=2020, low=1980, close=2000, rsi=50, ema_fast=2010, ema_slow=1990):
        """청산 테스트용 1H DataFrame"""
        return pd.DataFrame([{
            "timestamp": pd.Timestamp("2026-01-01", tz="UTC"),
            "high": high, "low": low, "close": close,
            "rsi": rsi, "ema_fast": ema_fast, "ema_slow": ema_slow,
        }])

    def test_long_sl(self):
        """LONG SL 도달"""
        df = self._exit_df(low=1949)
        reason, price = check_exit_signal("LONG", 2000, 1950, 2100, df)
        assert reason == ExitReason.SL
        assert price == 1950

    def test_long_tp(self):
        """LONG TP 도달"""
        df = self._exit_df(high=2101)
        reason, price = check_exit_signal("LONG", 2000, 1950, 2100, df)
        assert reason == ExitReason.TP
        assert price == 2100

    def test_long_signal_exit(self):
        """LONG EMA 역전 → SIGNAL 청산"""
        df = self._exit_df(ema_fast=1985, ema_slow=2015)
        reason, price = check_exit_signal("LONG", 2000, 1900, 2200, df)
        assert reason == ExitReason.SIGNAL

    def test_long_rsi_extreme(self, monkeypatch):
        """LONG RSI > 80 → RSI_EXTREME"""
        monkeypatch.setattr("config.settings.RSI_EXIT_LONG", 80)
        df = self._exit_df(rsi=85)
        reason, _ = check_exit_signal("LONG", 2000, 1900, 2200, df)
        assert reason == ExitReason.RSI_EXTREME

    def test_short_sl(self):
        """SHORT SL 도달 (high >= sl_price)"""
        df = self._exit_df(high=2051)
        reason, price = check_exit_signal("SHORT", 2000, 2050, 1900, df)
        assert reason == ExitReason.SL
        assert price == 2050

    def test_short_tp(self):
        """SHORT TP 도달 (low <= tp_price)"""
        df = self._exit_df(low=1899)
        reason, price = check_exit_signal("SHORT", 2000, 2050, 1900, df)
        assert reason == ExitReason.TP
        assert price == 1900

    def test_no_exit(self):
        """청산 조건 없음 → NONE"""
        df = self._exit_df()
        reason, price = check_exit_signal("LONG", 2000, 1900, 2200, df)
        assert reason == ExitReason.NONE
        assert price == 0.0

    def test_check_bar_hl_false(self):
        """check_bar_hl=False → high/low 무시, close 기준"""
        # low가 SL 이하지만 check_bar_hl=False이므로 SL 미작동
        df = self._exit_df(low=1890, close=2000)
        reason, _ = check_exit_signal("LONG", 2000, 1900, 2200, df, check_bar_hl=False)
        assert reason == ExitReason.NONE

    def test_short_rsi_extreme(self, monkeypatch):
        """SHORT RSI < 20 → RSI_EXTREME"""
        monkeypatch.setattr("config.settings.RSI_EXIT_SHORT", 20)
        # ema_fast < ema_slow 로 설정하여 SIGNAL 청산 방지 (SHORT 유지 조건)
        df = self._exit_df(rsi=15, ema_fast=1990, ema_slow=2010)
        reason, _ = check_exit_signal("SHORT", 2000, 2100, 1800, df)
        assert reason == ExitReason.RSI_EXTREME
