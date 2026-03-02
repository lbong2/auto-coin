# 프로젝트 검수 실행 계획서 (opus_refactoring)

작성일: 2026-03-02 (KST)

## 0. 목적/범위

이 문서는 "리팩토링 검수"를 실제 실행 가능한 형태로 정의한다.  
대상은 `auto_coin` 전체이며, 특히 아래 파일을 우선 검수한다.

- `main.py`, `run_backtest.py`, `run_bot.sh`
- `core/strategy.py`, `core/risk_manager.py`, `core/order_manager.py`, `core/exchange.py`
- `data/fetcher.py`, `data/indicators.py`, `data/database.py`
- `backtest/engine.py`, `backtest/report.py`
- `config/settings.py`
- `notify/telegram.py`, `dashboard/app.py`

## 1. 실행 규칙 (판정/게이트)

### 1.1 판정 상태

- `PASS`: 요구조건 충족, 회귀 위험 없음
- `FAIL`: 요구조건 미충족 (수정 필요)
- `BLOCKED`: 외부 제약(거래소, 네트워크, 권한)으로 확인 불가

### 1.2 심각도

- `P0`: 실거래 손실/오동작 가능성 높음 (즉시 수정)
- `P1`: 성능/안정성 저하 가능성 큼 (가급적 이번 배포 전 수정)
- `P2`: 개선 권장 (다음 스프린트)

### 1.3 머지 게이트

- `P0`는 0건이어야 머지 가능
- `P1`은 예외 승인 없이는 2건 이하
- `BLOCKED` 항목은 원인/재시도 계획 필수 기록

## 2. 사전 준비

### 2.1 실행 환경 체크

```bash
uv sync
uv run python --version
uv run python -c "import ccxt,pandas,ta,plotly,streamlit,requests; print('deps ok')"
```

### 2.2 검수 모드 원칙

- 기본 검수는 `DRY_RUN=true` 또는 `PAPER_TRADING=true`에서 수행
- 실계정(`TESTNET=false` + `PAPER_TRADING=false`) 검수는 마지막 단계에서만 수행

### 2.3 증빙 산출물 경로

- 결과 리포트: `docs/opus_refactoring_result.md`
- 실행 로그: `logs/bot.log`
- 백테스트 결과: `backtest_result.html`

## 3. 우선순위 (실행 순서)

실거래 리스크 기준으로 아래 순서로 진행한다.

1. 리스크 관리 & 안전장치
2. 전략 로직 정합성
3. 시나리오 & 엣지케이스
4. 백테스트 신뢰성
5. 코드 품질 & 모듈화
6. 설정/인프라 & 운영 안정성

## 4. 영역별 실행 체크리스트

## 4.1 리스크 관리 & 안전장치 (`P0` 우선)

| ID | 검수 항목 | 실행 방법 | PASS 기준 | 심각도 |
|----|----------|----------|----------|-------|
| R-01 | 진입 전 리스크 검증 호출 확인 | `main.py`, `backtest/engine.py`에서 `validate_entry` 호출 확인 | 라이브/백테스트 모두 진입 전에 호출됨 | P0 |
| R-02 | 포지션 사이징 계산 검증 | `calc_position_size` 수식 검토 + ATR<=0, 최소수량 경계값 테스트 | 음수/0/NaN에서 진입 안 함, 최소수량 정책 일관 | P1 |
| R-03 | 일일손실/연패/MDD 차단 검증 | `check_daily_loss`, `check_consecutive_losses`, `check_max_drawdown` 단위 시나리오 검토 | 3개 모두 `validate_entry` 경로에서 차단 가능 | P0 |
| R-04 | 이중주문 방지 검증 | `OrderManager.has_pending_order` 및 사이클 흐름 확인 | pending 중 신규 진입 로직 차단 | P0 |
| R-05 | SL/TP 설정 실패 fail-safe | `order_manager._set_sl_tp` 예외 시 동작 확인 | 실패 시 포지션 무방비 상태 방지 절차 존재 | P0 |
| R-06 | 설정값 미사용 리스크 | `MAX_POSITIONS` 참조 여부 검색 | 설정값이 실제 로직에 반영되거나 제거 결정됨 | P1 |

## 4.2 전략 로직 정합성 (`P0` 우선)

| ID | 검수 항목 | 실행 방법 | PASS 기준 | 심각도 |
|----|----------|----------|----------|-------|
| S-01 | 지표 워밍업/NaN 처리 | `strategy._evaluate_at_index`의 `WARMUP`, `NO_INDICATOR` 경로 확인 | 초기 구간에서 신호 미생성 보장 | P1 |
| S-02 | LONG/SHORT 충돌 처리 | `analyze_signal`에서 동시 ready 상황 확인 | 충돌 시 `HOLD` + blocker 기록 | P1 |
| S-03 | 라이브/백테스트 신호 함수 동일성 | `main.py`/`engine.py`가 같은 `analyze_signal` 사용 확인 | 동일 함수 재사용으로 로직 드리프트 없음 | P0 |
| S-04 | 진입가 기준 SL/TP 일관성 | 라이브(`main.py` + `order_manager.py`)와 백테스트(`engine.py`) 계산식 비교 | 진입/SL/TP 기준이 모순 없음 | P0 |
| S-05 | 청산 판정 기준 차이 검증 | 라이브 `check_bar_hl=False`, 백테스트 `True` 영향 분석 | 차이를 문서화하고 허용 여부 확정 | P0 |

## 4.3 시나리오 & 엣지케이스 테스트

| ID | 검수 항목 | 실행 방법 | PASS 기준 | 심각도 |
|----|----------|----------|----------|-------|
| E-01 | 데이터 수집 실패 | `fetch_market_data` 예외 유도 후 사이클 동작 확인 | 즉시 종료/재시도, 비정상 주문 없음 | P0 |
| E-02 | 잔고 조회 실패 | `exchange.get_balance` 실패 경로 확인 | 진입 중단 + 로그 기록 | P0 |
| E-03 | 미체결 주문 타임아웃 | `UNFILLED_CANCEL_BARS` 경과 시나리오 확인 | 취소 후 DB 상태 정리 | P1 |
| E-04 | 재시작 복구 | `OrderManager.sync_state` 경로(포지션 있음/없음) 점검 | DB-거래소 상태 불일치 시 복구/경고 동작 | P0 |
| E-05 | 거래소 측 선청산 정산 | `EXCHANGE_CLOSED` 정산 로직 검증 | fill 기반 정산값 저장, 누락 경고 존재 | P1 |

## 4.4 백테스트 신뢰성

| ID | 검수 항목 | 실행 방법 | PASS 기준 | 심각도 |
|----|----------|----------|----------|-------|
| B-01 | 수수료 반영 일관성 | 진입/청산 fee 계산식 검토 | 진입/청산 수수료 정책이 전략 가정과 일치 | P0 |
| B-02 | look-ahead 방지 | 1H/4H 슬라이스 방식 및 인덱스 접근 점검 | 미래 캔들 참조 없음 | P0 |
| B-03 | 데이터 무결성 | OHLCV 중복 제거/정렬 확인 | timestamp 중복 제거 + 오름차순 보장 | P1 |
| B-04 | 기간 편향 점검 | 30/90/180일 백테스트 비교 | 단일 구간 과최적화 여부 판단 가능 | P1 |
| B-05 | 리포트 정직성 | `report.py`의 지표 산출식 검토 | 수익률/MDD/Sharpe 계산식 타당 | P1 |

## 4.5 코드 품질 & 모듈화

| ID | 검수 항목 | 실행 방법 | PASS 기준 | 심각도 |
|----|----------|----------|----------|-------|
| C-01 | 의존성 구조 | import 그래프 점검 (`rg "^from|^import"`) | 순환 의존 없음 | P2 |
| C-02 | 책임 분리 | `main.py`/`core/*` 역할 경계 검토 | 전략/실행/저장 책임 명확 | P2 |
| C-03 | 매직넘버/하드코딩 | 설정 상수 vs 코드 상수 비교 | 전략 숫자는 `settings.py`로 수렴 | P2 |
| C-04 | 예외 처리 일관성 | 외부 I/O(API/DB/네트워크) try/except 정책 점검 | 실패 로그 및 안전 종료 일관 | P1 |
| C-05 | 테스트 가능성 | 테스트 코드/훅 유무 확인 | 핵심 함수 단위검증 가능한 구조 | P2 |

## 4.6 설정/인프라 & 운영 안정성

| ID | 검수 항목 | 실행 방법 | PASS 기준 | 심각도 |
|----|----------|----------|----------|-------|
| I-01 | 민감정보 관리 | `.env`/로그 출력 문자열 확인 | API key/secret 로그 출력 없음 | P0 |
| I-02 | 로깅 운영성 | `RotatingFileHandler` 동작/포맷 점검 | 장애 원인 추적 가능한 로그 필드 확보 | P1 |
| I-03 | DB 안정성 | 테이블 스키마/커넥션 close 경로 점검 | 커넥션 누수/스키마 누락 없음 | P1 |
| I-04 | 프로세스 자동복구 | `run_bot.sh` 크래시 윈도우 정책 검증 | 반복 크래시 제한/종료 정책 정상 | P1 |
| I-05 | 운영 모드 가드 | 실계정 실행 전 경고/체크 확인 | 잘못된 모드에서 오주문 방지 | P0 |

## 5. 실행 커맨드 (표준)

```bash
# 정적 확인
rg -n "validate_entry|calc_position_size|MAX_POSITIONS|set_sl_tp|check_bar_hl" main.py core backtest config

# 백테스트 샘플 (30/90/180일)
uv run python run_backtest.py 30
uv run python run_backtest.py 90
uv run python run_backtest.py 180

# 라이브 루프 드라이런/페이퍼 (환경변수 설정 후)
uv run python main.py
```

## 6. 결과 기록 템플릿 (실행 후 작성)

`docs/opus_refactoring_result.md`에 아래 형식으로 기록한다.

```md
# opus_refactoring 검수 결과

## 1) 요약
- 일시:
- 검수자:
- 결론: PASS / CONDITIONAL PASS / FAIL

## 2) Findings
| ID | 상태 | 심각도 | 요약 | 근거(파일:라인) | 조치 |
|----|------|-------|------|----------------|------|

## 3) Gate 판정
- P0 개수:
- P1 개수:
- BLOCKED 개수:
- 머지 가능 여부:

## 4) 후속 액션
1.
2.
```

## 7. 검수 진행 상태

- [x] 1. 리스크 관리 & 안전장치
- [x] 2. 전략 로직 정합성
- [x] 3. 시나리오 & 엣지케이스
- [x] 4. 백테스트 신뢰성
- [x] 5. 코드 품질 & 모듈화
- [x] 6. 설정/인프라 & 운영 안정성

## 8. 현재 코드 기준 선반영 주의사항 (Known Risks)

아래는 검수 시작 전 이미 확인된 고위험 후보이며, 본 계획에서 `P0/P1`로 우선 판정한다.

1. 라이브/백테스트 청산 판정 기준 차이 (`check_bar_hl`)
2. 라이브와 주문 실행 간 SL/TP 기준가격 불일치 가능성
3. `MAX_POSITIONS` 설정값 미사용 가능성
4. SL/TP 설정 실패 시 즉시 대체 안전조치 부족 가능성
