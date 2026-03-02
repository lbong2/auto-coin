# codex_p1_5_plan - P1 보강 튜닝 계획

작성일: 2026-03-02 (KST)
기준 문서: `docs/codex_p1_plan.md`, `docs/codex_p1_result.md`

## 1) 목적
- P1 적용 후 나온 피드백(확인봉 비용, CHOP 처리 방식, 비표준 EMA)을 P2 이전에 경량 단계로 검증한다.
- 코드 대공사 없이 `settings.py` + 전략 점수 로직 중심으로 개선 가능한 항목만 다룬다.
- 결과는 정량 백테스트 기반으로 의사결정한다.

## 2) P1.5 범위
1. 확인봉 비용 측정
- 이슈: `CONFIRM_BARS=1`은 페이크 신호 감소 대신 진입 지연 비용이 생길 수 있음.
- 작업:
  - 확인봉 on/off 성능 비교 자동화
  - 평균 진입 지연 비용(ATR 대비) 추적 지표 설계
    - 예: `entry_delay_bars`, `entry_slippage_atr`

2. CHOP 구간 처리 방식 정리
- 이슈: `CHOP_SCORE_PENALTY=1`은 체감 필터 강도가 약하거나 성능이 악화될 수 있음.
- 작업:
  - 현재 3가지 모드 비교:
    - 무처리
    - 점수 페널티
    - 하드 락
  - 추가 후보(코드 반영 예정):
    - CHOP 구간에서만 최소 점수 상향 (예: `SIGNAL_SCORE_MIN=5`)

3. 비표준 EMA 프리셋 검증
- 이슈: 9/21이 군집화된 스탑 구간에 노출될 수 있다는 가설.
- 작업:
  - 코드 변경 없이 파라미터 조합 비교
  - 후보: `8/23`, `9/21`, `10/26`
  - 결과가 유의미하면 프리셋 옵션화 검토

## 3) 구현 예정(코드)
1. `core/strategy.py`
- CHOP 전용 최소 점수 옵션(신규) 추가 검토:
  - `CHOP_SIGNAL_SCORE_LONG_MIN`
  - `CHOP_SIGNAL_SCORE_SHORT_MIN`

2. `config/settings.py`
- P1.5 파라미터 추가 검토:
  - `CHOP_SIGNAL_SCORE_LONG_MIN`
  - `CHOP_SIGNAL_SCORE_SHORT_MIN`
  - (선택) `CONFIRM_SLIPPAGE_TRACK_ENABLED`

3. `backtest/report.py` 또는 별도 리포트 스크립트
- 확인봉 지연 비용 지표 출력 확장:
  - 평균/중앙값 `entry_slippage_atr`

## 4) 검증 계획
1. 공통 조건
- 기간: 현재 fetch 가능 범위 내 90일 시뮬레이션
- 비교 지표:
  - 수익률, 거래수, PF, MDD, Sharpe
  - 확인봉 비용 지표(`entry_slippage_atr`)는 추가 구현 후 측정

2. 실험 매트릭스
- Confirm: `CONFIRM_BARS=0 vs 1`
- CHOP: `no_lock_no_penalty vs penalty_1 vs lock_on`
- EMA: `9/21 vs 8/23 vs 10/26`

## 5) 의사결정 기준
- 기본값 유지/변경 기준:
  - PF 하락 없이(또는 개선) MDD가 유지 또는 개선될 것
  - 거래 수 급감(기준 대비 -30% 초과) 시 기본값 채택 보류
  - 확인봉은 수익률/PF 개선 + 지연비용 허용 범위일 때만 활성화

## 6) 산출물
- `docs/codex_p1_5_plan.md` (본 문서)
- `docs/codex_p1_5_result.md` (실험 결과 및 결론)
- `logs/codex_p1_5_experiment.json` (원본 수치)

