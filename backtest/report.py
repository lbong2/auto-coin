"""백테스팅 결과 리포트 - 성과 지표 및 차트"""

import math
from dataclasses import dataclass

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from backtest.engine import BacktestResult


@dataclass
class Metrics:
    total_trades: int
    winning_trades: int
    losing_trades: int
    win_rate: float
    total_pnl: float
    total_return_pct: float
    avg_win: float
    avg_loss: float
    profit_factor: float
    max_drawdown_pct: float
    sharpe_ratio: float
    total_fees: float
    avg_trade_pnl: float
    best_trade: float
    worst_trade: float
    confirm_events: int
    avg_confirm_delay_bars: float
    median_confirm_delay_bars: float
    avg_confirm_slippage_atr: float
    median_confirm_slippage_atr: float


def calc_metrics(result: BacktestResult) -> Metrics:
    """백테스트 결과에서 성과 지표 계산"""
    trades = result.trades
    if not trades:
        return Metrics(0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0)

    pnls = [t.pnl for t in trades]
    wins = [p for p in pnls if p > 0]
    losses = [p for p in pnls if p <= 0]

    total_pnl = sum(pnls)
    total_return = (result.final_balance - result.initial_balance) / result.initial_balance

    gross_profit = sum(wins) if wins else 0
    gross_loss = abs(sum(losses)) if losses else 0
    profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")

    # MDD 계산
    equity = [e["equity"] for e in result.equity_curve]
    max_dd = 0.0
    peak = equity[0] if equity else 0
    for e in equity:
        peak = max(peak, e)
        dd = (peak - e) / peak if peak > 0 else 0
        max_dd = max(max_dd, dd)

    # 일별 수익률로 Sharpe 계산
    eq_df = pd.DataFrame(result.equity_curve)
    eq_df["timestamp"] = pd.to_datetime(eq_df["timestamp"])
    daily = eq_df.set_index("timestamp")["equity"].resample("1D").last().dropna()
    daily_returns = daily.pct_change().dropna()

    if len(daily_returns) > 1 and daily_returns.std() > 0:
        sharpe = (daily_returns.mean() / daily_returns.std()) * math.sqrt(365)
    else:
        sharpe = 0.0

    confirm_delays = result.confirm_delay_bars
    confirm_slippage = result.confirm_slippage_atr
    if confirm_delays:
        delay_series = pd.Series(confirm_delays, dtype=float)
        avg_confirm_delay = float(delay_series.mean())
        median_confirm_delay = float(delay_series.median())
    else:
        avg_confirm_delay = 0.0
        median_confirm_delay = 0.0

    if confirm_slippage:
        slippage_series = pd.Series(confirm_slippage, dtype=float)
        avg_confirm_slippage = float(slippage_series.mean())
        median_confirm_slippage = float(slippage_series.median())
    else:
        avg_confirm_slippage = 0.0
        median_confirm_slippage = 0.0

    return Metrics(
        total_trades=len(trades),
        winning_trades=len(wins),
        losing_trades=len(losses),
        win_rate=len(wins) / len(trades) if trades else 0,
        total_pnl=round(total_pnl, 2),
        total_return_pct=round(total_return * 100, 2),
        avg_win=round(sum(wins) / len(wins), 2) if wins else 0,
        avg_loss=round(sum(losses) / len(losses), 2) if losses else 0,
        profit_factor=round(profit_factor, 2),
        max_drawdown_pct=round(max_dd * 100, 2),
        sharpe_ratio=round(sharpe, 2),
        total_fees=round(sum(t.fee for t in trades), 2),
        avg_trade_pnl=round(total_pnl / len(trades), 2),
        best_trade=round(max(pnls), 2),
        worst_trade=round(min(pnls), 2),
        confirm_events=len(confirm_delays),
        avg_confirm_delay_bars=round(avg_confirm_delay, 2),
        median_confirm_delay_bars=round(median_confirm_delay, 2),
        avg_confirm_slippage_atr=round(avg_confirm_slippage, 4),
        median_confirm_slippage_atr=round(median_confirm_slippage, 4),
    )


def print_report(result: BacktestResult, metrics: Metrics):
    """콘솔에 텍스트 리포트 출력"""
    print("=" * 50)
    print("  ETH 자동매매 봇 - 백테스트 리포트")
    print("=" * 50)
    print(f"  초기 잔고:      ${result.initial_balance:.2f}")
    print(f"  최종 잔고:      ${result.final_balance:.2f}")
    print(f"  총 수익률:      {metrics.total_return_pct:+.2f}%")
    print(f"  총 PnL:         ${metrics.total_pnl:+.2f}")
    print("-" * 50)
    print(f"  총 거래 수:     {metrics.total_trades}")
    print(f"  승리:           {metrics.winning_trades}")
    print(f"  패배:           {metrics.losing_trades}")
    print(f"  승률:           {metrics.win_rate:.1%}")
    print("-" * 50)
    print(f"  평균 이익:      ${metrics.avg_win:+.2f}")
    print(f"  평균 손실:      ${metrics.avg_loss:+.2f}")
    print(f"  평균 거래 PnL:  ${metrics.avg_trade_pnl:+.2f}")
    print(f"  Profit Factor:  {metrics.profit_factor}")
    print("-" * 50)
    print(f"  최대 드로다운:  {metrics.max_drawdown_pct:.2f}%")
    print(f"  Sharpe Ratio:   {metrics.sharpe_ratio}")
    print(f"  총 수수료:      ${metrics.total_fees:.2f}")
    print("-" * 50)
    print(f"  최고 거래:      ${metrics.best_trade:+.2f}")
    print(f"  최악 거래:      ${metrics.worst_trade:+.2f}")
    if metrics.confirm_events > 0:
        print("-" * 50)
        print(f"  Confirm 이벤트:  {metrics.confirm_events}")
        print(f"  평균 지연(봉):   {metrics.avg_confirm_delay_bars:.2f}")
        print(f"  중앙 지연(봉):   {metrics.median_confirm_delay_bars:.2f}")
        print(f"  평균 슬리피지:   {metrics.avg_confirm_slippage_atr:+.4f} ATR")
        print(f"  중앙 슬리피지:   {metrics.median_confirm_slippage_atr:+.4f} ATR")
    print("=" * 50)


def generate_chart(result: BacktestResult, save_path: str = "backtest_result.html"):
    """Plotly로 equity curve + 매매 포인트 차트 생성"""
    eq_df = pd.DataFrame(result.equity_curve)
    eq_df["timestamp"] = pd.to_datetime(eq_df["timestamp"])

    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        subplot_titles=("Equity Curve", "Trade PnL"),
        row_heights=[0.65, 0.35],
    )

    # Equity curve
    fig.add_trace(
        go.Scatter(
            x=eq_df["timestamp"], y=eq_df["equity"],
            mode="lines", name="Equity",
            line=dict(color="#2196F3", width=1.5),
        ),
        row=1, col=1,
    )

    # 초기 잔고 라인
    fig.add_hline(
        y=result.initial_balance, line_dash="dash",
        line_color="gray", opacity=0.5, row=1, col=1,
    )

    # 매매 포인트
    for trade in result.trades:
        color = "#4CAF50" if trade.pnl > 0 else "#F44336"

        # 진입
        fig.add_trace(
            go.Scatter(
                x=[pd.to_datetime(trade.timestamp)],
                y=[trade.entry_price if not eq_df.empty else 0],
                mode="markers",
                marker=dict(
                    symbol="triangle-up" if trade.side == "LONG" else "triangle-down",
                    size=8, color=color,
                ),
                showlegend=False,
                hovertext=f"{trade.side} Entry @ ${trade.entry_price:.2f}",
            ),
            row=1, col=1,
        )

    # Trade PnL 바차트
    if result.trades:
        trade_times = [pd.to_datetime(t.exit_timestamp) for t in result.trades]
        trade_pnls = [t.pnl for t in result.trades]
        colors = ["#4CAF50" if p > 0 else "#F44336" for p in trade_pnls]

        fig.add_trace(
            go.Bar(
                x=trade_times, y=trade_pnls,
                marker_color=colors, name="Trade PnL",
            ),
            row=2, col=1,
        )

    fig.update_layout(
        title="ETH Trading Bot - Backtest Result",
        height=700,
        template="plotly_dark",
        showlegend=False,
    )
    fig.update_yaxes(title_text="Equity (USDT)", row=1, col=1)
    fig.update_yaxes(title_text="PnL (USDT)", row=2, col=1)

    fig.write_html(save_path)
    print(f"\n차트 저장: {save_path}")
