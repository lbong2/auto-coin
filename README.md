# 📈 ETH 자동매매 봇

[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![Bybit](https://img.shields.io/badge/Exchange-Bybit-orange.svg)](https://www.bybit.com/)

Bybit ETHUSDT 무기한 선물 자동매매 봇입니다.

EMA + RSI + ATR + ADX 기반 **6점 스코어링 시스템**으로 추세를 판별하고, **4중 리스크 관리** 체계와 **서버/봇 이중 보호** 구조로 안전하게 1시간봉 단위 매매를 수행합니다.

---

## ✨ 주요 기능

| 기능 | 설명 |
|------|------|
| **6점 스코어 진입** | EMA 정렬·기울기·이격률 + RSI + ADX + 거래량 6개 조건을 점수화, 4점 이상 시 진입 |
| **5단계 청산** | SL → TP → 소프트스탑 → EMA 역교차 → RSI 극단 순서로 청산 판단 |
| **4중 리스크 관리** | 1회 2% → 일일 6% → 3연패 중단 → MDD 20% 정지 |
| **SL/TP 이중 보호** | Bybit 서버 SL/TP + 봇 자체 소프트스탑/시그널 청산 |
| **SL/TP Fail-safe** | SL/TP 설정 실패 시 2회 재시도 → 최종 실패 시 시장가 강제 청산 |
| **백테스트** | Bybit 실제 데이터로 전략 성과 검증 (Plotly 차트 HTML 리포트) |
| **텔레그램 알림** | 진입/청산/일일 리포트/에러/시작/종료 실시간 알림 |
| **웹 대시보드** | Streamlit 기반 잔고·거래내역·일별성과·포지션 실시간 모니터링 |
| **Paper 트레이딩** | API 키 없이 실시간 시세 기반 가상 매매 시뮬레이션 |
| **자동 재시작** | `run_bot.sh`로 비정상 종료 시 자동 재시작, 5분 내 3회 크래시 시 자동 중단 |
| **재시작 복구** | DB↔거래소 상태 교차검증으로 봇 재시작 시 포지션 자동 복구 |

---

## 📋 요구사항

- **Python** 3.11 이상
- **[uv](https://docs.astral.sh/uv/)** (패키지 관리자)
- **Bybit 계정** (테스트넷 또는 메인넷)

---

## 🚀 빠른 시작

### 1. 설치

```bash
git clone https://github.com/lbong2/auto-coin.git
cd auto-coin
uv sync
```

### 2. 환경변수 설정

프로젝트 루트에 `.env` 파일을 생성합니다. (`.env.example` 참고)

```env
# Bybit API (테스트넷: https://testnet.bybit.com 에서 발급)
TESTNET=true
BYBIT_API_KEY=your_api_key
BYBIT_API_SECRET=your_api_secret

# 텔레그램 알림 (선택)
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id

# 실행 모드 (선택)
DRY_RUN=false
PAPER_TRADING=false
PAPER_INITIAL_BALANCE=100
```

#### 환경변수 상세

| 변수 | 기본값 | 설명 |
|------|--------|------|
| `TESTNET` | `true` | `true`: 테스트넷, `false`: 메인넷(실거래) |
| `BYBIT_API_KEY` | - | Bybit API Key |
| `BYBIT_API_SECRET` | - | Bybit API Secret |
| `TELEGRAM_BOT_TOKEN` | - | 텔레그램 봇 토큰 (미설정 시 알림 비활성) |
| `TELEGRAM_CHAT_ID` | - | 텔레그램 채팅 ID |
| `DRY_RUN` | `false` | `true`: 신호만 확인, 주문 미실행 |
| `PAPER_TRADING` | `false` | `true`: API 키 없이 가상 잔고로 시뮬레이션 |
| `PAPER_INITIAL_BALANCE` | `100` | Paper 모드 초기 잔고 (USDT) |

### 3. 봇 실행

```bash
# 기본 실행 (테스트넷)
uv run python main.py

# 자동 재시작 포함 실행 (운영 환경 권장)
./run_bot.sh
```

봇은 **매시 정각 + 10초 (UTC)**에 자동으로 매매 사이클을 실행합니다.

`Ctrl+C`로 안전하게 종료됩니다 (Graceful Shutdown).

---

## 🎮 실행 모드

프로젝트는 4가지 모드를 지원합니다. **반드시 테스트넷 → Paper → 메인넷 순서로 단계 검증 후 운영하세요.**

| 모드 | 용도 | API 키 | 실제 주문 | 리스크 체크 | 설정 방법 |
|------|------|--------|-----------|------------|-----------|
| **테스트넷** | 실거래 전 검증 | 테스트넷 키 필요 | O (테스트넷) | O | `TESTNET=true` |
| **메인넷** | 실거래 | 메인넷 키 필요 | O (실제 자금) | O | `TESTNET=false` |
| **DRY_RUN** | 신호만 확인 | 필요 | X | O | `DRY_RUN=true` |
| **Paper** | 가상 매매 시뮬레이션 | 불필요 | X (인메모리) | O | `PAPER_TRADING=true` |

### 모드별 실행 예시

```bash
# 테스트넷 실매매
TESTNET=true uv run python main.py

# 메인넷 실매매 (주의!)
TESTNET=false uv run python main.py

# DRY_RUN: 주문 없이 신호만 로그 확인
DRY_RUN=true uv run python main.py

# Paper 트레이딩: API 키 없이 가상 매매
PAPER_TRADING=true uv run python main.py

# Paper 트레이딩: 초기 잔고 $500으로 시작
PAPER_TRADING=true PAPER_INITIAL_BALANCE=500 uv run python main.py
```

---

## 📊 백테스트

실제 Bybit 과거 데이터로 전략 성과를 사전 검증합니다.

```bash
# 기본 180일 백테스트
uv run python run_backtest.py

# 기간 지정 (예: 90일)
uv run python run_backtest.py 90
```

실행 결과:
- **콘솔**: 수익률, 거래 수, 승률, 수익 팩터, MDD, 샤프 비율 등 19개 성과 지표 출력
- **HTML 리포트**: `backtest_result.html` 파일 생성 → 브라우저에서 에퀴티 커브 + 거래별 PnL 차트 확인

### 백테스트 성과 참고 (90일, 기본 설정)

| 지표 | 값 |
|------|-----|
| 수익률 | +6.75% |
| 거래 수 | 12 |
| 승률 | 50% |
| 수익 팩터 | 1.97 |
| MDD | 6.17% |
| 샤프 비율 | 2.24 |

> ⚠️ 과거 성과가 미래 수익을 보장하지 않습니다. 반드시 테스트넷에서 충분한 검증 후 실거래에 사용하세요.

---

## 🖥️ 대시보드

Streamlit 기반 웹 대시보드로 봇 상태를 실시간 모니터링합니다.

```bash
uv run streamlit run dashboard/app.py
```

브라우저에서 `http://localhost:8501` 접속 (30초마다 자동 새로고침)

### 대시보드 화면 구성

| 섹션 | 내용 |
|------|------|
| **상단 지표** | 현재 잔고, 총 수익률, 봇 상태 |
| **현재 포지션** | 방향, 진입가, 수량, SL/TP 가격 |
| **잔고 추이** | 시간별 잔고 변화 Plotly 라인 차트 |
| **거래 내역** | 최근 20건 거래 상세 (진입가, 청산가, PnL, 수수료, 청산 사유) |
| **일별 성과** | 날짜별 PnL 바 차트 + 상세 테이블 |
| **전략 설정** | 현재 적용 중인 지표 파라미터 및 리스크 관리 설정 |

---

## 📱 텔레그램 알림 설정

1. [@BotFather](https://t.me/BotFather)에서 봇 생성 후 **토큰** 발급
2. 봇에게 아무 메시지 전송 후 `https://api.telegram.org/bot<TOKEN>/getUpdates` 에서 **chat_id** 확인
3. `.env`에 `TELEGRAM_BOT_TOKEN`과 `TELEGRAM_CHAT_ID` 설정

### 알림 종류

| 알림 | 내용 |
|------|------|
| 🟢🔴 **진입** | 방향, 진입가, 수량, 레버리지, SL/TP 가격·비율, 잔고 |
| ✅❌ **청산** | 진입가→청산가, PnL, 수수료, 청산 사유, 잔고 |
| 📊 **일일 리포트** | 거래 수, 승패, 승률, 일일 PnL, 수수료, 잔고, 총 수익률 |
| ⚠️ **에러** | 에러 상세 메시지 |
| 🚀 **봇 시작** | 환경, 심볼, 레버리지, 잔고 |
| 🛑 **봇 종료** | 종료 알림 |

---

## 🧠 전략 상세

### 진입 조건 (6점 스코어링)

1시간봉 기준으로 6개 조건을 평가하여 **4점 이상 + ADX 잠금 통과 + 4H 추세 필터** 충족 시 진입합니다.

| # | 조건 | LONG | SHORT |
|---|------|------|-------|
| 1 | EMA 정렬 | EMA9 > EMA21 | EMA9 < EMA21 |
| 2 | EMA 기울기 | fast ≥ 0.008%, slow ≥ 0.005% | fast ≤ -0.008%, slow ≤ -0.005% |
| 3 | EMA 이격률 | 0.02% ≤ gap ≤ 1.5% | 동일 |
| 4 | RSI 필터 | 50 ≤ RSI < 70 | 30 < RSI ≤ 50 |
| 5 | ADX 잠금 | ADX ≥ 27.5 (미달 시 진입 차단) | 동일 |
| 6 | 거래량 | volume_ratio ≥ 1.05 (20기간 SMA 대비) | 동일 |

**추가 필터**: 4H 봉에서 가격이 EMA50 위(LONG) 또는 아래(SHORT)인지 추세 방향 확인

### 청산 조건 (5단계 우선순위)

| 우선순위 | 조건 | 처리 |
|----------|------|------|
| 1 | **SL 도달** | Bybit 서버 SL 자동 청산 |
| 2 | **TP 도달** | Bybit 서버 TP 자동 청산 |
| 3 | **소프트스탑** | N봉 연속 SL 돌파 시 봇이 close 가격으로 청산 |
| 4 | **EMA 역교차** | EMA9/21 데드크로스(LONG) 또는 골든크로스(SHORT) |
| 5 | **RSI 극단** | RSI > 80 (LONG) 또는 RSI < 20 (SHORT) |

### 리스크 관리

| 단계 | 기준 | 동작 |
|------|------|------|
| 1회 리스크 | 잔고의 **2%** | 포지션 크기 = (잔고 × 2%) ÷ (ATR × 1.5) |
| 일일 손실 | 잔고의 **6%** | 한도 도달 시 당일 진입 차단 |
| 연속 손실 | **3연패** | 3연속 손실 시 진입 차단 |
| 최대 DD | **20%** | 최고 잔고 대비 20% 하락 시 진입 정지 |

### SL/TP 계산

```
LONG 진입:
  진입가 = 현재가 × (1 - 0.05%)    ← Limit 주문 오프셋
  손절가 = 진입가 - ATR × 1.5
  익절가 = 진입가 + ATR × 3.0      ← 손익비 1:2

SHORT 진입:
  진입가 = 현재가 × (1 + 0.05%)
  손절가 = 진입가 + ATR × 1.5
  익절가 = 진입가 - ATR × 3.0
```

---

## 🔧 전략 파라미터 커스터마이징

모든 전략 파라미터는 `config/settings.py`에서 수정할 수 있습니다. 봇 재시작 시 적용됩니다.

<details>
<summary>주요 파라미터 목록 (클릭하여 펼치기)</summary>

| 카테고리 | 파라미터 | 기본값 | 설명 |
|----------|----------|--------|------|
| **지표** | `EMA_FAST` / `EMA_SLOW` / `EMA_TREND` | 9 / 21 / 50 | EMA 기간 |
| | `RSI_PERIOD` | 14 | RSI 기간 |
| | `ATR_PERIOD` | 14 | ATR 기간 |
| | `ADX_PERIOD` | 14 | ADX 기간 |
| **진입** | `SIGNAL_SCORE_LONG_MIN` / `SHORT_MIN` | 4 / 4 | 최소 진입 점수 |
| | `ADX_MIN` | 27.5 | ADX 잠금 임계값 |
| | `VOLUME_RATIO_MIN` | 1.05 | 거래량 비율 최소값 |
| **청산** | `ATR_SL_MULTIPLIER` | 1.5 | SL = ATR × 이 값 |
| | `ATR_TP_MULTIPLIER` | 3.0 | TP = ATR × 이 값 |
| | `RSI_EXIT_LONG` / `SHORT` | 80 / 20 | RSI 극단 청산 기준 |
| **리스크** | `RISK_PER_TRADE` | 0.02 (2%) | 1회 최대 손실 비율 |
| | `MAX_DAILY_LOSS` | 0.06 (6%) | 일일 최대 손실 |
| | `MAX_CONSECUTIVE_LOSSES` | 3 | 연패 허용 횟수 |
| | `MAX_DRAWDOWN` | 0.20 (20%) | 최대 드로다운 |
| **주문** | `LIMIT_OFFSET_PCT` | 0.0005 (0.05%) | Limit 주문 오프셋 |
| | `UNFILLED_CANCEL_BARS` | 3 | 미체결 시 취소 봉 수 |
| **수수료** | `FEE_MAKER` / `FEE_TAKER` | 0.02% / 0.055% | Maker/Taker 수수료 |
| **거래** | `LEVERAGE` | 3 | 레버리지 배율 |
| | `SYMBOL` | ETHUSDT | 거래 심볼 |
| | `INITIAL_BALANCE` | 100.0 | 초기 시드 (USDT) |

</details>

---

## 📁 프로젝트 구조

```
auto_coin/
├── main.py                    # 봇 메인 루프 (매시 정각+10초 실행)
├── run_bot.sh                 # 자동 재시작 래퍼 스크립트
├── run_backtest.py            # 백테스트 CLI 실행 스크립트
├── config/
│   └── settings.py            # 전략 파라미터 + API/환경변수 설정 (38개)
├── core/
│   ├── strategy.py            # 매매 신호 생성 (6점 스코어링 + 5단계 청산)
│   ├── risk_manager.py        # ATR 포지션 사이징 + 4중 리스크 게이트
│   ├── exchange.py            # Bybit API 래퍼 + Paper 모드 (ccxt)
│   └── order_manager.py       # 주문 라이프사이클 (진입→체결→SL/TP→청산)
├── data/
│   ├── indicators.py          # 기술적 지표 7종 (EMA, RSI, ATR, ADX, Volume 등)
│   ├── fetcher.py             # 실시간 OHLCV 수집 (1H/4H)
│   └── database.py            # SQLite DB (trades, 잔고, 일별성과, 봇상태)
├── backtest/
│   ├── engine.py              # 백테스팅 엔진 (수수료·리밋오더 시뮬 포함)
│   └── report.py              # 성과 리포트 19개 지표 + Plotly HTML 차트
├── notify/
│   └── telegram.py            # 텔레그램 알림 (7종 메시지)
├── dashboard/
│   └── app.py                 # Streamlit 웹 대시보드
├── tests/                     # 유닛 테스트 (6개 모듈)
├── docs/                      # 개발 문서 및 분석 보고서
├── logs/                      # 실행 로그 (5MB 로테이션, 최대 5개)
├── data.db                    # SQLite 거래 데이터베이스
├── pyproject.toml             # 프로젝트 메타데이터 + 의존성
└── .env                       # 환경변수 (API 키 등)
```

---

## 🧪 테스트

```bash
# 전체 테스트 실행
uv run python -m pytest tests/ -v

# 커버리지 포함
uv run python -m pytest tests/ -v --cov
```

### 테스트 대상 모듈

| 테스트 파일 | 대상 |
|-------------|------|
| `test_strategy.py` | 매매 신호 생성 |
| `test_risk_manager.py` | 리스크 관리 |
| `test_order_manager.py` | 주문 라이프사이클 |
| `test_indicators.py` | 기술적 지표 |
| `test_database.py` | DB CRUD |
| `test_backtest_engine.py` | 백테스트 엔진 |

---

## 🔄 봇 동작 흐름

```
시작 → Preflight Check (API/잔고/텔레그램)
    → 상태 복구 (DB↔거래소 동기화)
    → 즉시 첫 사이클 실행
    → 매시 정각+10초 반복 루프:
        ├── 1. 시장 데이터 수집 (1H/4H OHLCV + 지표)
        ├── 2. 잔고 확인
        ├── 3. 미체결 주문 체크 (3봉 경과 시 자동 취소)
        ├── 4. 포지션 존재 시:
        │   └── 청산 조건 체크 (소프트스탑/시그널/RSI)
        ├── 5. 포지션 없을 시:
        │   ├── 거래소 측 청산 감지 → 정산 (SL/TP)
        │   ├── 진입 신호 분석 (6점 스코어링)
        │   ├── 리스크 게이트 검증
        │   └── Limit 주문 진입
        ├── 6. 잔고 스냅샷 저장
        └── 7. 일자 변경 시 일일 리포트 전송
    → Ctrl+C → Graceful Shutdown
```

---

## ⚙️ 의존성

| 패키지 | 버전 | 용도 |
|--------|------|------|
| `ccxt` | ≥4.0.0 | Bybit API 연동 |
| `pandas` | ≥2.0.0 | 데이터 처리 |
| `ta` | ≥0.11.0 | 기술적 지표 계산 |
| `python-dotenv` | ≥1.0.0 | 환경변수 로드 |
| `plotly` | ≥5.18.0 | 차트 시각화 |
| `requests` | ≥2.31.0 | 텔레그램 API |
| `streamlit` | ≥1.30.0 | 웹 대시보드 |
| `pytest` | ≥8.0.0 | 테스트 (dev) |
| `pytest-cov` | ≥5.0.0 | 커버리지 (dev) |

---

## ⚠️ 주의사항

- **메인넷 전환 전** 반드시 테스트넷에서 충분히 검증하세요
- 기본 시드 **$100 USDT**, 레버리지 **3x** 기준으로 설계되었습니다
- 봇 실행 중 `config/settings.py` 수정 시 **재시작이 필요**합니다
- 로그는 `logs/bot.log`에 저장됩니다 (5MB 로테이션, 최대 5개)
- **암호화폐 자동매매는 원금 손실 위험이 있습니다.** 감당 가능한 금액만 투자하세요.
- 과거 백테스트 성과가 미래 수익을 보장하지 않습니다

---

## 📄 라이선스

Private Project
