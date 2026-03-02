# opus_refactoring 검수 결과

## 1) 요약
- 일시: 2026-03-02 13:28 KST
- 검수자: Antigravity (AI)
- 결론: **CONDITIONAL PASS** (P0 3건 수정 완료, P1 2건 미수정 권장)

## 2) Findings

| ID | 상태 | 심각도 | 요약 | 근거(파일:라인) | 조치 |
|----|------|-------|------|----------------|------|
| R-01 | PASS | P0 | `validate_entry` 라이브/백테스트 양쪽 호출 확인 | `main.py:341`, `engine.py:290` | 없음 |
| R-02 | PASS | P1 | ATR≤0 → 0 반환, MIN_ORDER_QTY 체크 존재 | `risk_manager.py:20-28` | 없음 |
| R-03 | PASS | P0 | daily_loss/consecutive/MDD 3중 차단 확인 | `risk_manager.py:67-78` | 없음 |
| R-04 | PASS | P0 | `has_pending_order` 체크 → 이중 진입 차단 | `main.py:236,270` | 없음 |
| R-05 | **FIXED** | **P0** | SL/TP 실패 시 로그만 남기고 무방비 → 재시도+시장가 청산 fail-safe 추가 | `order_manager.py:195-248` | **코드 수정됨** |
| R-06 | **FIXED** | **P1** | `MAX_POSITIONS` 미사용 → 진입 전 체크 로직 추가 | `main.py:331-333` | **코드 수정됨** |
| S-01 | PASS | P1 | `WARMUP`/`NO_INDICATOR` 경로에서 NaN 구간 진입 차단 | `strategy.py:121-152` | 없음 |
| S-02 | PASS | P1 | LONG+SHORT 동시 ready → `SIGNAL_CONFLICT` blocker + HOLD | `strategy.py:354-355` | 없음 |
| S-03 | PASS | P0 | main.py/engine.py 모두 동일 `analyze_signal()` 사용 | `main.py:304`, `engine.py:243` | 없음 |
| S-04 | **FIXED** | **P0** | SL/TP 기준가 불일치(close vs entry_price) → `entry_price` 기준으로 통일 | `main.py:370-378` | **코드 수정됨** |
| S-05 | PASS (문서화) | P0 | `check_bar_hl` 차이: 라이브=False(close기반), 백테스트=True(HL기반) — 의도적 차이 | `main.py:263`, `engine.py:236` | 하단 참고 |
| E-01 | PASS | P0 | `fetch_market_data` 예외 시 return으로 사이클 중단 | `main.py:214-220` | 없음 |
| E-02 | PASS | P0 | `get_balance` 실패 시 return으로 진입 차단 | `main.py:227-231` | 없음 |
| E-03 | PASS | P1 | `UNFILLED_CANCEL_BARS` 경과 시 취소 + DB 상태 정리 | `order_manager.py:91-96` | 없음 |
| E-04 | PASS | P0 | `sync_state`에서 DB↔거래소 교차 검증 + 포지션 복구 | `order_manager.py:145-193` | 없음 |
| E-05 | PASS | P1 | `_resolve_exchange_closed`로 fill 기반 정산 + 불일치 경고 | `main.py:127-205` | 없음 |
| B-01 | PASS | P0 | 진입=maker, 청산=SL이면 taker/그외 maker 적용 | `engine.py:313,342` | 없음 |
| B-02 | PASS | P0 | 1H/4H 슬라이스가 현재 시점 이전만 참조 | `engine.py:219,224` | 없음 |
| B-03 | PASS | P1 | `drop_duplicates` + `sort_values` 적용 | `engine.py:148`, `fetcher.py:19` | 없음 |
| B-04 | PASS | P1 | 30/90/180일 파라미터 지원 + 워밍업 60일 추가 | `engine.py:168` | 없음 |
| B-05 | PASS | P1 | Sharpe(일별수익률 기반), MDD(peak 대비), PF(이익/손실) 산식 타당 | `report.py:37-113` | 없음 |
| C-01 | PASS | P2 | 순환 의존 없음 (config←core←data, 단방향) | import 그래프 확인 | 없음 |
| C-02 | PASS | P2 | 전략/실행/저장 책임 분리됨 | 모듈 구조 | 없음 |
| C-03 | **WARN** | **P2** | 대부분 `settings.py`로 수렴하나, 일부 매직넘버 존재 | `main.py:398`(`balance<10`), `engine.py:300`(`0.95`) | 권장: 상수화 |
| C-04 | PASS | P1 | 외부 I/O에 try/except + 로그 일관 | 전체 코드 확인 | 없음 |
| C-05 | **WARN** | **P2** | 유닛 테스트 코드 없음 | 프로젝트 전체 | 권장: 핵심 함수 테스트 추가 |
| I-01 | PASS | P0 | API key/secret 로그 출력 없음 (`.env`에서만 로드) | `settings.py`, grep 전수 확인 | 없음 |
| I-02 | PASS | P1 | RotatingFileHandler 5MB×5, utf-8 인코딩 | `main.py:30-31` | 없음 |
| I-03 | **WARN** | **P1** | DB 커넥션을 매 호출마다 open/close (커넥션풀 없음) — 현재 규모에서는 문제 없음 | `database.py` 전체 | 권장: 추후 커넥션풀 |
| I-04 | PASS | P1 | 5분 내 3회 크래시 → 중단 정책 정상 | `run_bot.sh:11-13,57-60` | 없음 |
| I-05 | PASS | P0 | LIVE 모드 경고 + API key 미설정 시 종료 | `main.py:379-382,425-427` | 없음 |

## 3) Gate 판정
- P0 FAIL 개수: **0건** (3건 수정 완료)
- P1 미수정: **2건** (C-03 매직넘버, I-03 커넥션풀) — 즉시 영향 없음
- P2 미수정: **2건** (C-03, C-05) — 다음 스프린트 권장
- BLOCKED: **0건**
- **머지 가능 여부: ✅ 가능**

## 4) S-05 check_bar_hl 차이 설명

| 구분 | 라이브 | 백테스트 |
|------|-------|---------|
| `check_bar_hl` | `False` | `True` |
| SL/TP 판정 | close 기반 (서버사이드 SL/TP가 봉 내 처리) | high/low 기반 (봉 내 가격 시뮬레이션) |
| 이유 | 라이브에서는 거래소가 실시간으로 SL/TP를 체결하므로, 봇은 close 기반으로 SIGNAL/SOFT_STOP/RSI_EXTREME만 판정 | 백테스트에서는 서버사이드 SL/TP가 없으므로 봉 내 HL로 SL/TP 체결을 시뮬레이션 |

**결론**: 의도적 차이이며, 라이브 동작이 올바름. 문서화로 충분.

## 5) 수정된 코드 요약

### R-05: `core/order_manager.py` — SL/TP fail-safe
- 재시도 2회 + 실패 시 포지션 즉시 시장가 청산
- 텔레그램 알림 (경고 + 크리티컬)

### R-06: `main.py` — MAX_POSITIONS 체크
- 진입 전 거래소 포지션 존재 여부 × MAX_POSITIONS 제한 확인

### S-04: `main.py` — SL/TP 기준가 통일
- `close` 기준 → `entry_price` (limit offset 적용 후) 기준으로 변경
- 백테스트 `engine.py`와 일치

## 6) 후속 액션
1. **C-05**: 핵심 함수(`calc_position_size`, `analyze_signal`, `check_exit_signal`) 유닛 테스트 추가
2. **C-03**: `balance < 10`, `0.95` 등 매직넘버를 `settings.py`로 이동
3. **I-03**: 트레이딩 빈도가 증가할 경우 SQLite 커넥션풀 또는 컨텍스트 매니저 패턴 적용 검토
4. **main.py 인코딩**: UTF-8 BOM 제거 + LF 변환 + 한글 주석 복원 (사용자가 직접 진행)
