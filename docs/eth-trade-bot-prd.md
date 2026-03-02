# 🤖 ETH 자동매매 봇 설계서

## 프로젝트 개요

| 항목       | 내용                                       |
| ---------- | ------------------------------------------ |
| 거래소     | **Bybit** (USDT-M Perpetual Futures)       |
| 거래 대상  | **ETHUSDT** 단일                           |
| 전략       | **EMA + RSI + ATR 복합 추세추종**          |
| 타임프레임 | **1시간봉(진입)** + **4시간봉(추세 필터)** |
| 레버리지   | **3x** (초기) → 검증 후 5x 고려            |
| 시드머니   | **$100 USDT**                              |
| 실행 환경  | Windows 로컬 노트북 (24/7)                 |
| DB         | SQLite                                     |
| 알림       | Telegram Bot                               |
| 대시보드   | Streamlit 로컬 웹                          |

---

## 1. 매매 전략 상세

### 1.1 사용 지표

| 지표            | 파라미터       | 용도               |
| --------------- | -------------- | ------------------ |
| **EMA 9** (1H)  | 단기 이동평균  | 진입 신호 (빠른선) |
| **EMA 21** (1H) | 장기 이동평균  | 진입 신호 (느린선) |
| **EMA 50** (4H) | 상위 추세 필터 | 추세 방향 판단     |
| **RSI 14** (1H) | 과매수/과매도  | 진입 필터          |
| **ATR 14** (1H) | 변동성         | 동적 SL/TP 산출    |

### 1.2 진입 조건

#### 🟢 롱 진입 (Long Entry)

1. **4H 추세 필터**: 현재가 > EMA 50 (4H) → 상승 추세 확인
2. **1H EMA 크로스**: EMA 9 > EMA 21 (골든크로스 발생 또는 유지)
3. **1H RSI 필터**: 30 < RSI < 70 (과매수 구간 진입 방지)
4. 위 3가지 **모두 충족** 시 → 롱 포지션 진입

#### 🔴 숏 진입 (Short Entry)

1. **4H 추세 필터**: 현재가 < EMA 50 (4H) → 하락 추세 확인
2. **1H EMA 크로스**: EMA 9 < EMA 21 (데드크로스 발생 또는 유지)
3. **1H RSI 필터**: 30 < RSI < 70 (과매도 구간 진입 방지)
4. 위 3가지 **모두 충족** 시 → 숏 포지션 진입

### 1.3 청산 조건

#### 손절 (Stop Loss)

- **진입가 ± ATR(14) × 1.5**
- 롱: 진입가 - (ATR × 1.5)
- 숏: 진입가 + (ATR × 1.5)
- ATR 기반이므로 변동성에 따라 동적으로 조절됨

#### 익절 (Take Profit)

- **진입가 ± ATR(14) × 3.0** (손익비 1:2)
- 롱: 진입가 + (ATR × 3.0)
- 숏: 진입가 - (ATR × 3.0)

#### 추가 청산 조건

- **EMA 역크로스**: 보유 방향과 반대 크로스 발생 시 즉시 청산
- **RSI 극단**: 롱 보유 중 RSI > 80 → 청산 고려 / 숏 보유 중 RSI < 20 → 청산 고려

### 1.4 주문 방식

| 상황 | 주문 타입                   | 이유                      |
| ---- | --------------------------- | ------------------------- |
| 진입 | **Limit** (현재가 ± 0.05%)  | 수수료 절감 (Maker 0.02%) |
| 손절 | **Market** (거래소 SL 주문) | 확실한 청산 보장          |
| 익절 | **Limit** (거래소 TP 주문)  | 수수료 절감               |

- Limit 주문 미체결 시 **3봉(3시간) 경과 후 미체결이면 취소** 후 재평가

---

## 2. 리스크 관리

### 2.1 포지션 사이징

```
포지션 크기 = (계좌잔고 × 리스크비율) / (ATR × 1.5 × 레버리지)

예시:
- 잔고: $100
- 리스크비율: 2% (1회 최대 손실 = $2)
- ATR: $50 (ETH 1H 기준 예시)
- 레버리지: 3x
- 포지션 크기 = ($100 × 0.02) / ($50 × 1.5) = 0.000267 ETH
- 실제 포지션 가치 = 약 $0.8 (레버리지 적용 전)
```

> ⚠️ $100 시드에서는 포지션이 매우 작으므로, 바이비트 최소 주문 수량 확인 필요
> ETHUSDT Perp 최소 주문: 0.01 ETH (~$25 상당) → 3x 레버리지 시 필요 마진 ~$8.3

### 2.2 리스크 한도

| 항목             | 값             | 설명                               |
| ---------------- | -------------- | ---------------------------------- |
| 1회 최대 손실    | 잔고의 **2%**  | $100 기준 $2                       |
| 최대 동시 포지션 | **1개**        | 시드 규모상 필수                   |
| 일일 최대 손실   | 잔고의 **6%**  | 3연패 시 당일 매매 중단            |
| 연속 손실 차단   | **3연패**      | 당일 매매 중단, 다음 4H봉까지 대기 |
| 최대 드로다운    | 잔고의 **20%** | 봇 일시 정지 후 수동 검토          |

---

## 3. 시스템 아키텍처

### 3.1 프로젝트 구조

```
eth-trading-bot/
│
├── config/
│   ├── settings.py          # 전략 파라미터, API 설정
│   └── .env                 # API 키 (gitignore)
│
├── core/
│   ├── __init__.py
│   ├── exchange.py          # Bybit API 래퍼 (ccxt)
│   ├── strategy.py          # EMA+RSI+ATR 전략 엔진
│   ├── risk_manager.py      # 리스크 관리 (포지션 사이징, 한도 체크)
│   └── order_manager.py     # 주문 실행 & 관리
│
├── data/
│   ├── __init__.py
│   ├── fetcher.py           # OHLCV 데이터 수집
│   ├── indicators.py        # 기술적 지표 계산 (EMA, RSI, ATR)
│   └── database.py          # SQLite CRUD
│
├── notify/
│   ├── __init__.py
│   └── telegram.py          # 텔레그램 알림
│
├── dashboard/
│   └── app.py               # Streamlit 대시보드
│
├── backtest/
│   ├── __init__.py
│   ├── engine.py            # 백테스팅 엔진
│   └── report.py            # 백테스팅 결과 리포트
│
├── logs/                    # 로그 파일
├── data.db                  # SQLite DB 파일
├── main.py                  # 실매매 봇 메인 루프
├── run_backtest.py          # 백테스팅 실행
└── requirements.txt         # 의존성
```

### 3.2 핵심 모듈 역할

| 모듈               | 역할           | 주요 기능                                   |
| ------------------ | -------------- | ------------------------------------------- |
| `exchange.py`      | 거래소 통신    | ccxt로 Bybit API 연결, 잔고 조회, 주문      |
| `strategy.py`      | 매매 신호 생성 | 4H/1H 데이터 받아서 LONG/SHORT/HOLD 반환    |
| `risk_manager.py`  | 리스크 검증    | 포지션 크기 산출, 일일 한도 체크, 연패 체크 |
| `order_manager.py` | 주문 처리      | Limit 진입, SL/TP 설정, 미체결 관리         |
| `fetcher.py`       | 데이터 수집    | 1H/4H OHLCV 수집, 실시간 갱신               |
| `indicators.py`    | 지표 계산      | pandas/ta-lib으로 EMA, RSI, ATR 계산        |
| `database.py`      | DB 관리        | 거래 이력, 잔고 스냅샷, 일별 성과 저장      |
| `telegram.py`      | 알림           | 진입/청산/에러/일일 리포트 발송             |
| `app.py`           | 대시보드       | 수익률 차트, 포지션 현황, 거래 내역 표시    |

### 3.3 메인 루프 흐름

```
[매 1시간봉 마감 시]
  │
  ├─ 1. 4H/1H OHLCV 데이터 수집 (fetcher)
  ├─ 2. 지표 계산 (indicators)
  ├─ 3. 매매 신호 판단 (strategy) → LONG / SHORT / HOLD
  ├─ 4. 현재 포지션 확인 (exchange)
  │     ├─ 포지션 있음 → 청산 조건 체크
  │     └─ 포지션 없음 → 진입 조건 체크
  ├─ 5. 리스크 검증 (risk_manager)
  ├─ 6. 주문 실행 (order_manager)
  ├─ 7. DB 기록 (database)
  ├─ 8. 텔레그램 알림 (telegram)
  └─ 9. 대기 → 다음 봉 마감까지 sleep
```

### 3.4 DB 스키마 (SQLite)

```sql
-- 거래 이력
CREATE TABLE trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    side TEXT NOT NULL,              -- LONG / SHORT
    entry_price REAL NOT NULL,
    exit_price REAL,
    quantity REAL NOT NULL,
    leverage INTEGER NOT NULL,
    sl_price REAL,
    tp_price REAL,
    pnl REAL,                       -- 실현 손익
    fee REAL,                       -- 수수료
    exit_reason TEXT,               -- SL / TP / SIGNAL / MANUAL
    status TEXT DEFAULT 'OPEN'      -- OPEN / CLOSED
);

-- 잔고 스냅샷 (매 시간)
CREATE TABLE balance_snapshots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    balance REAL NOT NULL,
    unrealized_pnl REAL DEFAULT 0
);

-- 일별 성과
CREATE TABLE daily_performance (
    date TEXT PRIMARY KEY,
    starting_balance REAL,
    ending_balance REAL,
    total_trades INTEGER,
    winning_trades INTEGER,
    losing_trades INTEGER,
    total_pnl REAL,
    total_fees REAL,
    max_drawdown REAL
);

-- 봇 상태
CREATE TABLE bot_state (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TEXT
);
```

---

## 4. 텔레그램 알림 형식

### 진입 알림

```
🟢 LONG 진입 | ETHUSDT
━━━━━━━━━━━━━━━
진입가: $2,450.50
수량: 0.02 ETH
레버리지: 3x
SL: $2,412.30 (-1.56%)
TP: $2,526.90 (+3.12%)
━━━━━━━━━━━━━━━
잔고: $98.50
```

### 청산 알림

```
✅ LONG 청산 | ETHUSDT
━━━━━━━━━━━━━━━
진입가: $2,450.50 → 청산가: $2,526.90
PnL: +$1.53 (+1.53%)
수수료: $0.05
청산 사유: TP 도달
━━━━━━━━━━━━━━━
잔고: $100.03
```

### 일일 리포트 (매일 00:00 UTC)

```
📊 일일 리포트 | 2026-03-01
━━━━━━━━━━━━━━━
총 거래: 2회 (승 1 / 패 1)
승률: 50%
일일 PnL: +$0.85 (+0.85%)
수수료 합계: $0.12
━━━━━━━━━━━━━━━
현재 잔고: $100.85
총 수익률: +0.85%
```

---

## 5. Streamlit 대시보드 구성

| 섹션            | 표시 내용                                        |
| --------------- | ------------------------------------------------ |
| **헤더**        | 현재 잔고, 총 수익률, 봇 상태 (운영중/정지)      |
| **포지션 현황** | 현재 보유 포지션 정보 (방향, 진입가, 미실현 PnL) |
| **수익률 차트** | 잔고 변동 라인차트 (시간별)                      |
| **거래 내역**   | 최근 거래 테이블 (진입/청산가, PnL, 수수료)      |
| **지표 차트**   | ETH 캔들차트 + EMA + RSI + 진입/청산 마커        |
| **일별 성과**   | 일별 PnL 바차트, 승률, 최대 드로다운             |
| **설정**        | 현재 파라미터 표시 (읽기 전용)                   |

---

## 6. 개발 순서 (Phase별)

### Phase 1: 백테스팅 (1~2일)

1. `data/indicators.py` - 지표 계산 모듈
2. `core/strategy.py` - 매매 신호 로직
3. `backtest/engine.py` - 백테스팅 엔진 (수수료 반영)
4. `backtest/report.py` - 결과 리포트 (수익률, 승률, MDD 등)
5. `run_backtest.py` - 실행 스크립트
6. → **파라미터 튜닝 & 전략 검증**

### Phase 2: 실매매 봇 (2~3일)

1. `config/settings.py` - 설정 파일
2. `data/fetcher.py` - Bybit OHLCV 수집
3. `data/database.py` - SQLite 모듈
4. `core/exchange.py` - Bybit API 연결
5. `core/risk_manager.py` - 리스크 관리
6. `core/order_manager.py` - 주문 실행
7. `main.py` - 메인 루프

### Phase 3: 알림 & 대시보드 (1~2일)

1. `notify/telegram.py` - 텔레그램 봇 연동
2. `dashboard/app.py` - Streamlit 대시보드

### Phase 4: 실전 투입

1. Bybit 테스트넷으로 1~2일 모의 운영
2. 실계정 $100 투입
3. 1주일간 모니터링 후 파라미터 조정

---

## 7. 의존성 (requirements.txt)

```
ccxt>=4.0.0
pandas>=2.0.0
ta>=0.11.0          # 기술적 지표 (ta-lib 대체, 설치 쉬움)
python-dotenv>=1.0.0
python-telegram-bot>=20.0
streamlit>=1.30.0
plotly>=5.18.0      # 대시보드 차트
apscheduler>=3.10.0 # 스케줄링
requests>=2.31.0
```

---

## 8. 주의사항 & 팁

### 수수료 계산

- Bybit USDT Perp: Maker 0.02%, Taker 0.055%
- $100 시드 × 3x 레버리지 = $300 포지션
- 진입(Limit) + 청산(Limit) 수수료 = $300 × 0.02% × 2 = **$0.12/거래**
- 하루 2회 거래 가정 → 월 수수료 약 **$7.2** (시드의 7.2%)
- → **최소 월 8% 이상 수익이 나야 수수료를 커버**

### $100 시드 현실적 기대치

- 월 10~20% 수익이면 매우 좋은 성과
- 첫 달은 **본전~소폭 손실**이 현실적 (전략 튜닝 기간)
- 절대 "대박"을 기대하지 말 것 → 시스템 검증이 목표

### Bybit 테스트넷

- 실전 투입 전 반드시 테스트넷에서 검증
- URL: https://testnet.bybit.com
- 테스트넷 API 키 별도 발급 필요
