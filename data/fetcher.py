"""실시간 OHLCV 데이터 수집"""

import pandas as pd

from config import settings
from data.indicators import add_indicators_1h, add_indicators_4h


def fetch_ohlcv(exchange, timeframe: str, limit: int = 100) -> pd.DataFrame:
    """거래소에서 최신 OHLCV 데이터 수집"""
    candles = exchange.fetch_ohlcv(
        settings.SYMBOL, timeframe, limit=limit
    )
    if not candles:
        return pd.DataFrame()

    df = pd.DataFrame(candles, columns=["timestamp", "open", "high", "low", "close", "volume"])
    df["timestamp"] = pd.to_datetime(df["timestamp"], unit="ms", utc=True)
    df = df.drop_duplicates(subset="timestamp").sort_values("timestamp").reset_index(drop=True)

    # 마지막 행은 현재 진행 중인 미완성 봉이므로 제거
    if len(df) > 1:
        df = df.iloc[:-1].reset_index(drop=True)

    return df


def fetch_market_data(exchange) -> tuple[pd.DataFrame, pd.DataFrame]:
    """1H + 4H 데이터를 수집하고 지표까지 계산하여 반환"""
    df_1h = fetch_ohlcv(exchange, "1h", limit=100)
    df_4h = fetch_ohlcv(exchange, "4h", limit=100)

    df_1h = add_indicators_1h(df_1h)
    df_4h = add_indicators_4h(df_4h)

    return df_1h, df_4h
