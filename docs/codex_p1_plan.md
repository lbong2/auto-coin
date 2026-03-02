# codex_p1_plan - MVP01 이후 P1 고도화 계획

작성일: 2026-03-02 (KST)  
전제: `MVP01` 적용 완료, `DRY_RUN 3시간` 관측 진행 중

## 1) 목적
- 현재 점수형 전략(MVP01)의 안정성을 유지하면서, 신호 품질을 추가 개선한다.
- 과도한 복잡도 없이 즉시 효과를 기대할 수 있는 P1 항목만 우선 적용한다.
- 라이브 적용 전, 백테스트/DRY_RUN 기준으로 정량 검증한다.

## 2) DRY_RUN 3시간 종료 후 의사결정 게이트

### Gate A: 시스템 안정성
- 에러/예외 0건
- 비정상 종료 0건
- 루프/스케줄링 정상(정시 사이클 실행)

### Gate B: 신호 진단 로그 품질
- `signal`, `long_score`, `short_score`, `adx`, `blockers` 로그 누락 없음
- blocker 분포가 한쪽으로 과도하게 쏠리지 않는지 확인

### Gate C: 운영 적합성
- HOLD 편중이 과도한지 확인
  - 참고 기준: HOLD 비율 85% 초과 시 필터 과잉 가능성 점검
- 의미 있는 LONG/SHORT 신호가 최소 1회 이상 발생했는지 확인

## 3) P1 범위 (이번 단계)

1. 거래량 필터 추가
- 목적: 볼륨 없는 신호(허수성 돌파/크로스) 차단
- 방식:
  - `volume_sma`(기본 20) 계산
  - `volume_ratio = volume / volume_sma`
  - `volume_ratio`가 임계값 미만이면 진입 점수 차감 또는 차단

2. 레짐(국면) 필터 추가
- 목적: 추세장/횡보장 구분 강화
- 방식:
  - ADX + ATR 확장률(예: `atr / atr_sma`) 조합
  - `TREND`, `CHOP` 라벨링
  - `CHOP` 국면에서는 진입 임계치 상향 또는 진입 잠금

3. 확인봉(Confirmation Bar) 옵션 추가
- 목적: 휩쏘(신호 직후 반전) 완화
- 방식:
  - 점수 충족 직후 즉시 진입하지 않고 1봉 확인 후 유지 시 진입
  - 옵션화(`CONFIRM_BARS`)로 On/Off 가능하게 구현

## 4) 파일별 변경 계획

1. `config/settings.py`
- 신규 파라미터:
  - `VOLUME_SMA_PERIOD`
  - `VOLUME_RATIO_MIN`
  - `REGIME_ATR_SMA_PERIOD`
  - `REGIME_ATR_EXPAND_MIN`
  - `CONFIRM_BARS`
  - 필요 시 `CHOP_SCORE_PENALTY`

2. `data/indicators.py`
- 신규 컬럼:
  - `volume_sma`
  - `volume_ratio`
  - `atr_sma`
  - `atr_expand_ratio`

3. `core/strategy.py`
- `analyze_signal()`에:
  - 거래량 점수/차단
  - 레짐 라벨(`TREND/CHOP`)
  - 확인봉 조건(진입 gating)
- blocker 코드 확장:
  - `LOW_VOLUME`
  - `CHOP_LOCK`
  - `CONFIRM_PENDING`

4. `main.py`
- 로그 확장:
  - `volume_ratio`, `regime`, `confirm_state`
- 기존 포맷 유지하며 핵심 진단값 추가

5. `backtest/engine.py`
- 동일 로직 반영
- 비교 지표 출력 유지(수익률/거래수/PF/MDD/Sharpe)

## 5) 파라미터 초기안

```python
# Volume filter
VOLUME_SMA_PERIOD = 20
VOLUME_RATIO_MIN = 1.05

# Regime filter
REGIME_ATR_SMA_PERIOD = 20
REGIME_ATR_EXPAND_MIN = 1.10
CHOP_SCORE_PENALTY = 1

# Confirmation bar
CONFIRM_BARS = 1
```

## 6) 검증 계획

### 6.1 백테스트 비교
- 기간: 30일, 90일, 180일
- 비교군:
  - Baseline: MVP01(현재)
  - Candidate: P1 적용
- 핵심 지표:
  - 총 수익률
  - 거래 수
  - 승률
  - Profit Factor
  - Max Drawdown
  - Sharpe Ratio

### 6.2 DRY_RUN 비교
- 각각 최소 2~3시간 관측
- 비교 항목:
  - 에러/예외 수
  - 신호 분포(LONG/SHORT/HOLD)
  - blocker 분포
  - 진입 시그널 품질(진입 후 즉시 반전 빈도)

## 7) 수용 기준 (초안)
- 시스템 안정성: 에러/예외 0건
- PF: MVP01 대비 하락 금지(최소 동등)
- MDD: MVP01 대비 +2%p 이상 악화 금지
- 거래 수: 과도 축소 금지(기준 대비 -40% 이내)
- 신호 진단 가능성: blocker/점수 로그로 원인 추적 가능

## 8) 리스크 및 대응

1. 필터 과잉으로 기회 상실
- 대응: `VOLUME_RATIO_MIN`, `CONFIRM_BARS`를 단계적으로 조정

2. 파라미터 과최적화
- 대응: 30/90/180일 동시 검증, 단일 구간 최적값 배제

3. 복잡도 증가로 디버깅 난이도 상승
- 대응: blocker 코드 체계화, 로그 필드 표준화

## 9) 실행 순서

1. DRY_RUN 3시간 결과 요약 문서화
2. P1 코드 구현(설정 -> 지표 -> 전략 -> 메인 -> 백테스트)
3. 백테스트 3구간 비교
4. DRY_RUN 2~3시간 재검증
5. 운영 반영 여부 결정

## 10) 산출물
- `docs/codex_p1_plan.md` (본 문서)
- `docs/codex_p1_result.md` (구현/검증 결과)
- 필요 시 `backtest_result.html` 갱신본
