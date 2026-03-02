"""P2 experiment/diagnostics runner.

Outputs:
- logs/codex_p2_experiment.json
- logs/codex_p2_diagnostics.json
"""

from __future__ import annotations

import argparse
import json
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

from backtest.engine import BacktestEngine, BacktestResult
from backtest.report import calc_metrics
from config import settings


BASE_OVERRIDES = {
    "EMA_FAST": 9,
    "EMA_SLOW": 21,
    "VOLUME_SMA_PERIOD": 20,
    "VOLUME_RATIO_MIN": 1.05,
    "REGIME_ATR_SMA_PERIOD": 20,
    "REGIME_ATR_EXPAND_MIN": 1.05,
    "CHOP_LOCK_ENABLED": False,
    "CHOP_SCORE_PENALTY": 0,
    "CHOP_SIGNAL_SCORE_LONG_MIN": 0,
    "CHOP_SIGNAL_SCORE_SHORT_MIN": 0,
    "CONFIRM_MODE": "OFF",
    "CONFIRM_BARS": 0,
    "CONFIRM_BARS_TREND": 0,
    "CONFIRM_BARS_CHOP": 1,
}

SCENARIO_OVERRIDES = {
    "baseline": {},
    "confirm_legacy_1": {"CONFIRM_MODE": "LEGACY", "CONFIRM_BARS": 1},
    "confirm_chop_only": {
        "CONFIRM_MODE": "CHOP_ONLY",
        "CONFIRM_BARS_TREND": 0,
        "CONFIRM_BARS_CHOP": 1,
    },
    "confirm_atr_expand_only": {
        "CONFIRM_MODE": "ATR_EXPAND_ONLY",
        "CONFIRM_BARS_TREND": 1,
        "CONFIRM_BARS_CHOP": 0,
    },
    "chop_penalty_1": {"CHOP_SCORE_PENALTY": 1},
    "chop_lock_on": {"CHOP_LOCK_ENABLED": True},
    "ema_10_23": {"EMA_FAST": 10, "EMA_SLOW": 23},
    "ema_8_23": {"EMA_FAST": 8, "EMA_SLOW": 23},
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", default="30,90,180", help="Comma-separated days list")
    parser.add_argument(
        "--out-experiment",
        default="logs/codex_p2_experiment.json",
        help="Experiment JSON output path",
    )
    parser.add_argument(
        "--out-diagnostics",
        default="logs/codex_p2_diagnostics.json",
        help="Diagnostics JSON output path",
    )
    return parser.parse_args()


@contextmanager
def temporary_settings(overrides: dict):
    backup = {}
    for key, value in overrides.items():
        backup[key] = getattr(settings, key)
        setattr(settings, key, value)
    try:
        yield
    finally:
        for key, value in backup.items():
            setattr(settings, key, value)


def metric_payload(result: BacktestResult) -> dict:
    m = calc_metrics(result)
    return {
        "return_pct": m.total_return_pct,
        "trades": m.total_trades,
        "win_rate": round(m.win_rate * 100, 2),
        "pf": m.profit_factor,
        "mdd_pct": m.max_drawdown_pct,
        "sharpe": m.sharpe_ratio,
        "confirm_events": m.confirm_events,
        "avg_confirm_delay_bars": m.avg_confirm_delay_bars,
        "avg_confirm_slippage_atr": m.avg_confirm_slippage_atr,
        "requested_days": result.requested_days,
        "effective_bars": result.effective_bars,
        "source_1h_bars": result.source_1h_bars,
        "source_4h_bars": result.source_4h_bars,
        "data_start": result.data_start,
        "data_end": result.data_end,
    }


def run_case(days: int, overrides: dict, df_1h: pd.DataFrame, df_4h: pd.DataFrame) -> BacktestResult:
    all_overrides = dict(BASE_OVERRIDES)
    all_overrides.update(overrides)

    with temporary_settings(all_overrides):
        engine = BacktestEngine(days=days)

        def fetch_cached(timeframe: str, since_ms: int) -> pd.DataFrame:
            _ = since_ms
            if timeframe == "1h":
                return df_1h.copy()
            if timeframe == "4h":
                return df_4h.copy()
            raise ValueError(timeframe)

        engine.fetch_ohlcv = fetch_cached  # type: ignore[method-assign]
        return engine.run()


def exit_reason_stats(result: BacktestResult) -> dict:
    rows = []
    for trade in result.trades:
        rows.append({"exit_reason": trade.exit_reason or "UNKNOWN", "pnl": float(trade.pnl)})
    if not rows:
        return {"rows": [], "worst_reason": None}

    df = pd.DataFrame(rows)
    grouped = df.groupby("exit_reason")
    stats = []
    for reason, grp in grouped:
        pnls = grp["pnl"].tolist()
        wins = len([p for p in pnls if p > 0])
        losses = [p for p in pnls if p <= 0]
        gross_profit = sum(p for p in pnls if p > 0)
        gross_loss = abs(sum(losses))
        pf = (gross_profit / gross_loss) if gross_loss > 0 else float("inf")
        stats.append(
            {
                "exit_reason": str(reason),
                "count": int(len(pnls)),
                "total_pnl": round(float(sum(pnls)), 4),
                "avg_pnl": round(float(sum(pnls) / len(pnls)), 4),
                "win_rate": round(float((wins / len(pnls)) * 100), 2),
                "pf": round(float(pf), 4) if pf != float("inf") else "inf",
            }
        )

    stats.sort(key=lambda x: x["total_pnl"])
    worst = stats[0] if stats else None
    return {"rows": stats, "worst_reason": worst}


def session_hour_stats(result: BacktestResult, min_trades: int = 3) -> dict:
    rows = []
    for trade in result.trades:
        ts = pd.to_datetime(trade.timestamp, utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        rows.append({"hour": int(ts.hour), "pnl": float(trade.pnl)})

    if not rows:
        return {"min_trades": min_trades, "rows": [], "bad_hours": []}

    df = pd.DataFrame(rows)
    stats = []
    for hour, grp in df.groupby("hour"):
        pnls = grp["pnl"].tolist()
        wins = len([p for p in pnls if p > 0])
        losses = [p for p in pnls if p <= 0]
        gross_profit = sum(p for p in pnls if p > 0)
        gross_loss = abs(sum(losses))
        pf = (gross_profit / gross_loss) if gross_loss > 0 else float("inf")
        stats.append(
            {
                "hour": int(hour),
                "count": int(len(pnls)),
                "total_pnl": round(float(sum(pnls)), 4),
                "win_rate": round(float((wins / len(pnls)) * 100), 2),
                "pf": round(float(pf), 4) if pf != float("inf") else "inf",
            }
        )

    stats.sort(key=lambda x: x["hour"])
    bad_hours = [
        s for s in stats if s["count"] >= min_trades and s["total_pnl"] < 0 and s["pf"] != "inf" and float(s["pf"]) < 1.0
    ]
    return {"min_trades": min_trades, "rows": stats, "bad_hours": bad_hours}


def ema_recommendation(result_by_day: dict) -> dict:
    recommendation = {}
    for day_key, scenario_map in result_by_day.items():
        candidates = {
            "ema_9_21": scenario_map.get("baseline"),
            "ema_10_23": scenario_map.get("ema_10_23"),
            "ema_8_23": scenario_map.get("ema_8_23"),
        }
        scored = []
        for name, metrics in candidates.items():
            if metrics is None:
                continue
            scored.append((name, metrics["return_pct"], metrics["pf"], metrics["trades"]))
        scored.sort(key=lambda x: (x[1], x[2], x[3]), reverse=True)
        best = scored[0][0] if scored else "ema_9_21"
        recommendation[day_key] = {
            "candidates": {k: v for k, v in candidates.items() if v is not None},
            "best": best,
        }
    return recommendation


def main():
    args = parse_args()
    days = [int(x.strip()) for x in args.days.split(",") if x.strip()]
    max_days = max(days)

    now = datetime.now(timezone.utc)
    since_ms = int((now - timedelta(days=max_days + 60)).timestamp() * 1000)

    # Fetch once, reuse for all scenarios.
    fetch_engine = BacktestEngine(days=max_days)
    df_1h = fetch_engine.fetch_ohlcv("1h", since_ms)
    df_4h = fetch_engine.fetch_ohlcv("4h", since_ms)

    dataset_info = {
        "generated_at_utc": now.isoformat(),
        "candles_1h": int(len(df_1h)),
        "candles_4h": int(len(df_4h)),
        "start_1h": str(df_1h.iloc[0]["timestamp"]) if not df_1h.empty else "",
        "end_1h": str(df_1h.iloc[-1]["timestamp"]) if not df_1h.empty else "",
        "start_4h": str(df_4h.iloc[0]["timestamp"]) if not df_4h.empty else "",
        "end_4h": str(df_4h.iloc[-1]["timestamp"]) if not df_4h.empty else "",
    }

    experiment_results: dict[str, dict] = {}
    baseline_results: dict[str, BacktestResult] = {}
    for day in days:
        day_key = str(day)
        experiment_results[day_key] = {}
        for scenario, overrides in SCENARIO_OVERRIDES.items():
            result = run_case(day, overrides, df_1h, df_4h)
            experiment_results[day_key][scenario] = metric_payload(result)
            if scenario == "baseline":
                baseline_results[day_key] = result

    # Diagnostics from baseline only (W1 gate).
    session_analysis = {}
    exit_analysis = {}
    session_filter_candidate_hours = {}
    exit_focus_reason = {}
    for day_key, result in baseline_results.items():
        session_stats = session_hour_stats(result)
        exit_stats = exit_reason_stats(result)
        session_analysis[day_key] = session_stats
        exit_analysis[day_key] = exit_stats
        session_filter_candidate_hours[day_key] = [x["hour"] for x in session_stats["bad_hours"]]
        exit_focus_reason[day_key] = exit_stats["worst_reason"]

    ema_sweep = ema_recommendation(experiment_results)

    experiment_payload = {
        "generated_at_utc": now.isoformat(),
        "days": days,
        "dataset_info": dataset_info,
        "scenario_names": list(SCENARIO_OVERRIDES.keys()),
        "results": experiment_results,
    }
    diagnostics_payload = {
        "generated_at_utc": now.isoformat(),
        "session_analysis": session_analysis,
        "exit_analysis": exit_analysis,
        "ema_sweep": ema_sweep,
        "gates": {
            "session_filter_candidate_hours": session_filter_candidate_hours,
            "exit_focus_reason": exit_focus_reason,
        },
    }

    out_experiment = Path(args.out_experiment)
    out_diagnostics = Path(args.out_diagnostics)
    out_experiment.parent.mkdir(parents=True, exist_ok=True)
    out_diagnostics.parent.mkdir(parents=True, exist_ok=True)
    out_experiment.write_text(json.dumps(experiment_payload, ensure_ascii=False, indent=2), encoding="utf-8")
    out_diagnostics.write_text(json.dumps(diagnostics_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[OK] experiment -> {out_experiment}")
    print(f"[OK] diagnostics -> {out_diagnostics}")


if __name__ == "__main__":
    main()
