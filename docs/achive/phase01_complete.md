# Phase 1: 백테스팅 시스템 - 완료 보고

## 완료일: 2026-03-01

## 구현 완료 파일

```
auto_coin/
├── pyproject.toml          # uv 기반 프로젝트 설정
├── .gitignore
├── .env.example
├── run_backtest.py         # 백테스트 실행 (uv run python run_backtest.py [일수])
├── config/
│   ├── __init__.py
│   └── settings.py         # 전략 파라미터 & 리스크 설정
├── core/
│   ├── __init__.py
│   ├── strategy.py         # 매매 신호 생성 (LONG/SHORT/HOLD)
│   └── risk_manager.py     # 포지션 사이징, 손실 한도 체크
├── data/
│   ├── __init__.py
│   └── indicators.py       # EMA, RSI, ATR 지표 계산
└── backtest/
    ├── __init__.py
    ├── engine.py           # 백테스팅 엔진 (ccxt 데이터, 봉 시뮬레이션)
    └── report.py           # 성과 리포트 + Plotly 차트
```

## 백테스트 결과 (90일, 2025-12-01 ~ 2025-12-24)

| 항목 | 값 |
|------|-----|
| 초기 잔고 | $100.00 |
| 최종 잔고 | $101.07 |
| 총 수익률 | +1.07% |
| 총 거래 수 | 6 |
| 승률 | 33.3% |
| Profit Factor | 1.18 |
| 최대 드로다운 | 5.94% |
| Sharpe Ratio | 0.79 |
| 총 수수료 | $0.37 |

## 실행 방법

```bash
cd /home/longbee/auto_coin
uv run python run_backtest.py       # 기본 180일
uv run python run_backtest.py 90    # 90일
uv run python run_backtest.py 365   # 1년
```

결과 차트: `backtest_result.html` 파일 브라우저로 확인

## 의존성

- ccxt: Bybit OHLCV 데이터 수집
- pandas: 데이터 처리
- ta: 기술적 지표 (EMA, RSI, ATR)
- plotly: 결과 차트
- python-dotenv: 환경변수 (Phase 2에서 사용)

## 다음 단계 (Phase 2)

- `data/fetcher.py` - 실시간 OHLCV 수집
- `data/database.py` - SQLite 거래 이력
- `core/exchange.py` - Bybit API 연결 (주문 실행)
- `core/order_manager.py` - 주문 관리
- `main.py` - 실매매 메인 루프
