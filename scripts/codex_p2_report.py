"""Render P2 markdown result from experiment/diagnostics JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiment", default="logs/codex_p2_experiment.json")
    parser.add_argument("--diagnostics", default="logs/codex_p2_diagnostics.json")
    parser.add_argument("--output", default="docs/codex_p2_result.md")
    return parser.parse_args()


def fmt(value, digits: int = 2) -> str:
    if isinstance(value, (int, float)):
        return f"{value:.{digits}f}"
    return str(value)


def table_for_day(results: dict) -> str:
    order = [
        "baseline",
        "confirm_legacy_1",
        "confirm_chop_only",
        "confirm_atr_expand_only",
        "chop_penalty_1",
        "chop_lock_on",
        "ema_10_23",
        "ema_8_23",
    ]
    lines = [
        "| Scenario | Return | Trades | WinRate | PF | MDD | Sharpe | ConfirmSlip(ATR) | DataWindow |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for name in order:
        if name not in results:
            continue
        row = results[name]
        window = f"{row.get('data_start', '')} ~ {row.get('data_end', '')}"
        lines.append(
            f"| {name} | {fmt(row.get('return_pct', 0))}% | {row.get('trades', 0)} | "
            f"{fmt(row.get('win_rate', 0))}% | {fmt(row.get('pf', 0))} | "
            f"{fmt(row.get('mdd_pct', 0))}% | {fmt(row.get('sharpe', 0))} | "
            f"{fmt(row.get('avg_confirm_slippage_atr', 0), 4)} | {window} |"
        )
    return "\n".join(lines)


def main():
    args = parse_args()
    exp = json.loads(Path(args.experiment).read_text(encoding="utf-8"))
    diag = json.loads(Path(args.diagnostics).read_text(encoding="utf-8"))

    dataset = exp.get("dataset_info", {})
    results = exp.get("results", {})
    session_analysis = diag.get("session_analysis", {})
    exit_analysis = diag.get("exit_analysis", {})
    ema_sweep = diag.get("ema_sweep", {})
    gates = diag.get("gates", {})

    lines: list[str] = []
    lines.append("# codex_p2_result - P2 W0/W1/W2 실행 결과")
    lines.append("")
    lines.append(f"- Generated (UTC): `{exp.get('generated_at_utc', '')}`")
    lines.append(
        f"- Data 1H: `{dataset.get('candles_1h', 0)}` candles, "
        f"`{dataset.get('start_1h', '')}` ~ `{dataset.get('end_1h', '')}`"
    )
    lines.append(
        f"- Data 4H: `{dataset.get('candles_4h', 0)}` candles, "
        f"`{dataset.get('start_4h', '')}` ~ `{dataset.get('end_4h', '')}`"
    )
    lines.append(
        "- Note: 일부 구간(30d/90d)은 요청 기간과 데이터 구간이 겹치지 않아 "
        "latest candles fallback 윈도우로 평가됨."
    )
    lines.append("")
    lines.append("## 1) 코드 반영")
    lines.append("- `scripts/codex_p2_runner.py` 추가: P2 실험/진단 자동 실행")
    lines.append("- `scripts/codex_p2_report.py` 추가: JSON -> `docs/codex_p2_result.md` 자동 생성")
    lines.append("- `backtest/engine.py` 보강: 데이터 부족 시 fallback + 실행 메타데이터 출력")
    lines.append("- `core/strategy.py` 보강: 동적 Confirm (`LEGACY/OFF/CHOP_ONLY/ATR_EXPAND_ONLY`)")
    lines.append("- `config/settings.py` 보강: `CONFIRM_MODE`, `CONFIRM_BARS_TREND`, `CONFIRM_BARS_CHOP`")
    lines.append("")
    lines.append("## 2) 시나리오 실험 결과")
    for day in exp.get("days", []):
        day_key = str(day)
        lines.append("")
        lines.append(f"### {day_key}d")
        lines.append(table_for_day(results.get(day_key, {})))

    lines.append("")
    lines.append("## 3) 진단 결과 (W1 Gate)")
    for day in exp.get("days", []):
        day_key = str(day)
        lines.append("")
        lines.append(f"### {day_key}d")
        bad_hours = gates.get("session_filter_candidate_hours", {}).get(day_key, [])
        worst_exit = gates.get("exit_focus_reason", {}).get(day_key)
        ema_best = ema_sweep.get(day_key, {}).get("best", "ema_9_21")
        lines.append(f"- Session 후보 시간대(UTC): `{bad_hours}`")
        lines.append(f"- Exit 집중 대상: `{worst_exit}`")
        lines.append(f"- EMA sweep best: `{ema_best}`")

        session_rows = session_analysis.get(day_key, {}).get("rows", [])
        if session_rows:
            top_bad = sorted(session_rows, key=lambda x: x["total_pnl"])[:3]
            lines.append("- Session 하위 3개(total_pnl 기준):")
            for row in top_bad:
                lines.append(
                    f"  - hour={row['hour']}, count={row['count']}, "
                    f"pnl={row['total_pnl']}, pf={row['pf']}, win_rate={row['win_rate']}%"
                )

        exit_rows = exit_analysis.get(day_key, {}).get("rows", [])
        if exit_rows:
            top_bad_exit = sorted(exit_rows, key=lambda x: x["total_pnl"])[:3]
            lines.append("- Exit 하위 3개(total_pnl 기준):")
            for row in top_bad_exit:
                lines.append(
                    f"  - reason={row['exit_reason']}, count={row['count']}, "
                    f"total_pnl={row['total_pnl']}, avg_pnl={row['avg_pnl']}, pf={row['pf']}"
                )

    lines.append("")
    lines.append("## 4) 결론")
    lines.append("- Session 필터는 즉시 적용 대상이 아니며 `bad_hours` 표본/일관성 확인 후 조건부 적용.")
    lines.append("- Exit 튜닝은 `worst_reason` 1개를 우선 개선.")
    lines.append("- EMA 기본값은 sweep 결과가 30/90/180 일관 개선일 때만 변경, 그 외 `9/21` 유지.")
    lines.append("- 동적 Confirm은 `confirm_legacy_1` 대비 `confirm_chop_only`/`confirm_atr_expand_only` 수치로 채택 여부 판단.")

    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    print(f"[OK] report -> {out}")


if __name__ == "__main__":
    main()

