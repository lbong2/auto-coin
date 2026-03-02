"""ETH auto-trading bot main loop."""

import logging
import signal
import sys
import time
from datetime import datetime, timedelta, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pandas as pd

from config import settings
from core.exchange import Exchange
from core.order_manager import OrderManager
from core.strategy import Signal, ExitReason, analyze_signal, check_exit_signal
from core.risk_manager import calc_position_size, validate_entry
from data.fetcher import fetch_market_data
from data import database as db
from notify.telegram import TelegramNotifier


# === Logging setup ===
def setup_logging():
    log_dir = Path(__file__).parent / "logs"
    log_dir.mkdir(exist_ok=True)

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    file_handler = RotatingFileHandler(
        log_dir / "bot.log", maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(fmt)

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(file_handler)
    root.addHandler(console_handler)


logger = logging.getLogger(__name__)

# === Graceful shutdown ===
running = True


def shutdown_handler(signum, frame):
    _ = signum, frame
    global running
    logger.info("Shutdown signal received. Stopping safely...")
    running = False


signal.signal(signal.SIGINT, shutdown_handler)
signal.signal(signal.SIGTERM, shutdown_handler)


def next_hour_timestamp(now: datetime | None = None, buffer_sec: int = 10) -> float:
    """Return UTC timestamp for the next hour + buffer seconds."""
    now_utc = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    next_hour = now_utc.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    return next_hour.timestamp() + buffer_sec


def get_daily_pnl(now: datetime | None = None) -> float:
    """Return today's realized PnL (UTC date)."""
    trades = db.get_today_trades(now=now)
    return sum(t.get("pnl", 0) or 0 for t in trades)


def get_recent_results(limit: int = 10) -> list[bool]:
    """Return recent trade win/loss results ordered from old to new."""
    trades = db.get_recent_trades(limit)
    return [(t.get("pnl", 0) or 0) > 0 for t in reversed(trades)]


def _initial_balance_for_mode() -> float:
    """Return baseline initial balance for current runtime mode."""
    return settings.PAPER_INITIAL_BALANCE if settings.PAPER_TRADING else settings.INITIAL_BALANCE


def _runtime_env_label() -> str:
    """Return environment label used in logs and notifications."""
    market = "TESTNET" if settings.TESTNET else "MAINNET"
    if settings.PAPER_TRADING:
        return f"{market} PAPER"
    return market


def send_daily_report(notifier: TelegramNotifier, date: str, exchange: Exchange):
    """Send daily trade summary report."""
    try:
        trades = db.get_trades_by_utc_date(date)
        total = len(trades)
        wins = sum(1 for t in trades if (t.get("pnl", 0) or 0) > 0)
        losses = total - wins
        pnl = sum(t.get("pnl", 0) or 0 for t in trades)
        fees = sum(t.get("fee", 0) or 0 for t in trades)
        balance = exchange.get_balance()
        base_balance = _initial_balance_for_mode()
        total_return = (balance - base_balance) / base_balance * 100 if base_balance > 0 else 0
        notifier.notify_daily_report(date, total, wins, losses, pnl, fees, balance, total_return)
    except Exception as e:
        logger.error(f"Failed to send daily report: {e}")


def _save_daily_perf(date: str, exchange: Exchange):
    """Persist daily metrics into daily_performance table."""
    try:
        trades = db.get_trades_by_utc_date(date)
        total = len(trades)
        wins = sum(1 for t in trades if (t.get("pnl", 0) or 0) > 0)
        losses = total - wins
        pnl = sum(t.get("pnl", 0) or 0 for t in trades)
        fees = sum(t.get("fee", 0) or 0 for t in trades)
        balance = exchange.get_balance()
        starting_balance = balance - pnl + fees
        peak = db.get_peak_balance() or balance
        mdd = (peak - balance) / peak * 100 if peak > 0 else 0
        db.save_daily_performance(date, starting_balance, balance, total, wins, losses, pnl, fees, mdd)
    except Exception as e:
        logger.error(f"Failed to save daily performance: {e}")


def _resolve_exchange_closed(
    exchange: Exchange, open_trade: dict
) -> tuple[float, float, float]:
    """Resolve realized close info from exchange fills when position is already closed.

    Returns:
        (exit_price, realized_pnl, total_fee)
        On failure, returns (0, 0, 0) to preserve existing fallback behavior.
    """
    entry_side = open_trade["side"]  # "LONG" or "SHORT"
    entry_price = open_trade["entry_price"]
    qty = open_trade["quantity"]

    # Query fills only after the original entry timestamp.
    since_ms = None
    if open_trade.get("timestamp"):
        try:
            ts = pd.Timestamp(open_trade["timestamp"])
            since_ms = int(ts.timestamp() * 1000)
        except Exception:
            pass

    trades = exchange.fetch_recent_trades(since_ms=since_ms)
    if not trades:
        logger.warning("No fill history found for closure; recording PnL as 0")
        return 0.0, 0.0, 0.0

    # For a long position, close side is SELL; for short, close side is BUY.
    close_side = "SELL" if entry_side == "LONG" else "BUY"
    close_fills = [t for t in trades if t["side"] == close_side]

    if not close_fills:
        logger.warning("No close-side fills found; recording PnL as 0")
        return 0.0, 0.0, 0.0

    # Apply fills in timestamp order and cap by expected quantity.
    close_fills.sort(key=lambda x: x.get("timestamp") or 0)

    remaining = float(qty)
    filled_qty = 0.0
    notional = 0.0
    total_fee = 0.0

    for fill in close_fills:
        if remaining <= 1e-10:
            break

        fill_amount = float(fill.get("amount", 0) or 0)
        if fill_amount <= 0:
            continue

        used_amount = min(fill_amount, remaining)
        fill_price = float(fill.get("price", 0) or 0)
        fill_fee = float(fill.get("fee", 0) or 0)

        filled_qty += used_amount
        notional += fill_price * used_amount
        total_fee += fill_fee * (used_amount / fill_amount)
        remaining -= used_amount

    if filled_qty <= 0:
        logger.warning("No valid close fill quantity; recording PnL as 0")
        return 0.0, 0.0, 0.0

    exit_price = notional / filled_qty

    # Realized PnL calculation.
    if entry_side == "LONG":
        realized_pnl = (exit_price - entry_price) * filled_qty - total_fee
    else:
        realized_pnl = (entry_price - exit_price) * filled_qty - total_fee

    if filled_qty < qty - 1e-8:
        logger.warning(
            f"Close fill quantity mismatch: expected={qty}, filled={filled_qty}. "
            "Using partial fill info for settlement."
        )

    return exit_price, realized_pnl, total_fee


def run_cycle(exchange: Exchange, order_mgr: OrderManager, notifier: TelegramNotifier | None = None):
    """Run one hourly trading cycle."""
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    logger.info(f"=== Trading cycle start: {now_str} ===")

    # 1. Fetch market data and indicators.
    try:
        df_1h, df_4h = fetch_market_data(exchange.client)
    except Exception as e:
        logger.error(f"Failed to fetch market data: {e}")
        if notifier:
            notifier.notify_error(f"Failed to fetch market data: {e}")
        return

    if df_1h.empty or df_4h.empty:
        logger.warning("Market data is empty; skipping this cycle")
        return

    # 2. Read account balance.
    try:
        balance = exchange.get_balance()
    except Exception as e:
        logger.error(f"Failed to fetch balance: {e}")
        return

    logger.info(f"Current balance: ${balance:.2f}")

    # 3. Check pending orders first.
    if order_mgr.has_pending_order:
        status = order_mgr.check_pending_order()
        if status == "pending":
            logger.info("Pending order is still open; ending cycle")
            db.save_balance_snapshot(balance)
            return
        if status == "filled":
            logger.info("Pending order filled; switched to position monitoring")

    # 4. Check current position.
    position = exchange.get_position()

    if position:
        logger.info(
            f"Open position: {position['side']} {position['size']} ETH "
            f"@ ${position['entry_price']:.2f} (Unrealized ${position['unrealized_pnl']:+.2f})"
        )

        # 5. Check exit conditions (server-side SL/TP, signal exit, RSI exit).
        open_trade = db.get_open_trade()
        if open_trade:
            exit_reason, _ = check_exit_signal(
                position["side"],
                position["entry_price"],
                open_trade["sl_price"],
                open_trade["tp_price"],
                df_1h,
                check_bar_hl=False,  # Real-time mode uses close-based checks.
            )
            if exit_reason in (ExitReason.SOFT_STOP, ExitReason.SIGNAL, ExitReason.RSI_EXTREME):
                logger.info(f"Exit signal triggered: {exit_reason.value}")
                order_mgr.handle_exit(position, exit_reason.value)
    else:
        # 6. No position: check for new entries.
        if order_mgr.has_pending_order:
            db.save_balance_snapshot(balance)
            return

        # If DB has an open trade but exchange has no position, settle as SL/TP close.
        open_trade = db.get_open_trade()
        if open_trade:
            logger.info("No exchange position but open DB trade exists; settling as exchange-side close")
            # Resolve actual close details from recent exchange fills.
            exit_price, realized_pnl, total_fee = _resolve_exchange_closed(
                exchange, open_trade
            )
            db.close_trade(
                open_trade["id"],
                exit_price=exit_price,
                pnl=realized_pnl,
                fee=total_fee,
                exit_reason="EXCHANGE_CLOSED",
            )
            order_mgr.current_trade_id = None

            # Refresh balance after settlement.
            balance = exchange.get_balance()
            logger.info(
                f"Exchange-side close settled: exit=${exit_price:.2f}, "
                f"PnL=${realized_pnl:+.2f}, fee=${total_fee:.2f}"
            )
            if notifier:
                notifier.notify_exit(
                    open_trade["side"], open_trade["entry_price"],
                    exit_price, realized_pnl, total_fee,
                    "EXCHANGE_CLOSED (SL/TP)", balance,
                )

        signal_info = analyze_signal(df_1h, df_4h)
        signal = signal_info.signal
        blocker_text = ",".join(signal_info.blockers) if signal_info.blockers else "-"
        logger.info(
            "Signal: %s (trigger=%s, long=%d/%d, short=%d/%d, adx=%.2f, gap=%.4f, "
            "slope_fast=%.5f, slope_slow=%.5f, vol=%.2f, atrx=%.2f, "
            "regime=%s, confirm=%s[%s:%d], blockers=%s)",
            signal.value,
            signal_info.trigger_signal.value,
            signal_info.long_score,
            signal_info.long_score_min,
            signal_info.short_score,
            signal_info.short_score_min,
            signal_info.adx,
            signal_info.ema_gap_pct,
            signal_info.ema_fast_slope_pct,
            signal_info.ema_slow_slope_pct,
            signal_info.volume_ratio,
            signal_info.atr_expand_ratio,
            signal_info.regime,
            signal_info.confirm_state,
            signal_info.confirm_mode,
            signal_info.confirm_bars,
            blocker_text,
        )

        if signal != Signal.HOLD:
            # R-06: MAX_POSITIONS check.
            open_positions = exchange.get_position()
            if open_positions and settings.MAX_POSITIONS <= 1:
                logger.info("MAX_POSITIONS reached; skipping new entry")
            else:
                # Risk check.
                if settings.PAPER_TRADING:
                    peak = max(db.get_peak_balance() or balance, settings.PAPER_INITIAL_BALANCE)
                else:
                    peak = db.get_peak_balance() or balance
                daily_pnl = get_daily_pnl()
                recent = get_recent_results()

                risk = validate_entry(balance, peak, daily_pnl, recent)
                if not risk.allowed:
                    logger.warning(f"Risk blocked entry: {risk.reason}")
                else:
                    # Position sizing.
                    latest_1h = df_1h.iloc[-1]
                    atr = latest_1h["atr"]
                    close = latest_1h["close"]
                    if pd.isna(atr) or atr <= 0:
                        logger.warning("ATR is invalid; skipping entry")
                    else:
                        qty = calc_position_size(balance, atr)
                        required_margin = qty * close / settings.LEVERAGE
                        if required_margin > balance * 0.95:
                            logger.warning(
                                f"Insufficient margin: need ${required_margin:.2f} > available ${balance * 0.95:.2f}"
                            )
                        elif qty > 0:
                            # S-04: Calculate SL/TP from entry_price (after limit offset)
                            # to match backtest engine logic.
                            if signal == Signal.LONG:
                                entry_price = close * (1 - settings.LIMIT_OFFSET_PCT)
                                sl = entry_price - atr * settings.ATR_SL_MULTIPLIER
                                tp = entry_price + atr * settings.ATR_TP_MULTIPLIER
                            else:
                                entry_price = close * (1 + settings.LIMIT_OFFSET_PCT)
                                sl = entry_price + atr * settings.ATR_SL_MULTIPLIER
                                tp = entry_price - atr * settings.ATR_TP_MULTIPLIER

                            order_mgr.place_entry_order(signal, close, qty, sl, tp)

    # 7. Snapshot balance and unrealized PnL.
    unrealized = position["unrealized_pnl"] if position else 0
    db.save_balance_snapshot(balance, unrealized)
    logger.info(f"Cycle complete. Balance: ${balance:.2f}")


def preflight_check(exchange: Exchange, notifier: TelegramNotifier) -> float:
    """Run startup checks and return current balance. Exit on failure."""
    env = _runtime_env_label()

    if not settings.TESTNET and not settings.PAPER_TRADING:
        logger.warning("=" * 50)
        logger.warning("  LIVE MODE: Real funds are used for trading")
        logger.warning("=" * 50)

    # API connectivity check.
    try:
        balance = exchange.get_balance()
    except Exception as e:
        logger.error(f"API connectivity failed: {e}")
        logger.error("Check API key/secret settings.")
        sys.exit(1)

    # Minimum balance check.
    if settings.PAPER_TRADING:
        if balance <= 0:
            logger.error(f"Paper balance too low: ${balance:.2f} (check PAPER_INITIAL_BALANCE)")
            sys.exit(1)
    else:
        if balance < 10:
            logger.error(f"Balance too low: ${balance:.2f} (minimum $10 required)")
            sys.exit(1)

    logger.info(f"Preflight check passed: {env}, balance=${balance:.2f}")

    # Telegram connectivity check.
    if notifier.enabled:
        notifier.send_message(f"Bot startup check ({env})")
    return balance


def main():
    setup_logging()

    env = _runtime_env_label()
    logger.info(f"ETH auto-trading bot start ({env})")
    logger.info(
        f"Strategy: EMA({settings.EMA_FAST}/{settings.EMA_SLOW}/{settings.EMA_TREND})"
        " + RSI + ATR + ADX(score)"
    )
    logger.info(f"Leverage: {settings.LEVERAGE}x, Symbol: {settings.SYMBOL}")
    if settings.DRY_RUN:
        logger.info("Dry-run mode: orders are not executed")
    if settings.PAPER_TRADING:
        logger.info(f"Paper trading mode: initial balance ${settings.PAPER_INITIAL_BALANCE:.2f}")

    if not settings.PAPER_TRADING and not settings.BYBIT_API_KEY:
        logger.error("API key is not configured. Check your .env file.")
        sys.exit(1)

    # Initialize database.
    db.init_db()

    # Initialize exchange client.
    exchange = Exchange()
    exchange.set_leverage()

    # Initialize Telegram notifier.
    notifier = TelegramNotifier()

    # Preflight checks.
    balance = preflight_check(exchange, notifier)

    # Initialize order manager.
    order_mgr = OrderManager(exchange, notifier=notifier)
    order_mgr.sync_state()

    db.save_balance_snapshot(balance)
    notifier.notify_bot_start(env, balance)

    # Track UTC date for daily report boundaries.
    last_report_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Run one cycle immediately on startup.
    logger.info("Run first cycle immediately")
    try:
        run_cycle(exchange, order_mgr, notifier)
    except Exception as e:
        logger.error(f"Cycle exception: {e}", exc_info=True)
        if notifier:
            notifier.notify_error(f"Cycle exception: {e}")

    # Main loop: run each hour at HH:00:10 UTC.
    while running:
        next_ts = next_hour_timestamp()
        wait_sec = next_ts - time.time()

        if wait_sec > 0:
            logger.info(f"Wait {wait_sec / 60:.1f} minutes until next cycle")
            # 1-second checks for graceful shutdown.
            while running and time.time() < next_ts:
                time.sleep(1)

        if running:
            # On UTC date change: send report and save daily performance.
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            if today != last_report_date:
                send_daily_report(notifier, last_report_date, exchange)
                _save_daily_perf(last_report_date, exchange)
                last_report_date = today

            try:
                run_cycle(exchange, order_mgr, notifier)
            except Exception as e:
                logger.error(f"Cycle exception: {e}", exc_info=True)
                if notifier:
                    notifier.notify_error(f"Cycle exception: {e}")

    notifier.notify_bot_stop()
    logger.info("Bot shutdown complete")


if __name__ == "__main__":
    main()
