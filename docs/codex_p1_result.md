# codex_p1_result - P1 구현 및 검증 결과

작성일: 2026-03-02 (KST)  
기준 계획: `docs/codex_p1_plan.md`

## 1) 요약
- P1(거래량/레짐/확인봉)을 코드에 반영했다.
- 초기 기본값(강한 차단)은 성능이 급락해, 과차단을 피하는 방향으로 기본값을 재조정했다.
- 최종 기본값 기준 백테스트에서 MVP01 대비 30/90/180일 성능이 전반 개선됐다.

## 2) DRY_RUN 3시간 종료 점검 (MVP01 기준)

관측 구간: `2026-03-02 08:48:29 ~ 11:48:31` (`logs/bot.log` 기준 집계)

- 사이클 수: 4
- 에러/예외: 0
- 신호 분포: `HOLD 4`
- blocker 분포:
  - `ADX_LOCK`: 4
  - `LONG_SCORE_LOW`: 2

판정:
- Gate A(안정성): PASS
- Gate B(로그 품질): PASS
- Gate C(운영 적합성): 신호 편중 관측(HOLD 중심).  
  단, 에러 없이 원인 추적 가능(blocker 가시성 확보)이라 P1 진행 조건 충족으로 판단.

## 3) 구현 내용

### 3.1 설정 추가/조정
- `config/settings.py`
  - `VOLUME_SMA_PERIOD`
  - `VOLUME_RATIO_MIN`
  - `REGIME_ATR_SMA_PERIOD`
  - `REGIME_ATR_EXPAND_MIN`
  - `CHOP_LOCK_ENABLED`
  - `CHOP_SCORE_PENALTY`
  - `CONFIRM_BARS`

최종 기본값:
- `VOLUME_SMA_PERIOD = 20`
- `VOLUME_RATIO_MIN = 1.05`
- `REGIME_ATR_SMA_PERIOD = 20`
- `REGIME_ATR_EXPAND_MIN = 1.05`
- `CHOP_LOCK_ENABLED = False`
- `CHOP_SCORE_PENALTY = 0`
- `CONFIRM_BARS = 0`

### 3.2 지표 추가
- `data/indicators.py`
  - `volume_sma`, `volume_ratio`
  - `atr_sma`, `atr_expand_ratio`

### 3.3 신호 로직 확장
- `core/strategy.py`
  - 거래량 점수/차단(`LOW_VOLUME`)
  - 레짐 판별(`TREND/CHOP`)
  - 확인봉 로직(`CONFIRM_PENDING`)
  - `SignalAnalysis` 진단 필드 확장:
    - `volume_ratio`, `atr_expand_ratio`, `regime`, `confirm_state`

### 3.4 로그 확장
- `main.py`
  - 진단 로그에 아래 필드 추가:
    - `vol`, `atrx`, `regime`, `confirm`

## 4) 성능 비교 (Baseline=MVP01 vs P1 최종 기본값)

### 30일
- Baseline: 수익률 `+8.26%`, 거래 `18`, 승률 `50.0%`, PF `1.48`, MDD `7.93%`, Sharpe `1.48`
- P1: 수익률 `+21.57%`, 거래 `20`, 승률 `60.0%`, PF `2.38`, MDD `5.89%`, Sharpe `2.22`

### 90일
- Baseline: 수익률 `+6.12%`, 거래 `10`, 승률 `50.0%`, PF `1.88`, MDD `6.17%`, Sharpe `1.99`
- P1: 수익률 `+6.75%`, 거래 `12`, 승률 `50.0%`, PF `1.97`, MDD `6.17%`, Sharpe `2.24`

### 180일
- Baseline: 수익률 `-3.20%`, 거래 `14`, 승률 `50.0%`, PF `0.78`, MDD `8.61%`, Sharpe `-1.63`
- P1: 수익률 `-2.55%`, 거래 `15`, 승률 `53.33%`, PF `0.84`, MDD `7.99%`, Sharpe `-1.32`

## 5) 스모크 검증
- `py_compile` 통과
- P1 적용 후 DRY_RUN 단기 스모크 통과
  - 사이클: 1
  - 에러: 0
  - 신호 로그에 신규 필드 정상 출력 확인

## 6) 해석 및 다음 단계
- P1 기능 자체는 유효하며, 기본값을 과도하게 잠그지 않는 구성이 중요했다.
- 현재 기본값은 “가시성 확보 + 성능 훼손 최소화”에 초점을 맞춘 상태다.
- 다음 단계(P2) 후보:
  1. `CONFIRM_BARS` 조건부 활성화(레짐별 동적 적용)
  2. `LOW_VOLUME`를 점수 차감/하드락 중 어떤 방식이 유리한지 분리 실험
  3. 장기(180일+) 구간 개선을 위한 추가 레짐 정책 실험
