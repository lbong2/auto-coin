# Phase 2: 실매매 봇 - 완료 보고

## 완료일: 2026-03-01

## 구현 완료 파일

```
auto_coin/
├── config/
│   └── settings.py         # TESTNET, API 키 .env 로드 추가
├── core/
│   ├── exchange.py         # (신규) Bybit API 래퍼 - 주문, 잔고, 포지션
│   ├── order_manager.py    # (신규) 주문 라이프사이클 관리
│   ├── strategy.py         # (재사용) 매매 신호 생성
│   └── risk_manager.py     # (재사용) 리스크 관리
├── data/
│   ├── fetcher.py          # (신규) 실시간 OHLCV 수집
│   ├── database.py         # (신규) SQLite DB 관리
│   └── indicators.py       # (재사용) 지표 계산
├── main.py                 # (신규) 실매매 메인 루프
└── .env.example            # API 키 템플릿 업데이트
```

## 신규 모듈 상세

### core/exchange.py
- `Exchange` 클래스: ccxt.bybit 래퍼
- 테스트넷/실서버 자동 전환 (`settings.TESTNET`)
- 잔고 조회, 포지션 조회, Limit/Market 주문, SL/TP 설정, 주문 취소/상태 조회

### core/order_manager.py
- `OrderManager` 클래스: 주문 생명주기 관리
- Limit 진입 → 미체결 3봉 후 취소 → 체결 시 서버사이드 SL/TP 설정
- 봇 재시작 시 상태 동기화 (DB + 거래소)

### data/fetcher.py
- `fetch_ohlcv()`: 단일 타임프레임 OHLCV 수집
- `fetch_market_data()`: 1H+4H 데이터 수집 + 지표 계산 원스탑

### data/database.py
- SQLite `data.db` (4개 테이블)
- trades: 거래 이력 (OPEN/CLOSED)
- balance_snapshots: 매 시간 잔고
- daily_performance: 일별 성과
- bot_state: 봇 상태 (재시작 복구)

### main.py
- 매 1H봉 마감(정시 +10초)에 매매 사이클 실행
- 포지션 보유 시 시그널/RSI 청산 체크 (SL/TP는 서버사이드)
- 포지션 없으면 진입 신호 + 리스크 검증 + 주문
- graceful shutdown (Ctrl+C)
- 로깅: `logs/bot.log` (5MB 로테이션, 5개 백업)

## 실행 방법

```bash
# 1. .env 파일 생성 (테스트넷 API 키 입력)
cp .env.example .env
# BYBIT_API_KEY, BYBIT_API_SECRET 입력
# TESTNET=true (테스트넷)

# 2. 봇 실행
uv run python main.py

# 3. 종료
Ctrl+C (graceful shutdown)
```

## 검증 결과
- 모든 모듈 임포트 성공
- DB 초기화/CRUD 테스트 통과
- main.py 구문 검증 통과
- 실제 테스트넷 연결은 API 키 설정 후 진행 필요

## 다음 단계 (Phase 3)

- `notify/telegram.py` - 텔레그램 알림 (진입/청산/일일 리포트)
- `dashboard/app.py` - Streamlit 대시보드
