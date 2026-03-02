# codex_validate_result02 - 후속 재검수 결과 (환경 수정 반영)

작성일: 2026-03-02 (KST)  
기준: `codex_validate_plan01.md` 게이트형 A→G 재실행

## 요약 판정
- **NO-GO (현 시점 유지)**

### 개선된 점
1. Bybit 테스트넷 API 접근 정상화
   - `Exchange().get_balance()` 성공 (`balance=10000.0`)
2. 텔레그램 전송 경로 정상화
   - `TelegramNotifier.send_message()` 재검수 시 에러 없이 호출 완료

### 여전히 차단되는 점
1. `run_bot.sh` 크래시 감지 로직 결함(High)
   - 비정상 종료를 정상 종료로 오판
2. 실주문 라이프사이클(C 게이트) 실증 미완료
   - 관찰 시간 내 신호 `HOLD`로 주문 이벤트 미발생

---

## Gate별 결과

### Gate A — PASS
- 구문 검증 PASS
- 30일 백테스트 PASS (`backtest_result.html` 갱신 확인)
- API 키 공란 프리플라이트 차단 PASS

### Gate B — PASS(조건부)
- `DRY_RUN=true`로 메인 루프 기동/프리플라이트/사이클 실행 정상
- DB 정합성:
  - `open_count=0`
  - `closed_no_exit_ts=0`
- 참고:
  - 실시간 사이클에서 신호가 `HOLD`라 `[DRY_RUN]` 주문 로그는 미발생
  - 대신 `OrderManager` 단위 스모크에서 DRY_RUN 주문 미실행 확인 (`exchange_calls=[]`)

### Gate C — 보류 (실증 미완료)
- `DRY_RUN=false` 실주문 모드 기동 자체는 정상
- 관찰 창(5분) 동안 신호 `HOLD`로
  - 진입→미체결취소
  - 체결→SL/TP
  - 시그널/RSI 청산
  중 어느 것도 발생하지 않음

### Gate D — PASS(운영 실사례 보류)
- `_resolve_exchange_closed` 단위 4케이스 PASS:
  - 부분체결
  - 과체결 캡
  - 0수량 방어
  - 부족체결 경고
- 운영 DB에서 `EXCHANGE_CLOSED` 실제 행은 아직 0건

### Gate E — PASS
- 시간 경계 검증 PASS:
  - `2026-03-02T23:59:59Z -> 2026-03-03T00:00:10Z`
- UTC 일일 집계 함수 호출 정상 (`today_count == by_date_count`)

### Gate F — FAIL (High)
- `sync_state()` 단위 시나리오 PASS
- `run_bot.sh` 실패:
  - 의도적으로 키 공란 환경에서 실행 시 `main.py`는 에러 종료했지만
  - `run_bot.sh`는 `정상 종료 (exit 0)`로 오판
- 원인 지점:
  - `wait "$BOT_PID" || true`
  - 직후 `EXIT_CODE=$?`가 0 고정되는 구조

### Gate G — PASS
- Streamlit 대시보드 기동 확인 (headless, 포트 8533)
- 텔레그램 스모크 전송 호출 성공

---

## 핵심 결론
1. 사용자 환경 수정(테스트넷 IP, 텔레그램)은 정상 반영됨.
2. 남은 주요 차단 이슈는 **`run_bot.sh` 종료코드 오판 버그**.
3. 실주문 이벤트는 시장 조건상 미발생이므로 C 게이트는 관찰 창 추가 필요.

---

## 권장 다음 액션
1. `run_bot.sh` 종료코드 처리 버그 패치
2. 패치 후 Gate F 재검증
3. 실주문 관찰 창 연장(예: 6시간)으로 Gate C 실증 완료
