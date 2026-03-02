# codex_p2_plan - P2 고도화 계획 (Revised)

작성일: 2026-03-02 (KST)  
기준 문서:
- `docs/codex_p1_result.md`
- `docs/codex_p1_5_result.md`
- `docs/opus_analysis_report_v2.md`

## 1) 변경 배경
- P1.5 결과 기준으로 `CONFIRM_BARS=1`, `CHOP penalty/min score`는 기본값 채택 근거가 부족했다.
- 따라서 P2는 "기능 추가"보다 "진단 -> 근거 확보 -> 조건부 적용" 순서로 진행한다.
- 특히 실험 자동화를 마지막이 아닌 선행 단계로 이동한다.

## 2) 피드백 반영 요약
1. Session 필터
- 즉시 구현하지 않는다.
- 먼저 시간대별 승률/PF/표본 수 분석 후, 유의미한 열세 시간대가 있을 때만 적용한다.

2. Exit 튜닝
- 조합 전체 탐색을 먼저 하지 않는다.
- 청산 사유별 기여도 분석으로 최악 1개 경로를 우선 개선한다.

3. 비표준 EMA
- 기본값은 `EMA 9/21` 유지.
- 다만 0-코스트 스윕(예: `10/23`, `8/23`)을 자동화에 포함해 정기적으로 검증한다.

4. 실험 자동화 순서
- W5 -> W0로 당겨 선행 구축한다.
- 이후 W1~W4는 모두 자동화 파이프라인 위에서 실행한다.

## 3) P2 목표
1. 30/90/180일 성능 안정성 개선 (특히 180일 손실 축소)
2. Confirm 지연 비용 통제 (`confirm_slippage_atr`)
3. CHOP 구간 과매매 억제
4. 재현 가능한 실험/의사결정 체계 확립

## 4) 작업 범위

### In Scope
1. W0: 실험 자동화 프레임워크 구축 (선행)
2. W1: 진단 리포트 (시간대/청산사유/EMA 스윕)
3. W2: 동적 Confirm 정책
4. W3: CHOP 정책 분리
5. W4: Session 필터 조건부 적용
6. W5: Exit 집중 튜닝 (최악 청산 경로 1개)

### Out of Scope (P3 이후)
- 다이버전스/오더북/마이크로스트럭처 신호
- 멀티코인 동시 스캔 아키텍처 전환

## 5) 상세 작업

### W0. 실험 자동화 프레임워크
- 파일:
  - `scripts/codex_p2_runner.py` (신규)
  - `scripts/codex_p2_report.py` (신규)
- 출력:
  - `logs/codex_p2_experiment.json`
  - `logs/codex_p2_diagnostics.json`
- 공통 메트릭:
  - Return, Trades, PF, MDD, Sharpe
  - `confirm_events`, `avg_confirm_slippage_atr`
  - `exit_reason` 분포 및 손익 기여도
  - 시간대(UTC hour)별 승률/PF/거래수

### W1. 진단 우선 단계
1. Session 사전 진단
- 시간대별 거래수/승률/PF를 산출하고 하위 시간대 식별
- Gate:
  - 시간대 블록 후보에서 표본 수가 충분하고,
  - PF/수익률이 전체 평균 대비 유의미하게 낮을 때만 W4 진행

2. Exit 사전 진단
- `exit_reason`별 `count / total_pnl / avg_pnl` 산출
- Gate:
  - 총손실 기여도가 가장 큰 1개 청산 경로를 W5 대상으로 지정

3. EMA 저비용 스윕
- 후보: `9/21`, `10/23`, `8/23`
- 원칙:
  - 기본값 변경은 30/90/180 일관 개선 시에만 허용
  - 그 외에는 기본 `9/21` 유지

### W2. 동적 Confirm
- 파일: `config/settings.py`, `core/strategy.py`, `backtest/engine.py`
- 파라미터(안):
  - `CONFIRM_MODE` (`OFF`, `CHOP_ONLY`, `ATR_EXPAND_ONLY`)
  - `CONFIRM_BARS_TREND`
  - `CONFIRM_BARS_CHOP`
- 기준:
  - `avg_confirm_slippage_atr` 증가 대비 PF/Sharpe 개선이 없으면 채택 금지

### W3. CHOP 정책 분리
- 파일: `config/settings.py`, `core/strategy.py`
- 파라미터(안):
  - `CHOP_POLICY` (`NONE`, `LOCK`, `MIN_SCORE`, `COOLDOWN`)
  - `CHOP_COOLDOWN_BARS`
  - `CHOP_SIGNAL_SCORE_LONG_MIN`
  - `CHOP_SIGNAL_SCORE_SHORT_MIN`
- 기준:
  - 거래수 급감(-30% 초과) + PF 미개선이면 폐기

### W4. Session 필터 (조건부)
- 전제: W1 Session Gate 통과 시에만 구현
- 파일: `config/settings.py`, `core/strategy.py`
- 파라미터(안):
  - `SESSION_FILTER_ENABLED`
  - `SESSION_BLOCK_UTC` (예: `"00-03,21-22"`)

### W5. Exit 집중 튜닝
- 전제: W1 Exit Gate에서 지정된 최악 1개 경로만 대상
- 파일: `config/settings.py`, `core/strategy.py`, `backtest/*`
- 예시:
  - 대상이 `SOFT_STOP`이면 `SOFT_STOP_CONFIRM_BARS`만 먼저 조정
  - 대상이 `RSI_EXTREME`면 임계값/활성 조건만 조정
- 원칙:
  - 동시에 다수 축 튜닝 금지 (조합 폭발 방지)

## 6) 검증 계획

### 6.1 백테스트
- 구간: 30/90/180일
- 비교:
  - Baseline: P1.5 기본값
  - Candidate: P2 실험군
- 우선순위:
  - 단일 최고 수익률보다 PF/MDD/구간 일관성

### 6.2 DRY_RUN
- 최소 3시간 x 2회
  - A: Baseline
  - B: P2 candidate
- 관측:
  - 에러/예외
  - LONG/SHORT/HOLD 분포
  - blocker 분포
  - 진입 후 초기 반전 빈도

## 7) 수용 기준
- PF: Baseline 대비 하락 금지
- MDD: Baseline 대비 +1.5%p 이내
- 180일 성능: 손실 축소 또는 수익 개선
- Confirm 비용: `avg_confirm_slippage_atr` 증가만 있고 성능 개선 없으면 채택 금지
- Session 필터: W1 Gate 미통과 시 미적용

## 8) 실행 순서
1. W0 자동화 프레임워크 구축
2. W1 진단(시간대/청산사유/EMA 스윕)
3. W2 동적 Confirm
4. W3 CHOP 정책
5. W4 Session 필터 (Gate 통과 시만)
6. W5 Exit 집중 튜닝
7. 통합 비교 및 운영값 확정

## 9) 산출물
- `docs/codex_p2_plan.md` (본 문서)
- `docs/codex_p2_result.md` (결과 보고)
- `logs/codex_p2_experiment.json` (실험 원본)
- `logs/codex_p2_diagnostics.json` (진단 원본)
