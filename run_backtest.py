"""백테스트 실행 스크립트"""

import sys

from backtest.engine import BacktestEngine
from backtest.report import calc_metrics, print_report, generate_chart


def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 180

    print(f"ETH 자동매매 봇 백테스트 ({days}일)")
    print("-" * 40)

    engine = BacktestEngine(days=days)
    result = engine.run()

    metrics = calc_metrics(result)
    print_report(result, metrics)
    generate_chart(result, "backtest_result.html")

    # 거래 내역 요약
    if result.trades:
        print(f"\n최근 10개 거래:")
        print(f"{'시간':<22} {'방향':<6} {'진입가':>10} {'청산가':>10} {'PnL':>8} {'사유':<10}")
        print("-" * 70)
        for t in result.trades[-10:]:
            print(
                f"{t.timestamp[:19]:<22} {t.side:<6} "
                f"${t.entry_price:>9.2f} ${t.exit_price:>9.2f} "
                f"${t.pnl:>+7.2f} {t.exit_reason:<10}"
            )


if __name__ == "__main__":
    main()
