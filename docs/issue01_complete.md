# issue01 완료 보고

## 결과
요청 사항(실계정 잔고 없음 환경에서 가상 매매 지원 + DRY_RUN 부작용 제거) 구현 완료.

## 변경 파일
- `config/settings.py`
- `.env.example`
- `core/exchange.py`
- `main.py`
- `docs/issue01_plan.md`
- `docs/issue01_complete.md`

## 구현 내용
1. 페이퍼 트레이딩 모드 추가
- `PAPER_TRADING`, `PAPER_INITIAL_BALANCE` 반영
- 실서버/테스트넷 시세는 유지하고, 주문/포지션/체결/잔고는 가상 처리

2. 가상 체결 엔진 구현 (`core/exchange.py`)
- limit 주문 생성 및 가격 조건 체결 판정
- market 청산 체결, 수수료 포함 실현손익 반영
- SL/TP 트리거를 가상으로 처리
- `fetch_recent_trades()`로 가상 청산 체결내역 제공

3. DRY_RUN 안전화
- `set_leverage`, `set_sl_tp`를 `DRY_RUN`에서 강제 스킵

4. main 보정
- `PAPER_TRADING=true`에서 API 키 필수 체크 해제
- 프리플라이트 잔고 검사 분기
- 일일 수익률 기준 잔고를 모드별로 분기
- 페이퍼 모드에서 기존 DB 이력으로 리스크 차단되는 문제 완화

## 검증
1. 문법 검증
- 명령: `uv run python -m py_compile main.py run_backtest.py core/*.py data/*.py notify/*.py dashboard/*.py config/settings.py`
- 결과: 통과

2. 페이퍼 모드 스모크
- 명령:
- `timeout 35s env TESTNET=false PAPER_TRADING=true PAPER_INITIAL_BALANCE=100 DRY_RUN=false BYBIT_API_KEY= BYBIT_API_SECRET= uv run python main.py`
- 확인 로그:
- `Bybit mainnet connected (PAPER_TRADING enabled)`
- `[PAPER] set_leverage skipped (3x)`
- `[PAPER] Limit sell order: ...`
- `SHORT 진입 주문: ...`
- 결과: API 키 없이 시작 + 가상 주문 생성 확인

3. DRY_RUN 스모크
- 명령:
- `timeout 20s env TESTNET=false PAPER_TRADING=true DRY_RUN=true ... uv run python main.py`
- 확인 로그:
- `[DRY_RUN] set_leverage skipped`
- `[DRY_RUN] SHORT 진입 ... -> 주문 생략`
- 결과: 주문/레버리지 부작용 없이 안전 실행 확인

## 사용 방법
1. 실서버 시세 + 가상 매매
- `TESTNET=false`
- `PAPER_TRADING=true`
- `DRY_RUN=false`

2. 완전 드라이런(주문 생략)
- `DRY_RUN=true`

## 참고
- 실행 시 간헐적으로 `fatal: bad revision 'HEAD'` 한 줄이 출력될 수 있으나,
가상 매매 기능 동작에는 직접 영향이 없었다.
