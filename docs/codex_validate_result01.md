# codex_validate_result01 - 통합 검수 실행 결과

작성일: 2026-03-02 (KST)  
기준 플랜: `codex_validate_plan01.md` (게이트형 A→G)

## 최종 판정
- **NO-GO (현 시점)**

사유 요약:
1. 테스트넷 실주문 경로가 API IP 바인딩 오류로 진입 불가 (`retCode=10010`)
2. `run_bot.sh`가 비정상 종료를 정상 종료로 오판하는 결함 존재
3. 텔레그램 채팅 설정 오류(`chat not found`)로 알림 검증 실패

---

## Gate 결과

### Gate A (정적/기초) — **PASS**
1. 구문 검증: PASS  
   - `.venv/bin/python -m py_compile ...` 성공
2. 백테스트 스모크(30일): PASS  
   - 정상 종료, `backtest_result.html` 생성 확인
3. 프리플라이트 차단(API 키 공란): PASS  
   - 즉시 종료, 매매 루프 미진입

### Gate B (DRY_RUN) — **FAIL (환경 차단)**
1. DRY_RUN 실행: FAIL  
   - 시작 후 `exchange.set_leverage()` 단계에서 Bybit 권한 오류
   - `PermissionDenied: retCode 10010 (Unmatched IP)`
2. DB 정합성 점검: PASS  
   - `open_count=0`
   - `closed_no_exit_ts=0`

판정: DRY_RUN 자체 로직 결함이 아니라 **API 접근 정책 차단으로 Gate 실패**.

### Gate C (테스트넷 실주문) — **보류/FAIL (환경 차단)**
- 실행 즉시 Gate B와 동일한 IP 바인딩 오류 발생
- 주문 라이프사이클(진입/미체결취소/청산) 실증 불가

### Gate D (`EXCHANGE_CLOSED` 핵심) — **부분 PASS**
1. 단위 검증 4케이스: PASS
- D1 partial exact: PASS
- D2 overfill cap: PASS
- D3 zero amount guard: PASS
- D4 insufficient fill: PASS

2. 운영 실사례 검증: 보류
- `exit_reason='EXCHANGE_CLOSED'` 데이터 0건 (미발생)

### Gate E (UTC 집계/리포트) — **PASS (범위 내)**
1. 시간 경계
- `next_hour_timestamp(2026-03-02T23:59:59Z) -> 2026-03-03T00:00:10Z`: PASS
2. UTC 집계 정합성
- `get_today_trades`, `get_trades_by_utc_date`, SQL count 일치: PASS
3. `daily_performance`
- 현재 데이터 0행 (검증 데이터 부족), 스키마/조회 동작은 정상

### Gate F (복구/재시작) — **FAIL**
1. `sync_state()` 단위 시나리오 4개: PASS
- DB OPEN+포지션 O
- DB OPEN+포지션 X+주문 OPEN
- DB OPEN+포지션 X+주문 CANCELED
- DB 없음+포지션 O

2. `run_bot.sh` 안정성: FAIL (로직 결함)
- 비정상 종료(권한 에러)인데도 `정상 종료(exit 0)`로 판정
- 원인: `wait "$BOT_PID" || true` 뒤 `EXIT_CODE=$?`로 항상 0이 기록됨

### Gate G (대시보드/텔레그램) — **부분 FAIL**
1. 대시보드: PASS
- Streamlit 서버 기동 확인 (`http://localhost:8522`)
2. 텔레그램: FAIL
- `telegram_enabled=True`이나 전송 결과 `400 Bad Request: chat not found`

---

## 주요 결함 목록 (우선순위)

1. **High** — 실주문/DRY_RUN 진입 차단 (운영 차단)
- 증상: `retCode 10010 Unmatched IP`
- 위치: `main.py` 시작 경로에서 `exchange.set_leverage()` 호출 시 발생
- 영향: Gate B/C 모두 실증 불가
- 조치: Bybit API 키 IP 화이트리스트에 실행 IP 등록 또는 IP 제한 해제

2. **High** — `run_bot.sh` 종료 코드 오판
- 증상: 크래시 발생에도 “정상 종료”로 판정하여 재시작/크래시 제한 로직 무력화
- 위치: `run_bot.sh` line 31~36
- 영향: 자동재시작 신뢰성 깨짐
- 조치: `wait` exit code 보존하도록 로직 수정 필요

3. **High** — 텔레그램 알림 미도달
- 증상: `chat not found`
- 위치: `notify/telegram.py` send_message 경로 (설정값 문제)
- 영향: 알림 검수 실패, 운영 모니터링 공백
- 조치: 올바른 chat_id 재설정 및 Bot 대화 권한 확인

---

## 실행 증적
- 로그: `logs/bot.log`
- 결과 파일: `backtest_result.html`
- 검수 시 사용 파일:
  - `main.py`
  - `run_bot.sh`
  - `notify/telegram.py`
  - `data/database.py`

---

## 권고
1. 운영 환경 이슈(키 IP 바인딩, 텔레그램 chat_id)를 먼저 해결
2. `run_bot.sh` 결함 수정 후 Gate F 재검증
3. 이후 Gate B/C를 다시 수행해 실주문 라이프사이클 실증 완료 시 GO 재판정
