# Phase 2: 실매매 봇 구현 계획

## 목표
Bybit 테스트넷에서 EMA+RSI+ATR 전략을 실시간으로 실행하는 자동매매 봇 구현

## 구현 범위

### 수정 파일
| 파일 | 변경 내용 |
|------|-----------|
| `config/settings.py` | TESTNET 플래그, .env 로드 추가 |
| `.env.example` | API_KEY, API_SECRET 추가 |

### 신규 파일
| 파일 | 역할 |
|------|------|
| `data/fetcher.py` | 실시간 OHLCV 수집 (ccxt) |
| `data/database.py` | SQLite 거래 이력, 잔고, 봇 상태 관리 |
| `core/exchange.py` | Bybit API 래퍼 (주문, 잔고, 포지션) |
| `core/order_manager.py` | 주문 라이프사이클 관리 |
| `main.py` | 실매매 메인 루프 |

### 재사용 (변경 없음)
- `core/strategy.py` - generate_signal(), check_exit_signal()
- `core/risk_manager.py` - calc_position_size(), validate_entry()
- `data/indicators.py` - add_indicators_1h(), add_indicators_4h()

## 메인 루프 흐름

```
매 1시간봉 마감 시 (정시 +10초):
  1. fetcher → 1H+4H OHLCV 수집 (70봉, 지표 워밍업 포함)
  2. indicators → 지표 계산 (EMA, RSI, ATR)
  3. exchange → 현재 포지션/잔고 조회
  4. 포지션 있으면 → check_exit_signal()로 청산 체크
  5. 포지션 없으면 → generate_signal() + validate_entry()
  6. order_manager → Limit 주문 실행, SL/TP 서버사이드 설정
  7. database → 거래 이력, 잔고 스냅샷 기록
  8. sleep → 다음 봉 마감까지 대기
```

## DB 스키마 (PRD 기준)
- `trades`: 거래 이력 (진입/청산가, PnL, 수수료, 사유)
- `balance_snapshots`: 매 시간 잔고 스냅샷
- `daily_performance`: 일별 성과 집계
- `bot_state`: 봇 상태 저장 (재시작 복구용)

## 주문 방식
- 진입: Limit (현재가 ±0.05%), 3봉 미체결 시 취소
- 손절: Bybit 서버사이드 SL (Market)
- 익절: Bybit 서버사이드 TP (Limit)

## 실행 환경
- Bybit 테스트넷 (testnet.bybit.com)
- `TESTNET = True`로 시작, 검증 후 실서버 전환
