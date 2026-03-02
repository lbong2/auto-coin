# ETH 자동매매 봇

현재 개발 진행중인 프로젝트. Bybit ETHUSDT 선물 자동매매 봇.

## 개발 현황

| Phase | 내용 | 상태 |
|-------|------|------|
| Phase 1 | 백테스팅 시스템 | 완료 |
| Phase 2 | 실매매 봇 | 완료 |
| Phase 3 | 알림 & 대시보드 | 완료 |
| Phase 4 | 실전 투입 | 완료 |

## 문서 규칙

- 각 Phase 시작 시 `docs/phaseXX_plan.md` 작성
- 각 Phase 완료 시 `docs/phaseXX_complete.md` 작성
- PRD 원본: `docs/eth-trade-bot-prd.md` (변경하지 말 것)

## 환경

- OS: Windows 11 + WSL Ubuntu 20.04
- 패키지 관리: uv
- Python: 3.14 (.venv)
- 프로젝트 경로: `/home/longbee/auto_coin`

## WSL 명령 실행 주의사항

uv, python 등 사용자 설치 도구는 `~/.local/bin`에 있어 기본 셸에서 PATH가 안 잡힘.
반드시 **로그인 셸**로 실행할 것:

```bash
# 올바른 방법
wsl -d Ubuntu-20.04 -- bash -lc "cd /home/longbee/auto_coin && uv run python ..."

# 잘못된 방법 (PATH 누락으로 command not found 발생)
wsl -d Ubuntu-20.04 -- bash -c "uv run ..."
```

## 프로젝트 구조

```
auto_coin/
├── config/
│   └── settings.py          # 전략 파라미터, API 설정 (.env 로드)
├── core/
│   ├── strategy.py          # 매매 신호 생성 (EMA+RSI+ATR)
│   ├── risk_manager.py      # 포지션 사이징, 손실한도 체크
│   ├── exchange.py          # Bybit API 래퍼 (ccxt)
│   └── order_manager.py     # 주문 라이프사이클 관리
├── data/
│   ├── indicators.py        # 기술적 지표 계산 (ta 라이브러리)
│   ├── fetcher.py           # 실시간 OHLCV 수집
│   └── database.py          # SQLite 거래이력, 잔고, 봇상태
├── backtest/
│   ├── engine.py            # 백테스팅 엔진 (ccxt 데이터 fetch)
│   └── report.py            # 성과 리포트 + Plotly 차트
├── notify/
│   └── telegram.py          # 텔레그램 알림 (진입/청산/리포트)
├── dashboard/
│   └── app.py               # Streamlit 대시보드
├── docs/                    # PRD, Phase별 계획/완료 문서
├── main.py                  # 실매매 봇 메인 루프
├── run_backtest.py          # 백테스트 CLI
├── run_bot.sh               # 자동재시작 래퍼 스크립트
└── pyproject.toml           # uv 프로젝트 설정
```

## 핵심 명령어

```bash
# 의존성 설치
uv sync

# 백테스트 실행 (기본 180일)
uv run python run_backtest.py

# 백테스트 기간 지정
uv run python run_backtest.py 90

# 실매매 봇 실행 (테스트넷)
uv run python main.py

# 자동재시작 포함 실행
./run_bot.sh

# 드라이런 모드 (주문 없이 신호만 확인)
DRY_RUN=true uv run python main.py

# 대시보드 실행
uv run streamlit run dashboard/app.py
```

## 전략 요약

- ETHUSDT Perpetual, 레버리지 3x
- 진입: EMA 9/21 크로스(1H) + EMA 50 추세필터(4H) + RSI 필터
- 손절: ATR × 1.5 / 익절: ATR × 3.0 (손익비 1:2)
- 리스크: 1회 2%, 일일 6%, 3연패 중단, MDD 20% 정지
