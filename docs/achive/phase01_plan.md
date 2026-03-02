# Phase 1: 백테스팅 시스템 구현 계획

## 목표
실매매 전 EMA+RSI+ATR 추세추종 전략의 유효성을 과거 데이터로 검증

## 구현 범위

### 프로젝트 세팅
- `pyproject.toml` (uv 기반 패키지 관리)
- `.gitignore`, `.env.example`
- 디렉토리: config/, core/, data/, backtest/, logs/

### 핵심 모듈

| 파일 | 역할 |
|------|------|
| `config/settings.py` | 전략 파라미터, 리스크 한도, 수수료율 등 상수 |
| `data/indicators.py` | ta 라이브러리로 EMA, RSI, ATR 계산 |
| `core/strategy.py` | 4H 추세필터 + 1H EMA크로스 + RSI 필터 → LONG/SHORT/HOLD |
| `core/risk_manager.py` | 포지션 사이징, 일일 손실/연패/MDD 체크 |
| `backtest/engine.py` | ccxt로 과거 데이터 fetch, 봉 단위 시뮬레이션 |
| `backtest/report.py` | 수익률, 승률, MDD, Sharpe, Plotly 차트 |
| `run_backtest.py` | CLI 진입점 |

### 전략 로직
- **롱**: 가격 > EMA50(4H) + EMA9 > EMA21(1H) + 30 < RSI < 70
- **숏**: 가격 < EMA50(4H) + EMA9 < EMA21(1H) + 30 < RSI < 70
- **손절**: ATR × 1.5 (Taker 수수료)
- **익절**: ATR × 3.0 (Maker 수수료)
- **청산**: EMA 역크로스 또는 RSI 극단값

### 데이터
- Bybit public API로 OHLCV fetch (키 불필요)
- 1H + 4H 타임프레임
- 기본 180일 + 60일 워밍업
