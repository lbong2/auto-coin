# codex_mvp01_plan - 신호 다각화 1차 MVP 계획

작성일: 2026-03-02 (KST)
대상 프로젝트: `auto_coin`

## 1) 목표
- 기존 `EMA + RSI + ATR` 단일 축 진입 로직을 확장해, 횡보장 가짜 신호와 과열 구간 추격 진입을 줄인다.
- 현재 구조(`generate_signal()` 중심)를 유지하면서 라이브/백테스트 공통 적용이 가능하도록 만든다.
- 복잡한 신규 전략 추가보다, 필터링 품질 개선에 집중한 "작은 변경 + 빠른 검증"을 우선한다.

## 2) MVP 범위
이번 1차 MVP는 아래 4가지만 포함한다.

1. ADX 추세 강도 필터
- ADX가 임계값 미만이면 진입 신호를 잠금(`HOLD`) 처리
- 횡보 구간에서 EMA/RSI 신호 오탐 감소 목적

2. EMA slope/gap 필터
- `ema_fast`, `ema_slow`의 기울기(최근 변화량) 조건 추가
- `ema_fast`와 `ema_slow` 이격률이 과도하면 진입 차단

3. 점수형 진입 신호
- 기존 "모든 조건 AND" 방식 대신 `long_score`/`short_score` 합산 방식 도입
- 필수 조건(예: 4H 추세 방향) + 가중치 조건(ADX/EMA/RSI) 조합

4. Soft/Hard stop 이중화
- Hard stop: 기존 거래소 SL/TP 유지(안전장치)
- Soft stop: 1H 종가 기준 조건 충족 시 전략 청산(꼬리 노이즈 대응)

## 3) 비범위(이번 MVP에서 제외)
- RSI 다이버전스 자동 탐지
- OBV 기반 누적 수급 판단
- 초단위 체결 유지시간(예: 10초 유지) 로직
- 전략 체계 대규모 분리(Trend/Range 완전 분기 전략)

## 4) 변경 대상 파일

1. `data/indicators.py`
- `ADXIndicator` 계산 추가 (`adx` 컬럼)
- 필요 시 `+DI`, `-DI` 추가 가능하나 MVP에서는 `adx` 우선

2. `config/settings.py`
- MVP 관련 파라미터 추가 (기본값 포함)
- 기존 파라미터와 충돌 없게 이름 명확화

3. `core/strategy.py`
- `generate_signal()`을 점수형 로직으로 확장
- ADX 필터, EMA slope/gap 필터 반영
- Soft stop 판단용 보조 함수/청산 분기 추가

4. `main.py`
- 전략 로그에 신호 점수와 차단 사유 출력
- Soft stop 청산 분기 연동

5. `backtest/engine.py`
- 동일 로직으로 백테스트 반영
- 결과 비교를 위한 로그/지표 출력 보강(최소 수준)

## 5) 신규 설정값(안)

```python
# ADX
ADX_PERIOD = 14
ADX_MIN = 25.0

# EMA slope/gap
EMA_SLOPE_LOOKBACK = 1
EMA_FAST_SLOPE_MIN_PCT = 0.0001
EMA_SLOW_SLOPE_MIN_PCT = 0.00005
EMA_GAP_MIN_PCT = 0.0002
EMA_GAP_MAX_PCT = 0.02

# Signal score
SIGNAL_SCORE_LONG_MIN = 3
SIGNAL_SCORE_SHORT_MIN = 3

# Soft stop
SOFT_STOP_ENABLED = True
SOFT_STOP_CONFIRM_BARS = 1
```

## 6) 신호 산출 로직(초안)

1. 필수 방향 조건
- 롱: `price > ema_trend`
- 숏: `price < ema_trend`

2. 점수 항목 예시
- EMA 정렬(빠른선 vs 느린선): +1
- EMA slope 방향 일치: +1
- EMA gap 정상 범위: +1
- RSI 중립/추세 우호 범위: +1
- ADX 임계치 이상: +1

3. 최종 판정
- 롱 점수 >= `SIGNAL_SCORE_LONG_MIN`이면 `LONG`
- 숏 점수 >= `SIGNAL_SCORE_SHORT_MIN`이면 `SHORT`
- 아니면 `HOLD`

4. 동점/충돌 처리
- 롱/숏 동시에 임계 도달 시 `HOLD` 처리(보수적)

## 7) Soft/Hard stop 동작 기준

1. Hard stop (기존 유지)
- 거래소 SL/TP 주문으로 급변 시 계좌 보호

2. Soft stop (전략 청산)
- 롱: `close < sl_price`가 `SOFT_STOP_CONFIRM_BARS` 연속 확인 시 청산
- 숏: `close > sl_price`가 `SOFT_STOP_CONFIRM_BARS` 연속 확인 시 청산
- 청산 사유는 `SOFT_STOP`(신규)로 기록

## 8) 관측/로그 강화
- 사이클마다 아래 정보 기록:
  - `signal`, `long_score`, `short_score`
  - ADX 값
  - slope/gap 값
  - 진입 차단 사유(예: `ADX_LOCK`, `GAP_TOO_WIDE`, `SCORE_LOW`)

## 9) 검증 계획

1. 정적/기본 검증
- `py_compile` 통과
- DRY_RUN 2~3 사이클에서 예외 없이 동작

2. 백테스트 비교 (Baseline vs MVP)
- 기준 기간: 90일, 180일
- 비교 항목:
  - 총 거래 수
  - 승률
  - Profit Factor
  - 최대 드로다운
  - 총 수익률

3. 1차 수용 기준(안)
- 거래 수: 기존 대비 의미 있는 증가(최소 +20% 목표)
- 최대 드로다운: 기존 대비 악화 폭 과도하지 않을 것
- Profit Factor: 1.0 이상 유지

## 10) 리스크와 대응

1. 과최적화 리스크
- 대응: 파라미터를 최소화하고 90/180일 동시 검증

2. 신호 과다 리스크
- 대응: ADX 락 + 점수 임계치로 진입 빈도 상한 관리

3. 기존 동작 회귀 리스크
- 대응: 플래그 기반 단계적 적용, DRY_RUN 우선 검증

## 11) 작업 순서

1. `indicators.py` ADX 추가
2. `settings.py` 파라미터 추가
3. `strategy.py` 점수형 신호 + soft stop 구현
4. `main.py` 로깅/청산 연동
5. `backtest/engine.py` 반영 및 결과 비교

## 12) 완료 기준
- 코드 반영 완료
- DRY_RUN 정상 동작
- 백테스트 비교 결과 문서화
- 운영 전환 여부를 판단할 수 있는 지표 확보
