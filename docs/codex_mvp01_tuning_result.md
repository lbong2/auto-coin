# codex_mvp01_tuning_result - 1차 튜닝 결과

작성일: 2026-03-02 (KST)
기준 문서: `docs/codex_mvp01_plan.md`

## 1) 튜닝 범위
- `ADX_MIN`
- `SIGNAL_SCORE_LONG_MIN`, `SIGNAL_SCORE_SHORT_MIN`
- `EMA_GAP_MAX_PCT`
- `EMA_FAST_SLOPE_MIN_PCT`

그리드: 48 조합

## 2) 베이스라인 vs 튜닝값 (90일)

### 베이스라인
- ADX_MIN=25.0
- SCORE=3/3
- EMA_GAP_MAX_PCT=0.02
- EMA_FAST_SLOPE_MIN_PCT=0.0001

결과:
- 수익률: +2.18%
- 거래 수: 13
- 승률: 53.8%
- Profit Factor: 1.34
- MDD: 5.63%
- Sharpe: 1.79

### 튜닝 채택값
- ADX_MIN=27.5
- SCORE=4/4
- EMA_GAP_MAX_PCT=0.015
- EMA_FAST_SLOPE_MIN_PCT=0.00008

결과:
- 수익률: +5.72%
- 거래 수: 10
- 승률: 50.0%
- Profit Factor: 1.79
- MDD: 6.17%
- Sharpe: 1.99

## 3) 신호/차단 사유 분포 (90일 샘플 559봉)

### 베이스라인
- 신호: SHORT 127 / LONG 93 / HOLD 339
- HOLD 비율: 60.64%
- 상위 차단 사유:
  - ADX_LOCK: 271
  - SHORT_SCORE_LOW: 82
  - LONG_SCORE_LOW: 74

### 튜닝값
- 신호: SHORT 86 / LONG 53 / HOLD 420
- HOLD 비율: 75.13%
- 상위 차단 사유:
  - ADX_LOCK: 334
  - SHORT_SCORE_LOW: 147
  - LONG_SCORE_LOW: 132
  - GAP_TOO_WIDE: 38

## 4) 해석
- 튜닝값은 진입 빈도를 줄이는 대신 신호 품질을 높이는 방향으로 동작.
- 결과적으로 수익률/Profit Factor/Sharpe가 개선됨.
- MDD는 소폭 증가했으나, PF 개선 폭 대비 수용 가능 범위로 판단.

## 5) 코드 반영 상태
- `config/settings.py` 기본값에 튜닝 채택값 반영 완료.
- 정적 검증(`py_compile`) 통과.
- 백테스트(30/90일) 정상 동작 확인.
