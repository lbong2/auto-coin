# ETH 자동매매 봇 - 프로젝트 중간 완료보고서

> 작성일: 2026-03-02
> 분석 대상: 전체 소스코드 + docs 문서 22개
> 분석 방법: 실제 코드 로직 우선 검증 후 문서 대조

---

## 1. 프로젝트 개요

| 항목 | 내용 |
|------|------|
| 프로젝트 | Bybit ETHUSDT 선물 자동매매 봇 |
| 자산 | ETHUSDT Perpetual (Bybit) |
| 시드 | $100 USDT |
| 레버리지 | 3x |
| 환경 | Windows 11 + WSL Ubuntu 20.04, Python 3.14, uv |

---

## 2. Phase별 완료 현황 (코드 기반 검증)

### Phase 1: 백테스팅 시스템 - 완료

| 항목 | 문서 주장 | 코드 검증 결과 |
|------|-----------|---------------|
| 백테스트 엔진 | 구현 완료 | **확인됨** - `backtest/engine.py`에 BacktestEngine 클래스, ccxt Bybit 데이터 fetch + 시뮬레이션 루프 구현 |
| 성과 리포트 | Plotly 차트 포함 | **확인됨** - `backtest/report.py`에 19개 지표 계산 + Plotly HTML 차트(에퀴티 커브 + 거래 PnL) |
| 수수료 반영 | Maker/Taker 분리 | **확인됨** - 진입 Maker 0.02%, 청산 SL시 Taker 0.055%, 기타 Maker 0.02% |
| 리밋 오더 시뮬레이션 | 0.05% 오프셋 | **확인됨** - `LIMIT_OFFSET_PCT = 0.0005` 적용 |

### Phase 2: 실매매 봇 - 완료

| 항목 | 문서 주장 | 코드 검증 결과 |
|------|-----------|---------------|
| 메인 루프 | 매시 정각+10초 실행 | **확인됨** - `main.py:next_hour_timestamp()` buffer_sec=10 |
| Bybit API 연동 | ccxt 래퍼 | **확인됨** - `core/exchange.py` ccxt.bybit 사용, 테스트넷/메인넷 분기 |
| 주문 라이프사이클 | Limit 진입 → SL/TP 설정 → Market 청산 | **확인됨** - `core/order_manager.py` 구현 완료 |
| 미체결 취소 | 3봉 경과 시 자동 취소 | **확인됨** - `UNFILLED_CANCEL_BARS = 3` |
| 재시작 복구 | DB↔거래소 교차검증 | **확인됨** - `order_manager.py:sync_state()` |
| SL/TP Fail-safe | 재시도 + 강제 청산 | **확인됨** - `_set_sl_tp()` 2회 재시도 → 실패 시 시장가 청산 |
| Paper 트레이딩 | 인메모리 주문 시뮬 | **확인됨** - `exchange.py` 내 `_paper_*` 메서드 전체 구현 |
| DRY_RUN 모드 | 주문 없이 신호만 | **확인됨** - 주문/SL-TP 설정 시 스킵 로직 확인 |
| EXCHANGE_CLOSED 정산 | fill 기반 가중평균 | **확인됨** - `main.py:_resolve_exchange_closed()` 시간순 fill 누적 방식 |

### Phase 3: 알림 & 대시보드 - 완료

| 항목 | 문서 주장 | 코드 검증 결과 |
|------|-----------|---------------|
| 텔레그램 알림 | 진입/청산/일일리포트/에러/시작/종료 | **확인됨** - `notify/telegram.py` 7개 메서드 |
| Streamlit 대시보드 | 잔고/거래내역/일별성과/포지션/설정 | **확인됨** - `dashboard/app.py` 모든 컴포넌트 구현 |
| 자동 새로고침 | 30초 주기 | **확인됨** - HTML meta refresh 방식 |

### Phase 4: 실전 투입 - 부분 완료

| 항목 | 문서 주장 | 코드 검증 결과 |
|------|-----------|---------------|
| 코드 리뷰 | CONDITIONAL PASS | **확인됨** - P0 3건 수정 완료 (R-05, R-06, S-04) |
| 통합 검증 | 7-Gate 중 Gate C 미완 | **미완료** - 6시간 관찰에서 신호 0건, 실제 주문 라이프사이클 미검증 |
| run_bot.sh | 자동재시작 | **확인됨** - exit code 분기 + 5분 내 3회 크래시 감지 |
| 테스트 코드 | 6개 모듈 테스트 | **확인됨** - tests/ 하위 6개 테스트 파일 존재 |

---

## 3. 전략 로직 코드 검증

### 3.1 진입 신호 (analyze_signal)

**6점 스코어링 시스템** - `core/strategy.py:_evaluate_at_index()`

| # | 조건 | LONG | SHORT | 비고 |
|---|------|------|-------|------|
| 1 | EMA 정렬 | ema_fast > ema_slow | ema_fast < ema_slow | 1H 기준 |
| 2 | EMA 기울기 | fast ≥ 0.008%, slow ≥ 0.005% | fast ≤ -0.008%, slow ≤ -0.005% | lookback=1봉 |
| 3 | EMA 이격률 | 0.02% ≤ gap ≤ 1.5% | 동일 | 양방향 동일 기준 |
| 4 | RSI 필터 | 50 ≤ RSI < 70 | 30 < RSI ≤ 50 | 중앙선 기반 |
| 5 | ADX 잠금 | ADX ≥ 27.5 | 동일 | 미달 시 진입 차단 |
| 6 | 거래량 | volume_ratio ≥ 1.05 | 동일 | 20기간 SMA 대비 |

**진입 최종 조건**: score ≥ 4/6 AND 4H 추세 필터(price vs ema_trend) AND ADX ≥ 27.5

**문서 vs 코드 차이점**:
- PRD 원본에는 "EMA 9/21 골든/데드 크로스"만 기재 → **실제 코드는 6점 스코어 시스템으로 대폭 강화됨**
- RSI 필터: PRD는 30-70 → **코드는 LONG: 50-70, SHORT: 30-50 (중앙선 기반으로 변경됨)**

### 3.2 청산 신호 (check_exit_signal)

| 우선순위 | 조건 | 청산가 | exit_reason |
|----------|------|--------|-------------|
| 1 | SL 도달 (low ≤ sl / high ≥ sl) | sl_price | SL |
| 2 | TP 도달 (high ≥ tp / low ≤ tp) | tp_price | TP |
| 3 | 소프트 스탑 (N봉 연속 SL 돌파) | close | SOFT_STOP |
| 4 | EMA 역교차 | close | SIGNAL |
| 5 | RSI 극단 (>80 / <20) | close | RSI_EXTREME |

**코드 확인**: 실매매에서는 `check_bar_hl=False`로 호출 → **SL/TP는 서버 측(Bybit)에서 처리하고, 봇은 SOFT_STOP/SIGNAL/RSI_EXTREME만 담당**. 이는 합리적인 설계.

### 3.3 SL/TP 계산 기준

```
LONG: entry_price = close × (1 - 0.05%)
      SL = entry_price - ATR × 1.5
      TP = entry_price + ATR × 3.0

SHORT: entry_price = close × (1 + 0.05%)
       SL = entry_price + ATR × 1.5
       TP = entry_price - ATR × 3.0
```

**코드 검증**: `main.py:366-373` - entry_price(리밋 오프셋 적용 후) 기준으로 SL/TP 계산. 백테스트 엔진과 일치 확인.

### 3.4 레짐 판별

```python
TREND: ADX ≥ 27.5 AND atr_expand_ratio ≥ 1.05
CHOP:  그 외
```

**현재 설정**: CHOP_LOCK_ENABLED=False, CHOP_SCORE_PENALTY=0 → CHOP 구간에서도 진입 가능 (보수적 기본값)

### 3.5 확인봉 시스템

**현재 설정**: CONFIRM_MODE="OFF" → 비활성화 상태. 코드는 구현 완료(LEGACY/OFF/CHOP_ONLY/ATR_EXPAND_ONLY 4모드)되었으나 P1.5 결과에서 비용이 크다고 판단하여 OFF.

---

## 4. 리스크 관리 코드 검증

### 4.1 포지션 사이징 (`core/risk_manager.py:calc_position_size`)

```python
qty = (balance × RISK_PER_TRADE) / (ATR × ATR_SL_MULTIPLIER)
    = (balance × 0.02) / (ATR × 1.5)
```

**코드 확인**: ATR ≤ 0 시 0 반환, 최소 주문량(0.01 ETH) 미달 시 최소 주문량으로 보정. **마진 체크는 main.py에서 별도 수행** (필요 마진 > 잔고의 95% 시 스킵).

### 4.2 리스크 게이트 (`validate_entry`)

| 체크 | 기준 | 코드 확인 |
|------|------|-----------|
| 일일 손실 | daily_pnl ≤ -(balance × 6%) | **확인됨** |
| 연속 손실 | 최근 N거래 중 마지막 3연패 | **확인됨** - 거래 수 < 3이면 통과 |
| 최대 DD | (peak - balance) / peak ≥ 20% | **확인됨** - peak ≤ 0이면 통과 |
| MAX_POSITIONS | 동시 포지션 ≤ 1 | **확인됨** - main.py:332-334에서 별도 체크 |

### 4.3 Paper 모드 리스크 특이사항

**코드 확인**: Paper 모드에서는 `daily_pnl=0, recent=[]`로 고정 → **일일손실/연속손실 체크가 사실상 비활성화됨**. 이는 의도적 설계이나, Paper 모드의 리스크 테스트 정확도를 떨어뜨림.

---

## 5. 모듈별 구현 상세

### 5.1 config/settings.py

**총 38개 설정값** - 모두 하드코딩 또는 환경변수 기반. 코드와 문서 간 값 일치 확인:

| 파라미터 | 문서 값 | 코드 값 | 일치 |
|----------|---------|---------|------|
| EMA_FAST/SLOW/TREND | 9/21/50 | 9/21/50 | O |
| RSI_PERIOD | 14 | 14 | O |
| ATR_PERIOD | 14 | 14 | O |
| ATR_SL/TP 배수 | 1.5/3.0 | 1.5/3.0 | O |
| RISK_PER_TRADE | 2% | 0.02 | O |
| MAX_DAILY_LOSS | 6% | 0.06 | O |
| MAX_CONSECUTIVE_LOSSES | 3 | 3 | O |
| MAX_DRAWDOWN | 20% | 0.20 | O |
| LEVERAGE | 3 | 3 | O |
| FEE_MAKER/TAKER | 0.02%/0.055% | 0.0002/0.00055 | O |

### 5.2 data/indicators.py

7개 지표 함수, 모두 `ta` 라이브러리 사용:
- EMA(9, 21, 50), RSI(14), ATR(14), ADX(14), Volume SMA(20), ATR Regime(20)
- `add_indicators_1h()`: 1H봉에 7개 지표 일괄 추가
- `add_indicators_4h()`: 4H봉에 EMA_TREND만 추가

### 5.3 data/fetcher.py

- `fetch_ohlcv()`: ccxt로 OHLCV fetch → DataFrame 변환 → 중복 제거 + 정렬
- `fetch_market_data()`: 1H(100봉) + 4H(100봉) fetch + 지표 계산 반환

### 5.4 data/database.py

4개 테이블 (trades, balance_snapshots, daily_performance, bot_state)
- `CREATE TABLE IF NOT EXISTS` 사용 → 기존 DB 호환
- 매 호출마다 새 connection → 스레드 안전하지만 성능 오버헤드 있음 (현재 규모에서 문제 없음)

### 5.5 core/exchange.py

- Real 모드: ccxt.bybit 사용, `fetch_balance`, `fetch_positions`, `create_order`, `set_sl_tp` 등
- Paper 모드: 인메모리 포지션/주문/잔고 관리, 실시간 가격은 Bybit에서 fetch
- Paper SL/TP: `get_position()` 호출 시 현재 가격과 SL/TP 비교 → 자동 청산

### 5.6 core/order_manager.py

- `place_entry_order()`: Limit 주문 생성 + DB 기록
- `check_pending_order()`: 체결 확인 → SL/TP 설정 또는 미체결 취소
- `handle_exit()`: Market 주문 청산 + PnL 계산 + DB 업데이트 + 텔레그램 알림
- `sync_state()`: 재시작 시 DB↔거래소 상태 교차검증 (5가지 시나리오 처리)
- `_set_sl_tp()`: 2회 재시도 → 최종 실패 시 시장가 강제 청산 (fail-safe)

### 5.7 core/strategy.py

- `analyze_signal()`: 6점 스코어 + 추세 필터 + ADX 잠금 + 확인봉 → SignalAnalysis 반환
- `check_exit_signal()`: 5단계 청산 조건 체크
- `_soft_stop_triggered()`: N봉 연속 SL 돌파 시 close 가격으로 청산 (슬리피지 방지)

### 5.8 main.py

- Graceful shutdown: SIGINT/SIGTERM 핸들링
- Preflight check: API 연결 + 최소 잔고($10) + 텔레그램 확인
- 매시 정각+10초 루프: 데이터 수집 → 잔고 확인 → 미체결 체크 → 포지션 체크 → 청산/진입 판단 → 스냅샷 저장
- 일자 변경 시 전일 리포트 + 성과 저장

### 5.9 run_bot.sh

- `set -euo pipefail` 엄격 모드
- `wait` + if/else로 exit code 캡처 (검증 결과 문서에서 수정 이력 확인)
- 5분 내 3회 크래시 시 자동 중단

### 5.10 backtest/engine.py + report.py

- 1H/4H 데이터 fetch → 지표 계산 → 60일 워밍업 → 시뮬레이션 루프
- Limit 주문 시뮬: close ± 0.05%
- SL/TP: high/low 기반 체크 (1H 봉 내 도달 여부)
- 성과 지표 19개 + Plotly 차트 HTML 생성

---

## 6. 문서 vs 코드 불일치 사항

### 6.1 불일치 (수정 필요)

| # | 항목 | 문서 기재 | 실제 코드 | 심각도 |
|---|------|-----------|-----------|--------|
| 1 | RSI 진입 필터 | PRD: 30-70 범위 | LONG: 50-70, SHORT: 30-50 (중앙선 기반) | 낮음 (코드가 더 발전) |
| 2 | daily_performance 저장 | starting_balance 포함 | `save_daily_performance()`에서 starting_balance 미전달 → NULL | 중간 |
| 3 | Phase 4 상태 | CLAUDE.md: "완료" | Gate C 미검증 (주문 라이프사이클 실거래 미확인) | 높음 |

### 6.2 문서 대비 코드가 추가 구현한 기능 (문서 미반영)

| # | 기능 | 위치 |
|---|------|------|
| 1 | Paper 트레이딩 모드 | exchange.py, main.py |
| 2 | EXCHANGE_CLOSED fill 기반 정산 | main.py:_resolve_exchange_closed() |
| 3 | SL/TP fail-safe (재시도+강제청산) | order_manager.py:_set_sl_tp() |
| 4 | 확인봉 슬리피지 측정 | backtest/engine.py (confirm_delay_bars, confirm_slippage_atr) |

---

## 7. 발견된 이슈 및 리스크

### 7.1 P0 (즉시 대응 필요)

| # | 이슈 | 위치 | 영향 |
|---|------|------|------|
| 1 | **Gate C 미검증** | 전체 시스템 | 실제 주문 생성 → 체결 → SL/TP 작동 → 청산까지의 전체 라이프사이클이 실거래에서 한 번도 확인되지 않음 |

### 7.2 P1 (조기 대응 권장)

| # | 이슈 | 위치 | 영향 |
|---|------|------|------|
| 1 | daily_performance에 starting_balance NULL | database.py:save_daily_performance() | 대시보드에서 일일 시작잔고 표시 불가 |
| 2 | Paper 모드에서 리스크 체크 비활성 | main.py:337-340 | daily_pnl=0, recent=[] 고정으로 일일손실/연패 체크 무효화 |
| 3 | 대시보드 미실현 손익 미표시 | dashboard/app.py | balance_snapshots에 unrealized_pnl 저장하지만 대시보드에 미노출 |
| 4 | 180일 백테스트 수익률 음수 | codex_p2_result.md | 기본 설정 기준 180일 -2.55%, CHOP_LOCK 시 +9.61%이나 기본 설정에 미반영 |

### 7.3 P2 (개선 권장)

| # | 이슈 | 위치 | 영향 |
|---|------|------|------|
| 1 | 텔레그램 메시지 큐잉 없음 | notify/telegram.py | API 지연 시 메인 루프 블로킹 가능 (실제 영향은 미미) |
| 2 | DB 스키마 버저닝 없음 | database.py | 향후 스키마 변경 시 마이그레이션 수동 필요 |
| 3 | 하드코딩된 값 | main.py (balance<10, 0.95) | settings.py로 이동 권장 |
| 4 | 대시보드 타임존 미표시 | dashboard/app.py | UTC 기준이나 표시 없음 |

---

## 8. 테스트 현황

### 8.1 테스트 파일 존재 여부

| 테스트 파일 | 대상 모듈 | 존재 |
|-------------|-----------|------|
| test_risk_manager.py | core/risk_manager.py | O |
| test_strategy.py | core/strategy.py | O |
| test_order_manager.py | core/order_manager.py | O |
| test_indicators.py | data/indicators.py | O |
| test_database.py | data/database.py | O |
| test_backtest_engine.py | backtest/engine.py | O |
| conftest.py | 공통 fixture | O |

### 8.2 미비 테스트

| 대상 | 테스트 파일 | 비고 |
|------|-------------|------|
| core/exchange.py | 없음 | Paper 모드 로직 테스트 필요 |
| main.py | 없음 | run_cycle 통합 테스트 필요 |
| notify/telegram.py | 없음 | mock 기반 테스트 가능 |
| dashboard/app.py | 없음 | UI 테스트 (낮은 우선순위) |

---

## 9. 의존성 현황

| 패키지 | 버전 요구 | 용도 |
|--------|-----------|------|
| ccxt | ≥4.0.0 | Bybit API 연동 |
| pandas | ≥2.0.0 | 데이터 처리 |
| ta | ≥0.11.0 | 기술적 지표 계산 |
| python-dotenv | ≥1.0.0 | 환경변수 로드 |
| plotly | ≥5.18.0 | 차트 시각화 |
| requests | ≥2.31.0 | 텔레그램 API |
| streamlit | ≥1.30.0 | 대시보드 |
| pytest | ≥8.0.0 (dev) | 테스트 |
| pytest-cov | ≥5.0.0 (dev) | 커버리지 |

---

## 10. 아키텍처 평가

### 10.1 강점

1. **모듈 분리 우수**: config/core/data/backtest/notify/dashboard가 명확히 분리됨
2. **신호 함수 통일**: `analyze_signal()` 하나로 실매매/백테스트 동일 로직 보장
3. **4중 리스크 관리**: 1회 2% → 일일 6% → 3연패 → MDD 20% 단계적 안전장치
4. **서버/봇 이중 보호**: Bybit SL/TP(서버) + 봇 소프트스탑/시그널 청산 이중 안전망
5. **Fail-safe 설계**: SL/TP 설정 실패 → 재시도 → 강제 시장가 청산 → 텔레그램 알림
6. **Graceful shutdown**: SIGINT/SIGTERM 핸들링 + 1초 단위 종료 체크
7. **자동 재시작**: run_bot.sh의 크래시 감지 + 윈도우 기반 자동 재시작 제한

### 10.2 약점

1. **Gate C 미검증**: 가장 핵심인 주문 라이프사이클이 실거래에서 확인되지 않음
2. **180일 장기 수익률 음수**: 기본 설정 기준으로 장기 수익이 나지 않음
3. **Paper 모드 리스크 격리**: 리스크 체크가 사실상 꺼져 있어 Paper 결과의 신뢰도 제한적

---

## 11. 백테스트 성과 요약 (문서 기재 + 코드 설정 기반)

### 90일 (최신 P1 설정)

| 지표 | 값 |
|------|-----|
| 수익률 | +6.75% |
| 거래 수 | 12 |
| 승률 | 50% |
| 수익 팩터 | 1.97 |
| MDD | 6.17% |
| 샤프 비율 | 2.24 |

### 180일 (기본 설정)

| 지표 | 값 |
|------|-----|
| 수익률 | -2.55% |
| 비고 | CHOP_LOCK 적용 시 +9.61% |

**주의**: 180일 장기 성과가 기본 설정으로 음수이며, CHOP_LOCK을 켜면 개선되나 현재 `CHOP_LOCK_ENABLED = False`로 설정되어 있음.

---

## 12. 결론 및 권장 사항

### 12.1 전체 판정

| 영역 | 판정 | 근거 |
|------|------|------|
| 코드 품질 | **PASS** | 모듈 분리, 에러 핸들링, fail-safe 설계 양호 |
| 전략 구현 | **PASS** | PRD 대비 강화된 6점 스코어 시스템, 5단계 청산 |
| 리스크 관리 | **PASS** | 4중 안전장치 + SL/TP fail-safe |
| 실전 검증 | **CONDITIONAL** | Gate C(주문 라이프사이클) 미검증 |
| 장기 수익성 | **주의** | 180일 기본 설정 -2.55%, 파라미터 조정 필요 |

### 12.2 즉시 조치 사항

1. **Gate C 검증 실시**: 테스트넷에서 최소 1회 전체 주문 라이프사이클(진입→체결→SL/TP 설정→청산) 확인 필수
2. **CHOP_LOCK 설정 검토**: 180일 백테스트에서 CHOP_LOCK=True가 +9.61%로 유의미 개선. 활성화 여부 결정 필요
3. **daily_performance starting_balance 수정**: `save_daily_performance()`에 starting_balance 전달 로직 추가

### 12.3 운영 투입 전 체크리스트

- [ ] Gate C: 테스트넷 주문 라이프사이클 1회 이상 완주
- [ ] 테스트넷 1주일 연속 운영 안정성 확인
- [ ] CHOP_LOCK 활성화 여부 최종 결정
- [ ] Paper 모드 리스크 체크 정상화 (선택)
- [ ] 대시보드 미실현 손익 표시 (선택)
- [ ] exchange.py Paper 모드 유닛 테스트 추가 (선택)

---

> 본 보고서는 실제 소스코드를 기준으로 작성되었으며, docs 폴더의 문서는 교차검증 용도로만 활용하였습니다.
