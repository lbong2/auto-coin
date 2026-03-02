# 테스트 코드 작성 계획서

작성일: 2026-03-02

## 1. 목적

`auto_coin` 프로젝트의 핵심 모듈에 대한 단위 테스트 및 통합 테스트를 작성하여,
리팩토링 이후 회귀 방지 및 코드 신뢰성을 확보한다.

## 2. 테스트 구조

```
auto_coin/
├── tests/
│   ├── __init__.py
│   ├── conftest.py              # 공용 fixture (샘플 DataFrame, mock Exchange 등)
│   ├── test_risk_manager.py     # 리스크 관리 단위 테스트
│   ├── test_strategy.py         # 전략 신호 단위 테스트
│   ├── test_indicators.py       # 지표 계산 단위 테스트
│   ├── test_database.py         # DB 저장/조회 단위 테스트
│   ├── test_order_manager.py    # 주문 관리 단위 테스트
│   └── test_backtest_engine.py  # 백테스트 엔진 통합 테스트
```

## 3. 도구

- **pytest** + **pytest-cov** (커버리지)
- **unittest.mock** (외부 의존성 mock)
- SQLite `:memory:` (DB 테스트용 인메모리)
- pyproject.toml에 `pytest` 의존성 추가

## 4. 우선순위 및 상세 계획

### 4.1 [P0] test_risk_manager.py — 리스크 관리

대상: `core/risk_manager.py`

외부 의존성: `settings` 상수만 참조 (mock 불필요, monkeypatch로 값 변경 가능)

| 테스트 케이스 | 검증 내용 |
|--------------|----------|
| `test_calc_position_size_normal` | 정상 ATR에서 수량 계산 정확성 (수식 검증) |
| `test_calc_position_size_zero_atr` | ATR=0 → 0.0 반환 |
| `test_calc_position_size_negative_atr` | ATR<0 → 0.0 반환 |
| `test_calc_position_size_min_qty` | 계산 결과 < MIN_ORDER_QTY → 최소 수량 적용 |
| `test_check_daily_loss_within_limit` | 손실 한도 내 → allowed=True |
| `test_check_daily_loss_exceeded` | 손실 한도 초과 → allowed=False |
| `test_check_daily_loss_boundary` | 정확히 한도 경계값 → 올바른 판정 |
| `test_check_consecutive_losses_pass` | 연패 아님 → allowed=True |
| `test_check_consecutive_losses_blocked` | 3연패 → allowed=False |
| `test_check_consecutive_losses_short_history` | 이력 부족 → allowed=True |
| `test_check_max_drawdown_within` | MDD 한도 내 → allowed=True |
| `test_check_max_drawdown_exceeded` | MDD 20% 초과 → allowed=False |
| `test_validate_entry_all_pass` | 모든 조건 통과 → allowed=True |
| `test_validate_entry_first_fail_stops` | 첫 실패 조건의 reason 반환 |

### 4.2 [P0] test_strategy.py — 전략 신호

대상: `core/strategy.py`

외부 의존성: `settings` 상수 참조

| 테스트 케이스 | 검증 내용 |
|--------------|----------|
| `test_analyze_signal_long` | 롱 조건 충족 시 LONG 신호 |
| `test_analyze_signal_short` | 숏 조건 충족 시 SHORT 신호 |
| `test_analyze_signal_hold_low_score` | 점수 미달 → HOLD |
| `test_analyze_signal_hold_adx_lock` | ADX < 27.5 → HOLD + ADX_LOCK blocker |
| `test_analyze_signal_conflict` | 롱/숏 동시 → HOLD + SIGNAL_CONFLICT |
| `test_analyze_signal_warmup` | 초기 NaN 구간 → HOLD |
| `test_check_exit_long_sl` | LONG SL 도달 → (SL, sl_price) |
| `test_check_exit_long_tp` | LONG TP 도달 → (TP, tp_price) |
| `test_check_exit_long_signal` | EMA 역전 → (SIGNAL, close) |
| `test_check_exit_long_rsi_extreme` | RSI > 80 → (RSI_EXTREME, close) |
| `test_check_exit_short_sl` | SHORT SL 도달 → (SL, sl_price) |
| `test_check_exit_short_tp` | SHORT TP 도달 → (TP, tp_price) |
| `test_check_exit_none` | 청산 조건 없음 → (NONE, 0) |
| `test_check_exit_check_bar_hl_false` | close 기준만 사용 (라이브 모드) |

### 4.3 [P1] test_indicators.py — 지표 계산

대상: `data/indicators.py`

외부 의존성: `ta` 라이브러리 (실제 호출, mock 불필요)

| 테스트 케이스 | 검증 내용 |
|--------------|----------|
| `test_calc_ema_length` | 출력 DataFrame 길이 = 입력 길이 |
| `test_calc_ema_values` | 알려진 데이터에서 EMA 값 수동 검증 |
| `test_calc_rsi_range` | RSI 값이 0~100 범위 |
| `test_calc_atr_positive` | ATR 값 > 0 (NaN 제외) |
| `test_calc_adx_range` | ADX 값이 0~100 범위 |
| `test_calc_volume_ratio` | volume_ratio 계산 정확성 |
| `test_add_indicators_1h_columns` | 1H 지표 컬럼 전부 존재 확인 |
| `test_add_indicators_4h_columns` | 4H ema_trend 컬럼 존재 확인 |
| `test_indicators_nan_handling` | 초기 NaN 구간이 워밍업 기간에 한정 |

### 4.4 [P1] test_database.py — DB 저장/조회

대상: `data/database.py`

외부 의존성: SQLite (`:memory:` 사용으로 격리)

| 테스트 케이스 | 검증 내용 |
|--------------|----------|
| `test_init_db` | 테이블 생성 확인 |
| `test_save_and_get_trade` | 저장 후 조회 일치 |
| `test_close_trade` | 청산 업데이트 (exit_price, pnl, status) |
| `test_get_open_trade_none` | 열린 거래 없으면 None |
| `test_save_balance_snapshot` | 잔고 스냅샷 저장/조회 |
| `test_get_today_trades` | 오늘 날짜 거래만 필터 |
| `test_get_recent_trades_limit` | limit 파라미터 동작 |
| `test_get_set_state` | 봇 상태 저장/조회 |
| `test_get_peak_balance` | 최고 잔고 조회 |

### 4.5 [P1] test_order_manager.py — 주문 관리

대상: `core/order_manager.py`

외부 의존성: `Exchange` (mock), `database` (mock), `notifier` (mock)

| 테스트 케이스 | 검증 내용 |
|--------------|----------|
| `test_place_entry_order_long` | LONG limit 주문 생성 (가격 -0.05%) |
| `test_place_entry_order_short` | SHORT limit 주문 생성 (가격 +0.05%) |
| `test_place_entry_dry_run` | DRY_RUN=True → False 반환, API 미호출 |
| `test_check_pending_filled` | 체결 완료 → "filled" + SL/TP 설정 |
| `test_check_pending_timeout` | UNFILLED_CANCEL_BARS 초과 → 주문 취소 |
| `test_has_pending_order` | pending 상태 정확 반영 |
| `test_handle_exit_long` | LONG 청산 PnL 계산 정확성 |
| `test_handle_exit_short` | SHORT 청산 PnL 계산 정확성 |
| `test_set_sl_tp_retry` | 1회 실패 → 재시도 후 성공 |
| `test_set_sl_tp_failsafe` | 2회 실패 → 시장가 청산 (fail-safe) |
| `test_sync_state_position_exists` | 재시작 시 포지션 복구 |
| `test_sync_state_no_position` | 재시작 시 포지션 없음 → 정리 |

### 4.6 [P2] test_backtest_engine.py — 백테스트 통합

대상: `backtest/engine.py`

외부 의존성: `ccxt` API (mock으로 고정 데이터 반환)

| 테스트 케이스 | 검증 내용 |
|--------------|----------|
| `test_run_returns_result` | BacktestResult 정상 반환 |
| `test_no_look_ahead` | 미래 데이터 미참조 (슬라이스 인덱스 검증) |
| `test_fee_deduction` | 진입/청산 수수료 차감 정확 |
| `test_daily_pnl_reset` | 날짜 변경 시 daily_pnl 리셋 |
| `test_risk_check_blocks_entry` | 리스크 위반 시 진입 차단 |
| `test_forced_close_at_end` | 마지막에 열린 포지션 강제 청산 |

## 5. conftest.py 공용 Fixture

```python
# 주요 fixture 목록
@pytest.fixture
def sample_ohlcv_1h():
    """100봉 1H OHLCV DataFrame (지표 계산 가능)"""

@pytest.fixture
def sample_ohlcv_4h():
    """100봉 4H OHLCV DataFrame"""

@pytest.fixture
def df_1h_with_indicators(sample_ohlcv_1h):
    """지표 포함 1H DataFrame"""

@pytest.fixture
def df_4h_with_indicators(sample_ohlcv_4h):
    """지표 포함 4H DataFrame"""

@pytest.fixture
def mock_exchange():
    """Exchange mock (get_balance, create_order 등)"""

@pytest.fixture
def in_memory_db():
    """SQLite :memory: DB (init_db 호출 후 반환)"""
```

## 6. 실행 명령어

```bash
# 전체 테스트
uv run pytest tests/ -v

# 커버리지 포함
uv run pytest tests/ -v --cov=core --cov=data --cov-report=term-missing

# 특정 모듈만
uv run pytest tests/test_risk_manager.py -v

# 특정 테스트만
uv run pytest tests/test_risk_manager.py::test_calc_position_size_normal -v
```

## 7. 구현 순서

1. pyproject.toml에 pytest 의존성 추가
2. `tests/conftest.py` — 공용 fixture 작성
3. `tests/test_risk_manager.py` — P0, 외부 의존성 없음, 가장 먼저
4. `tests/test_indicators.py` — P1, 순수 계산 함수
5. `tests/test_strategy.py` — P0, conftest의 DataFrame fixture 활용
6. `tests/test_database.py` — P1, in-memory DB로 격리
7. `tests/test_order_manager.py` — P1, mock 활용
8. `tests/test_backtest_engine.py` — P2, 통합 테스트

## 8. 성공 기준

- P0 테스트 (risk_manager, strategy): 100% 통과
- P1 테스트 (indicators, database, order_manager): 100% 통과
- 핵심 모듈 (`core/`, `data/indicators.py`) 라인 커버리지 80% 이상
- 모든 테스트가 외부 API 호출 없이 독립 실행 가능
