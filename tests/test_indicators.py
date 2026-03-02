"""data/indicators.py 단위 테스트"""

import pandas as pd
import pytest

from data.indicators import (
    add_indicators_1h,
    add_indicators_4h,
    calc_adx,
    calc_atr,
    calc_atr_regime,
    calc_ema,
    calc_rsi,
    calc_volume_ratio,
)


class TestCalcEma:
    def test_length(self, sample_ohlcv_1h):
        """출력 길이 = 입력 길이"""
        result = calc_ema(sample_ohlcv_1h.copy(), 9, "ema_9")
        assert len(result) == len(sample_ohlcv_1h)

    def test_column_added(self, sample_ohlcv_1h):
        """지정한 컬럼명으로 추가"""
        result = calc_ema(sample_ohlcv_1h.copy(), 9, "ema_fast")
        assert "ema_fast" in result.columns

    def test_default_col_name(self, sample_ohlcv_1h):
        """컬럼명 미지정 시 ema_{period}"""
        result = calc_ema(sample_ohlcv_1h.copy(), 21)
        assert "ema_21" in result.columns

    def test_values_reasonable(self, sample_ohlcv_1h):
        """EMA 값이 close 범위 내에 있음"""
        result = calc_ema(sample_ohlcv_1h.copy(), 9, "ema_9")
        valid = result["ema_9"].dropna()
        assert valid.min() >= sample_ohlcv_1h["close"].min() - 50
        assert valid.max() <= sample_ohlcv_1h["close"].max() + 50


class TestCalcRsi:
    def test_range(self, sample_ohlcv_1h):
        """RSI 값이 0~100 범위"""
        result = calc_rsi(sample_ohlcv_1h.copy())
        valid = result["rsi"].dropna()
        assert valid.min() >= 0
        assert valid.max() <= 100

    def test_column_exists(self, sample_ohlcv_1h):
        result = calc_rsi(sample_ohlcv_1h.copy())
        assert "rsi" in result.columns


class TestCalcAtr:
    def test_positive(self, sample_ohlcv_1h):
        """ATR 값 >= 0 (NaN 제외), 워밍업 이후 > 0"""
        result = calc_atr(sample_ohlcv_1h.copy())
        valid = result["atr"].dropna()
        assert (valid >= 0).all()
        # 워밍업(14봉) 이후는 양수
        after_warmup = valid.iloc[14:]
        if len(after_warmup) > 0:
            assert (after_warmup > 0).all()

    def test_column_exists(self, sample_ohlcv_1h):
        result = calc_atr(sample_ohlcv_1h.copy())
        assert "atr" in result.columns


class TestCalcAdx:
    def test_range(self, sample_ohlcv_1h):
        """ADX 값이 0~100 범위"""
        result = calc_adx(sample_ohlcv_1h.copy())
        valid = result["adx"].dropna()
        assert valid.min() >= 0
        assert valid.max() <= 100


class TestCalcVolumeRatio:
    def test_values(self, sample_ohlcv_1h):
        """volume_ratio 계산 정확성"""
        result = calc_volume_ratio(sample_ohlcv_1h.copy(), period=20)
        valid = result["volume_ratio"].dropna()
        assert len(valid) > 0
        assert (valid > 0).all()

    def test_columns_exist(self, sample_ohlcv_1h):
        result = calc_volume_ratio(sample_ohlcv_1h.copy(), period=20)
        assert "volume_sma" in result.columns
        assert "volume_ratio" in result.columns


class TestCalcAtrRegime:
    def test_columns_exist(self, sample_ohlcv_1h):
        df = calc_atr(sample_ohlcv_1h.copy())
        result = calc_atr_regime(df, period=20)
        assert "atr_sma" in result.columns
        assert "atr_expand_ratio" in result.columns


class TestAddIndicators1h:
    def test_all_columns(self, sample_ohlcv_1h):
        """1H 지표 컬럼 전부 존재"""
        result = add_indicators_1h(sample_ohlcv_1h)
        expected_cols = [
            "ema_fast", "ema_slow", "rsi", "atr", "adx",
            "volume_sma", "volume_ratio", "atr_sma", "atr_expand_ratio",
        ]
        for col in expected_cols:
            assert col in result.columns, f"Missing column: {col}"

    def test_length_preserved(self, sample_ohlcv_1h):
        """원본 길이 유지"""
        result = add_indicators_1h(sample_ohlcv_1h)
        assert len(result) == len(sample_ohlcv_1h)

    def test_does_not_modify_original(self, sample_ohlcv_1h):
        """원본 DataFrame 변경하지 않음"""
        original_cols = list(sample_ohlcv_1h.columns)
        add_indicators_1h(sample_ohlcv_1h)
        assert list(sample_ohlcv_1h.columns) == original_cols


class TestAddIndicators4h:
    def test_ema_trend_column(self, sample_ohlcv_4h):
        """4H ema_trend 컬럼 존재"""
        result = add_indicators_4h(sample_ohlcv_4h)
        assert "ema_trend" in result.columns

    def test_does_not_modify_original(self, sample_ohlcv_4h):
        """원본 DataFrame 변경하지 않음"""
        original_cols = list(sample_ohlcv_4h.columns)
        add_indicators_4h(sample_ohlcv_4h)
        assert list(sample_ohlcv_4h.columns) == original_cols
