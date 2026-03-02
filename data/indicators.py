"""기술적 지표 계산 모듈 (EMA, RSI, ATR)"""

import pandas as pd
from ta.trend import EMAIndicator, ADXIndicator
from ta.momentum import RSIIndicator
from ta.volatility import AverageTrueRange

from config import settings


def calc_ema(df: pd.DataFrame, period: int, col_name: str | None = None) -> pd.DataFrame:
    """EMA 계산 후 컬럼 추가"""
    col = col_name or f"ema_{period}"
    indicator = EMAIndicator(close=df["close"], window=period)
    df[col] = indicator.ema_indicator()
    return df


def calc_rsi(df: pd.DataFrame, period: int = settings.RSI_PERIOD) -> pd.DataFrame:
    """RSI 계산 후 컬럼 추가"""
    indicator = RSIIndicator(close=df["close"], window=period)
    df["rsi"] = indicator.rsi()
    return df


def calc_atr(df: pd.DataFrame, period: int = settings.ATR_PERIOD) -> pd.DataFrame:
    """ATR 계산 후 컬럼 추가"""
    indicator = AverageTrueRange(
        high=df["high"], low=df["low"], close=df["close"], window=period
    )
    df["atr"] = indicator.average_true_range()
    return df


def calc_adx(df: pd.DataFrame, period: int = settings.ADX_PERIOD) -> pd.DataFrame:
    """ADX 계산 후 컬럼 추가"""
    indicator = ADXIndicator(
        high=df["high"], low=df["low"], close=df["close"], window=period
    )
    df["adx"] = indicator.adx()
    return df


def calc_volume_ratio(
    df: pd.DataFrame, period: int = settings.VOLUME_SMA_PERIOD
) -> pd.DataFrame:
    """거래량 SMA 및 비율 계산 후 컬럼 추가"""
    sma_col = f"volume_sma_{period}"
    df[sma_col] = df["volume"].rolling(window=period, min_periods=period).mean()
    df["volume_sma"] = df[sma_col]
    df["volume_ratio"] = df["volume"] / df[sma_col]
    return df


def calc_atr_regime(
    df: pd.DataFrame, period: int = settings.REGIME_ATR_SMA_PERIOD
) -> pd.DataFrame:
    """ATR 레짐 지표 계산 후 컬럼 추가"""
    sma_col = f"atr_sma_{period}"
    df[sma_col] = df["atr"].rolling(window=period, min_periods=period).mean()
    df["atr_sma"] = df[sma_col]
    df["atr_expand_ratio"] = df["atr"] / df[sma_col]
    return df


def add_indicators_1h(df: pd.DataFrame) -> pd.DataFrame:
    """1시간봉에 모든 지표 추가: EMA, RSI, ATR, ADX, volume, regime"""
    df = df.copy()
    df = calc_ema(df, settings.EMA_FAST, "ema_fast")
    df = calc_ema(df, settings.EMA_SLOW, "ema_slow")
    df = calc_rsi(df)
    df = calc_atr(df)
    df = calc_adx(df)
    df = calc_volume_ratio(df)
    df = calc_atr_regime(df)
    return df


def add_indicators_4h(df: pd.DataFrame) -> pd.DataFrame:
    """4시간봉에 추세 필터 EMA50 추가"""
    df = df.copy()
    df = calc_ema(df, settings.EMA_TREND, "ema_trend")
    return df
