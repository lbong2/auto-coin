# Phase 4: 실전 투입 준비 - 완료

## 완료 항목

### 1. sync_state() SL/TP 복구 + 교차검증 (`core/order_manager.py`)
- 재시작 시 거래소 포지션 존재하면 SL/TP 자동 재설정
- DB ↔ 거래소 4가지 상태 조합 모두 처리:
  - DB OPEN + 거래소 포지션 → SL/TP 복구
  - DB OPEN + 거래소 없음 → 미체결/청산/취소 분기 처리
  - DB 없음 + 거래소 포지션 → 미추적 포지션 경고
  - DB 없음 + 거래소 없음 → 정상 (신규)

### 2. 프리플라이트 검증 (`main.py`)
- `preflight_check()` 함수: API 인증, 최소 잔고, 실서버 경고
- 검증 실패 시 `sys.exit(1)`

### 3. run_cycle 예외 방어 (`main.py`)
- 메인 루프 + 첫 사이클 모두 try/except 감싸기
- 예외 시 텔레그램 에러 알림 + 봇 계속 실행

### 4. 자동재시작 스크립트 (`run_bot.sh`)
- 비정상 종료 시 10초 후 자동 재시작
- 5분 내 3회 이상 크래시 시 중단 (무한루프 방지)
- 정상 종료(exit 0) 시 재시작 안 함

### 5. 드라이런 모드
- `config/settings.py`: `DRY_RUN` 환경변수 추가
- `core/order_manager.py`: DRY_RUN 시 진입/청산 주문 생략, 로그만 출력

### 6. daily_performance 테이블 기록
- `data/database.py`: `save_daily_performance()` 함수 추가
- `main.py`: 날짜 변경 시 `_save_daily_perf()` 호출

## 실전 투입 체크리스트

### 테스트넷 단계
1. `.env` 설정: `TESTNET=true`, 테스트넷 API 키
2. `DRY_RUN=true`로 먼저 신호 확인
3. `DRY_RUN=false`로 테스트넷 실주문 테스트
4. 1~2일 운영 후 로그/대시보드 확인

### 실서버 단계
1. `.env` 변경: `TESTNET=false`, 실서버 API 키
2. $100 USDT를 Bybit 선물 계정에 입금
3. `./run_bot.sh`로 실행 (자동재시작 포함)
4. 1주일간 모니터링 후 파라미터 조정
