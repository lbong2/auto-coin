# codex_fetch01 패치 기록

작성일: 2026-03-02 (KST)

## 목적
- 자정 경계 시간 계산 이슈 보정
- 일일손익 집계 기준을 `청산 시각(exit_timestamp, UTC)`으로 고정
- `EXCHANGE_CLOSED`(거래소에서 이미 청산) 처리 시 0 PnL 고정 기록을 완화해 체결 기반 사후정산 정확도 개선

## 변경 파일
- `main.py`
- `data/database.py`

## 상세 변경

### 1) 일일 리포트 날짜-데이터 불일치 수정
- 문제:
  - 일일 리포트는 `last_report_date`를 제목으로 보내지만,
  - 내부 조회는 `get_today_trades()`를 호출해 "현재일" 데이터를 집계할 수 있었음.
- 조치:
  - `data/database.py`에 `get_trades_by_utc_date(date_str)` 추가
  - `main.py`의 `send_daily_report()`에서 `db.get_trades_by_utc_date(date)` 사용
- 효과:
  - 리포트 제목 날짜와 집계 데이터 날짜가 정확히 일치

### 2) EXCHANGE_CLOSED 사후정산 정확도 개선
- 문제:
  - 기존 로직은 단순 가중평균/합산으로 처리하고, 체결 수량 0 분기 방어가 약했음.
- 조치:
  - `_resolve_exchange_closed()`에서 청산 체결을 시간순 정렬 후
    포지션 수량(`qty`)만큼 누적 반영하도록 변경
  - 마지막 체결은 필요한 수량만 부분 반영(수수료도 비례 반영)
  - 유효 수량 0일 때 안전하게 `(0, 0, 0)` 반환
  - 캡처된 체결 수량이 포지션 수량보다 부족하면 경고 로그 출력
- 효과:
  - 수량 과대/과소 반영 가능성 감소
  - 분모 0 등 예외성 케이스 방어 강화

### 3) 사후정산 직후 잔고 정합성 개선
- 조치:
  - `EXCHANGE_CLOSED` 처리 후 `balance = exchange.get_balance()` 재조회
- 효과:
  - 동일 사이클 내 알림/리스크 계산에서 최신 잔고 사용

## 검증
- 문법 검증:
  - `python -m py_compile main.py data/database.py`
- 기능 검증 포인트:
  - UTC 날짜 변경 직후 전일 리포트가 전일 데이터로 집계되는지
  - `EXCHANGE_CLOSED` 발생 시 DB에 `exit_price/pnl/fee`가 0 고정이 아닌 체결 기반으로 기록되는지

## 참고
- 현재 저장소는 초기 커밋 전 상태여서 `git diff` 히스토리 기반 비교는 불가.
- 이번 문서는 파일 기반 비교 결과를 기준으로 작성.
