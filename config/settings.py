"""전략 파라미터 및 시스템 설정"""

import os
from dotenv import load_dotenv

load_dotenv()

# === API 설정 ===
TESTNET = os.getenv("TESTNET", "true").lower() == "true"
BYBIT_API_KEY = os.getenv("BYBIT_API_KEY", "")
BYBIT_API_SECRET = os.getenv("BYBIT_API_SECRET", "")

# === 텔레그램 설정 ===
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# === 실행 모드 ===
DRY_RUN = os.getenv("DRY_RUN", "false").lower() == "true"
PAPER_TRADING = os.getenv("PAPER_TRADING", "false").lower() == "true"

# === 지표 파라미터 ===
EMA_FAST = 9        # 1H 단기 EMA
EMA_SLOW = 21       # 1H 장기 EMA
EMA_TREND = 50      # 4H 추세 필터 EMA
RSI_PERIOD = 14     # RSI 기간
ATR_PERIOD = 14     # ATR 기간
ADX_PERIOD = 14     # ADX 기간

# === 신호 품질 필터 (MVP01) ===
ADX_MIN = 27.5                 # ADX 임계값 미만이면 진입 잠금
EMA_SLOPE_LOOKBACK = 1         # EMA 기울기 계산 시 참조할 이전 봉 수
EMA_FAST_SLOPE_MIN_PCT = 0.00008
EMA_SLOW_SLOPE_MIN_PCT = 0.00005
EMA_GAP_MIN_PCT = 0.0002       # EMA 간 최소 이격률
EMA_GAP_MAX_PCT = 0.015        # EMA 간 최대 이격률

# === 점수형 신호 (MVP01) ===
SIGNAL_SCORE_LONG_MIN = 4
SIGNAL_SCORE_SHORT_MIN = 4

# === P1: 거래량/레짐/확인봉 ===
VOLUME_SMA_PERIOD = 20
VOLUME_RATIO_MIN = 1.05
REGIME_ATR_SMA_PERIOD = 20
REGIME_ATR_EXPAND_MIN = 1.05
CHOP_LOCK_ENABLED = False
CHOP_SCORE_PENALTY = 0
# CHOP 구간 전용 최소 점수 (0이면 비활성/기본 점수 사용)
CHOP_SIGNAL_SCORE_LONG_MIN = 0
CHOP_SIGNAL_SCORE_SHORT_MIN = 0
# Confirm mode:
# - LEGACY: use CONFIRM_BARS only
# - OFF: disable confirmation
# - CHOP_ONLY: apply CONFIRM_BARS_CHOP on CHOP regime, CONFIRM_BARS_TREND on TREND
# - ATR_EXPAND_ONLY: apply CONFIRM_BARS_TREND only when atr_expand_ratio >= REGIME_ATR_EXPAND_MIN
CONFIRM_MODE = "OFF"
CONFIRM_BARS = 0
CONFIRM_BARS_TREND = 0
CONFIRM_BARS_CHOP = 1

# === 소프트 스탑 (MVP01) ===
SOFT_STOP_ENABLED = True
SOFT_STOP_CONFIRM_BARS = 1

# === 진입 조건 ===
RSI_LOWER = 30      # RSI 하한 (이 이상이어야 진입)
RSI_UPPER = 70      # RSI 상한 (이 이하여야 진입)

# === 청산 조건 ===
RSI_EXIT_LONG = 80   # 롱 보유 중 RSI 이상이면 청산
RSI_EXIT_SHORT = 20  # 숏 보유 중 RSI 이하이면 청산
ATR_SL_MULTIPLIER = 1.5   # 손절 = ATR × 이 값
ATR_TP_MULTIPLIER = 3.0   # 익절 = ATR × 이 값

# === 주문 ===
LIMIT_OFFSET_PCT = 0.0005  # Limit 주문 오프셋 (0.05%)
UNFILLED_CANCEL_BARS = 3   # 미체결 시 취소까지 봉 수

# === 수수료 ===
FEE_MAKER = 0.0002   # Maker 수수료 0.02%
FEE_TAKER = 0.00055  # Taker 수수료 0.055%

# === 리스크 관리 ===
RISK_PER_TRADE = 0.02       # 1회 최대 손실 비율 (2%)
MAX_DAILY_LOSS = 0.06       # 일일 최대 손실 비율 (6%)
MAX_CONSECUTIVE_LOSSES = 3  # 연속 손실 허용 횟수
MAX_DRAWDOWN = 0.20         # 최대 드로다운 (20%)
MAX_POSITIONS = 1           # 최대 동시 포지션

# === 거래 설정 ===
LEVERAGE = 3
SYMBOL = "ETHUSDT"
INITIAL_BALANCE = 100.0  # USDT
try:
    PAPER_INITIAL_BALANCE = float(os.getenv("PAPER_INITIAL_BALANCE", str(INITIAL_BALANCE)))
except ValueError:
    PAPER_INITIAL_BALANCE = INITIAL_BALANCE
if PAPER_INITIAL_BALANCE <= 0:
    PAPER_INITIAL_BALANCE = INITIAL_BALANCE

# === 백테스트 설정 ===
BACKTEST_DAYS = 180  # 기본 백테스트 기간 (일)

# === Bybit 최소 주문 ===
MIN_ORDER_QTY = 0.01  # ETHUSDT Perp 최소 주문 수량 (ETH)
