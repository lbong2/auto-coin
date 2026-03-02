# codex_p1_5_result - P1.5 코드 반영 및 검증 결과

작성일: 2026-03-02 (KST)  
기준 계획: `docs/codex_p1_5_plan.md`  
원본 결과: `logs/codex_p1_5_experiment_v2.json`

## 1) 코드 반영 내용

### 1.1 CHOP 전용 점수 게이트 추가
- `config/settings.py`
  - `CHOP_SIGNAL_SCORE_LONG_MIN`
  - `CHOP_SIGNAL_SCORE_SHORT_MIN`
- `core/strategy.py`
  - CHOP 구간일 때 전용 최소 점수 적용
  - 진단 정보 확장:
    - `trigger_signal`
    - `long_score_min`, `short_score_min`
  - CHOP 점수 최소 상향 시 blocker `CHOP_SCORE_MIN_UP` 추가

### 1.2 Confirm 지연 비용 추적 추가
- `backtest/engine.py`
  - Confirm 대기 시작 시 anchor 기록(트리거 시점의 이론 진입가/ATR/인덱스)
  - Confirm된 실제 진입 시 지연 비용 계산:
    - `confirm_delay_bars`
    - `confirm_slippage_atr`
  - `Trade`, `BacktestResult`에 추적 필드 추가
- `backtest/report.py`
  - Metrics 확장:
    - `confirm_events`
    - `avg_confirm_delay_bars`, `median_confirm_delay_bars`
    - `avg_confirm_slippage_atr`, `median_confirm_slippage_atr`
- `main.py`
  - 신호 로그에 `trigger`, `long/short 점수/최소점수` 출력 확장

## 2) 검증 환경
- 실행일: 2026-03-02
- 백테스트 인자: 90일
- 실제 확보 데이터(거래소 fetch 제한):
  - 1H: 1999봉
  - 4H: 900봉
  - 실구간: `2025-10-03 04:00:00+00:00` ~ `2025-12-25 10:00:00+00:00`
- 비교 기본값:
  - `EMA 9/21`, `VOLUME_RATIO_MIN=1.05`, `REGIME_ATR_EXPAND_MIN=1.05`

## 3) 실험 결과 (코드 반영 후 재측정)

| 케이스 | 수익률 | 거래수 | 승률 | PF | MDD | Sharpe | Confirm 이벤트 | 평균 지연(봉) | 평균 슬리피지(ATR) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | +6.75% | 12 | 50.00% | 1.97 | 6.17% | 2.24 | 0 | 0.00 | 0.0000 |
| confirm_1 | +1.68% | 9 | 33.33% | 1.29 | 6.03% | 1.43 | 5 | 1.00 | +0.2388 |
| chop_penalty_1 | +1.63% | 11 | 45.45% | 1.23 | 6.71% | 0.99 | 0 | 0.00 | 0.0000 |
| chop_lock_on | +4.34% | 10 | 50.00% | 1.82 | 5.68% | 1.55 | 0 | 0.00 | 0.0000 |
| chop_min5 | +1.63% | 11 | 45.45% | 1.23 | 6.71% | 0.99 | 0 | 0.00 | 0.0000 |
| chop_min5_confirm1 | +2.74% | 8 | 37.50% | 1.52 | 5.21% | 1.43 | 6 | 1.00 | -0.0040 |

## 4) 해석
1. Confirm 비용은 실제로 존재
- `CONFIRM_BARS=1`에서 평균 지연 1봉, 평균 슬리피지 +0.2388 ATR.
- 성능(수익률/PF/Sharpe)도 base 대비 악화.

2. CHOP 점수 페널티(1점)와 CHOP min 5는 동일하게 성능 저하
- 이번 구간에서는 둘 다 base 대비 열세.
- lock은 드로다운을 줄이지만 수익률/PF는 base보다 낮음.

3. 현재 데이터 기준 최적은 여전히 base
- 즉, P1.5 기능은 "도구로 추가"하고 기본값은 보수적으로 유지하는 게 타당.

## 5) 최종 설정 권고
- 유지:
  - `CONFIRM_BARS = 0`
  - `CHOP_LOCK_ENABLED = False`
  - `CHOP_SCORE_PENALTY = 0`
  - `CHOP_SIGNAL_SCORE_LONG_MIN = 0`
  - `CHOP_SIGNAL_SCORE_SHORT_MIN = 0`
- 운영 중 필요 시 실험용으로만 케이스별 활성화.
