# issue01 계획

## 목표
실계정 잔고가 없어도 봇이 중단되지 않도록, 실서버 시세 기반 가상 매매를 지원한다.

## 구현 범위
1. 설정
- `PAPER_TRADING`: 가상 매매 모드 on/off
- `PAPER_INITIAL_BALANCE`: 가상 시작 잔고

2. Exchange 확장
- `PAPER_TRADING=true`일 때:
- Bybit 공개 시세(OHLCV, ticker) 사용
- 주문/포지션/체결내역/잔고는 인메모리 가상 처리
- 지원 동작:
- limit 진입 주문 생성/체결 판정
- market 청산 체결 및 실현손익 반영
- SL/TP 서버체결 시뮬레이션
- 체결내역 조회(`fetch_recent_trades`) 제공

3. DRY_RUN 안전화
- `set_leverage`, `set_sl_tp`를 `DRY_RUN`에서 강제 스킵

4. main 진입/프리플라이트 보정
- `PAPER_TRADING=true`면 API 키 필수 체크 우회
- 프리플라이트 잔고 검사 분기
- 일일 수익률 기준 잔고를 모드별로 계산
- `INITIAL_BALANCE` vs `PAPER_INITIAL_BALANCE`

5. 리스크 입력값 분리(페이퍼 모드)
- 기존 DB 이력(실거래/테스트넷) 오염으로 페이퍼 진입이 막히지 않도록 분리
- peak/daily/recent 입력값을 페이퍼 세션 기준으로 처리

## 검증 계획
1. 정적 검증
- `uv run python -m py_compile ...`

2. 페이퍼 스모크
- `TESTNET=false PAPER_TRADING=true DRY_RUN=false uv run python main.py`
- 기대: API 키 없이 시작 + 가상 limit 주문 생성 로그 확인

3. DRY_RUN 스모크
- `TESTNET=false PAPER_TRADING=true DRY_RUN=true uv run python main.py`
- 기대: `[DRY_RUN] set_leverage skipped`, 주문 생략 로그 확인
