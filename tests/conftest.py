"""공용 테스트 fixture"""

import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def sample_ohlcv_1h() -> pd.DataFrame:
    """100봉 1H OHLCV DataFrame (지표 계산 가능한 현실적 데이터)"""
    np.random.seed(42)
    n = 100
    timestamps = pd.date_range("2026-01-01", periods=n, freq="1h", tz="UTC")
    close = 2000.0 + np.cumsum(np.random.randn(n) * 10)
    high = close + np.abs(np.random.randn(n) * 5)
    low = close - np.abs(np.random.randn(n) * 5)
    open_ = close + np.random.randn(n) * 3
    volume = np.random.uniform(100, 1000, n)

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


@pytest.fixture
def sample_ohlcv_4h() -> pd.DataFrame:
    """100봉 4H OHLCV DataFrame"""
    np.random.seed(42)
    n = 100
    timestamps = pd.date_range("2025-12-15", periods=n, freq="4h", tz="UTC")
    close = 2000.0 + np.cumsum(np.random.randn(n) * 15)
    high = close + np.abs(np.random.randn(n) * 8)
    low = close - np.abs(np.random.randn(n) * 8)
    open_ = close + np.random.randn(n) * 5
    volume = np.random.uniform(500, 3000, n)

    return pd.DataFrame({
        "timestamp": timestamps,
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    })


@pytest.fixture
def df_1h_with_indicators(sample_ohlcv_1h):
    """지표 포함 1H DataFrame"""
    from data.indicators import add_indicators_1h
    return add_indicators_1h(sample_ohlcv_1h)


@pytest.fixture
def df_4h_with_indicators(sample_ohlcv_4h):
    """지표 포함 4H DataFrame"""
    from data.indicators import add_indicators_4h
    return add_indicators_4h(sample_ohlcv_4h)
