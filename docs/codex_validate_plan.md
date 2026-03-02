# codex_validate_plan01 - 통합 검수 계획

작성일: 2026-03-02 (KST)  
대상 프로젝트: `auto_coin` (Phase 1~4 완료 상태)

## 1) 검수 목표
- 실매매 봇이 **전략/리스크/주문/DB/알림/대시보드/복구**까지 PRD 의도대로 동작하는지 검증한다.
- 특히 최근 수정된 항목(UTC 시간 계산, 일일손익 기준, `EXCHANGE_CLOSED` 사후정산)이 운영 데이터에 왜곡 없이 반영되는지 확인한다.
- “실서버 투입 가능” 여부를 판단할 수 있는 **합격/불합격 기준**을 남긴다.

## 2) 검수 범위
- 포함:
  - `main.py`, `core/*`, `data/*`, `notify/telegram.py`, `dashboard/app.py`, `run_bot.sh`
  - DB 파일 `data.db` (스키마/집계/정합성)
  - 테스트넷 운영 시나리오
- 제외:
  - PRD 자체 변경
  - 전략 파라미터 튜닝(EMA/RSI/ATR 값 최적화)
  - 실서버 자금 운용 성과 평가(장기 수익성)

## 3) 검수 방식 개요
- 3단계로 진행:
  1. 정적/기초 검증 (실행 전)
  2. DRY_RUN + 테스트넷 기능 검증 (단기)
  3. 장애/복구/데이터 정합성 검증 (운영 관점)

---

## 4) 사전 준비
1. 환경
- WSL 로그인 셸로 실행
- Python/의존성 설치

2. 설정
- `.env`에 테스트넷 키 설정
- `TESTNET=true`
- 텔레그램 검증 시 `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` 설정

3. 검수 증적 폴더
- `logs/` 및 `data.db` 보존
- 검수 중 명령 출력/스크린샷/SQL 결과를 별도 메모 파일에 기록

---

## 5) 상세 검수 항목

### A. 정적/기초 검증 (Blocking)
1. 구문/임포트 체크
- 명령:
```bash
python -m py_compile main.py run_backtest.py core/*.py data/*.py notify/*.py dashboard/*.py
```
- 합격 기준: 에러 0건

2. 백테스트 최소 실행
- 명령:
```bash
uv run python run_backtest.py 30
```
- 합격 기준:
  - 비정상 종료 없음
  - `backtest_result.html` 생성
  - 콘솔 리포트 출력 정상

3. 프리플라이트 차단 동작
- 케이스:
  - API 키 공란일 때 즉시 종료
  - 잔고 부족(가정) 시 차단 로그
- 합격 기준: 위험 상태에서 진입 루프 시작 안 함

### B. DRY_RUN 동작 검증 (주문 미실행)
1. DRY_RUN 모드
- 명령:
```bash
DRY_RUN=true uv run python main.py
```
- 합격 기준:
  - 진입/청산 로그는 출력
  - 실제 주문 API 호출 없음
  - DB에 OPEN 거래가 불필요하게 누적되지 않음

2. 스케줄링 검증 (UTC 정시 +10초)
- 확인 포인트:
  - 다음 사이클 대기 로그가 자연스럽게 진행
  - 자정 경계에서 예외 없이 다음 날 00:00:10 UTC 계산
- 합격 기준: 스케줄 예외/중단 0건

### C. 테스트넷 주문 라이프사이클 검증
1. 진입 → 미체결 취소
- 조건: 시장가 이탈 시나리오
- 합격 기준:
  - `UNFILLED_CANCEL_BARS` 도달 시 취소 처리
  - `trades`에 상태가 CLOSED(UNFILLED)로 일관 기록

2. 진입 체결 → SL/TP 설정
- 합격 기준:
  - 체결 후 SL/TP 설정 로그 확인
  - 거래소 포지션과 DB OPEN 거래 1:1 일치

3. 시그널/RSI 청산
- 합격 기준:
  - `handle_exit()` 경로에서 exit_price/pnl/fee 기록 정상
  - 텔레그램 청산 알림 수신(설정 시)

### D. `EXCHANGE_CLOSED` 사후정산 검증 (핵심)
1. 시나리오
- 거래소에서 SL/TP로 먼저 청산되어 다음 사이클에서 DB OPEN만 남는 상황

2. 체크 항목
- `main.py`의 `_resolve_exchange_closed()` 경로 진입
- `trades` 테이블에 `exit_price`, `pnl`, `fee`, `exit_reason=EXCHANGE_CLOSED` 저장
- `0,0,0` 고정 저장이 아닌 체결 기반 값 반영

3. 합격 기준
- 사후정산 후 DB CLOSED 전환 정상
- 일일손익 집계(`exit_timestamp` 기준)에 반영됨

### E. 일일 리포트/일일 성과 집계 (UTC 기준)
1. 리포트 날짜 정합성
- 확인 포인트:
  - 일자 변경 시 `last_report_date` 기준 데이터로 리포트 발송
  - `get_trades_by_utc_date(date)` 집계값과 메시지 값 일치

2. `daily_performance` 기록
- 합격 기준:
  - 날짜별 1행 upsert
  - 거래 수/손익/수수료 값이 `trades` 집계와 일치

### F. 재시작/복구/안정성 검증
1. `sync_state()` 상태 조합 검증
- 케이스:
  - DB OPEN + 거래소 포지션 O
  - DB OPEN + 거래소 포지션 X
  - DB OPEN X + 거래소 포지션 O
- 합격 기준:
  - 의도된 분기로 복구/경고/정리 수행

2. `run_bot.sh` 자동재시작
- 케이스:
  - 비정상 종료 후 10초 재시작
  - 5분 내 3회 크래시 시 중단
- 합격 기준: 무한 재기동 방지 동작 확인

### G. 대시보드/알림 검증
1. 대시보드 실행
- 명령:
```bash
uv run streamlit run dashboard/app.py
```
- 합격 기준:
  - 잔고 추이/거래 내역/일별 성과/설정 섹션 정상 렌더링
  - DB 데이터와 화면 수치 불일치 없음

2. 텔레그램 알림
- 합격 기준:
  - 시작/종료/에러/진입/청산/일일리포트 유형별 최소 1건 확인

---

## 6) DB 정합성 검증 SQL
아래 쿼리로 운영 후 데이터 점검:

```sql
-- OPEN 거래 2개 이상이면 이상
SELECT COUNT(*) AS open_count FROM trades WHERE status='OPEN';

-- CLOSED인데 exit_timestamp 없는 행 점검
SELECT id, status, exit_reason FROM trades
WHERE status='CLOSED' AND exit_timestamp IS NULL;

-- UTC 당일 청산 집계 (앱 로직과 비교)
SELECT COUNT(*) AS n, COALESCE(SUM(pnl),0) AS pnl, COALESCE(SUM(fee),0) AS fee
FROM trades
WHERE status='CLOSED'
  AND exit_timestamp >= 'YYYY-MM-DDT00:00:00+00:00'
  AND exit_timestamp <  'YYYY-MM-DDT00:00:00+00:00';

-- daily_performance와 trades 집계 비교용
SELECT date, total_trades, total_pnl, total_fees
FROM daily_performance
ORDER BY date DESC;
```

---

## 7) 합격 기준 (Go/No-Go)
1. Blocking 항목(A) 모두 통과
2. 테스트넷 주문 라이프사이클(C) 핵심 시나리오 3개 통과
3. `EXCHANGE_CLOSED` 사후정산(D) 실값 기록 1회 이상 확인
4. 일일 리포트/일일 성과(E) 날짜 및 집계 일치
5. 복구/재시작(F) 시나리오 통과
6. Critical 결함 0건, High 결함 0건

---

## 8) 산출물
- 검수 실행 로그 (`logs/bot.log`)
- 테스트 케이스 결과표 (Pass/Fail, 재현 절차, 증적 링크)
- 결함 목록 (Severity, 원인, 조치 계획)
- 최종 판정: `GO` 또는 `NO-GO`

---

## 9) 권장 실행 순서 (현실 운영형)
1. A(정적) → B(DRY_RUN)
2. C(테스트넷 주문) + D(사후정산)
3. E(일일 집계) + F(복구/재시작)
4. G(대시보드/알림) 확인 후 최종 판정
