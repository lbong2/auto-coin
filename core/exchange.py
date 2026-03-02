"""Bybit exchange wrapper."""

import logging
import time

import ccxt

from config import settings

logger = logging.getLogger(__name__)


class Exchange:
    def __init__(self):
        self.symbol = settings.SYMBOL
        self.paper = settings.PAPER_TRADING

        # Paper mode: use public market data from Bybit, while private order/
        # position state is handled in-memory.
        self._paper_balance = float(settings.PAPER_INITIAL_BALANCE)
        self._paper_position: dict | None = None
        self._paper_orders: dict[str, dict] = {}
        self._paper_sl_tp: dict | None = None
        self._paper_trade_history: list[dict] = []
        self._paper_next_order_id = 1
        self._paper_next_fill_id = 1

        options: dict = {"enableRateLimit": True}
        if not self.paper:
            options["apiKey"] = settings.BYBIT_API_KEY
            options["secret"] = settings.BYBIT_API_SECRET
        if settings.TESTNET:
            options["sandbox"] = True

        self.client = ccxt.bybit(options)

        env = "testnet" if settings.TESTNET else "mainnet"
        if self.paper:
            logger.info(f"Bybit {env} connected (PAPER_TRADING enabled)")
        else:
            logger.info(f"Bybit {env} connected")

    def _now_ms(self) -> int:
        return int(time.time() * 1000)

    def _next_order_id(self) -> str:
        order_id = f"paper-order-{self._paper_next_order_id}"
        self._paper_next_order_id += 1
        return order_id

    def _next_fill_id(self) -> str:
        fill_id = f"paper-fill-{self._paper_next_fill_id}"
        self._paper_next_fill_id += 1
        return fill_id

    def _record_paper_fill(self, side: str, price: float, amount: float, fee: float):
        self._paper_trade_history.append({
            "id": self._next_fill_id(),
            "side": side.upper(),
            "price": float(price),
            "amount": float(amount),
            "fee": float(fee),
            "timestamp": self._now_ms(),
        })

    def _paper_fill_limit_order(self, order: dict):
        side = order["side"].lower()
        qty = float(order["amount"])
        entry_price = float(order["price"])
        position_side = "LONG" if side == "buy" else "SHORT"

        self._paper_position = {
            "side": position_side,
            "size": qty,
            "entry_price": entry_price,
            "leverage": settings.LEVERAGE,
        }
        self._paper_sl_tp = None
        order["status"] = "closed"
        order["filled"] = qty
        order["average"] = entry_price

        logger.info(
            f"[PAPER] Limit order filled: {position_side} {qty} ETH @ ${entry_price:.2f}"
        )

    def _paper_close_position(self, exit_price: float, reason: str) -> dict | None:
        if not self._paper_position:
            return None

        qty = float(self._paper_position["size"])
        entry_price = float(self._paper_position["entry_price"])
        side = self._paper_position["side"]

        if side == "LONG":
            gross_pnl = (exit_price - entry_price) * qty
            close_side = "SELL"
        else:
            gross_pnl = (entry_price - exit_price) * qty
            close_side = "BUY"

        fee = qty * exit_price * settings.FEE_TAKER
        realized_pnl = gross_pnl - fee
        self._paper_balance += realized_pnl
        self._record_paper_fill(close_side, exit_price, qty, fee)

        logger.info(
            f"[PAPER] Position closed ({reason}): {side} {qty} ETH @ ${exit_price:.2f}, "
            f"PnL=${realized_pnl:+.2f}"
        )

        self._paper_position = None
        self._paper_sl_tp = None

        return {
            "id": self._next_order_id(),
            "price": exit_price,
            "average": exit_price,
            "status": "closed",
            "filled": qty,
        }

    def _paper_process_sl_tp(self):
        if not self._paper_position or not self._paper_sl_tp:
            return

        price = self.get_ticker_price()
        side = self._paper_position["side"]
        sl_price = float(self._paper_sl_tp["sl"])
        tp_price = float(self._paper_sl_tp["tp"])

        if side == "LONG":
            if price <= sl_price:
                self._paper_close_position(price, "SL")
                return
            if price >= tp_price:
                self._paper_close_position(price, "TP")
                return
        else:
            if price >= sl_price:
                self._paper_close_position(price, "SL")
                return
            if price <= tp_price:
                self._paper_close_position(price, "TP")
                return

    def get_balance(self) -> float:
        """Return available USDT balance."""
        if self.paper:
            return float(self._paper_balance)

        balance = self.client.fetch_balance({"type": "swap"})
        return float(balance.get("USDT", {}).get("free", 0))

    def get_position(self) -> dict | None:
        """Return current ETHUSDT position."""
        if self.paper:
            self._paper_process_sl_tp()
            if not self._paper_position:
                return None

            mark_price = self.get_ticker_price()
            side = self._paper_position["side"]
            size = float(self._paper_position["size"])
            entry_price = float(self._paper_position["entry_price"])

            if side == "LONG":
                unrealized_pnl = (mark_price - entry_price) * size
            else:
                unrealized_pnl = (entry_price - mark_price) * size

            return {
                "side": side,
                "size": size,
                "entry_price": entry_price,
                "unrealized_pnl": unrealized_pnl,
                "leverage": int(self._paper_position.get("leverage", settings.LEVERAGE)),
            }

        positions = self.client.fetch_positions([self.symbol])
        for pos in positions:
            size = float(pos.get("contracts", 0) or 0)
            if size > 0:
                return {
                    "side": pos["side"].upper(),
                    "size": size,
                    "entry_price": float(pos["entryPrice"]),
                    "unrealized_pnl": float(pos.get("unrealizedPnl", 0)),
                    "leverage": int(pos.get("leverage", settings.LEVERAGE)),
                }
        return None

    def set_leverage(self, leverage: int = settings.LEVERAGE):
        """Set leverage on exchange."""
        if settings.DRY_RUN:
            logger.info("[DRY_RUN] set_leverage skipped")
            return

        if self.paper:
            logger.info(f"[PAPER] set_leverage skipped ({leverage}x)")
            return

        try:
            self.client.set_leverage(leverage, self.symbol)
            logger.info(f"Leverage set to {leverage}x")
        except ccxt.ExchangeError as e:
            if "leverage not modified" in str(e).lower():
                logger.debug(f"Leverage already {leverage}x")
            else:
                raise

    def create_limit_order(self, side: str, qty: float, price: float) -> dict:
        """Create limit order (side: buy/sell)."""
        if self.paper:
            order_id = self._next_order_id()
            order = {
                "id": order_id,
                "symbol": self.symbol,
                "type": "limit",
                "side": side.lower(),
                "amount": float(qty),
                "price": float(price),
                "status": "open",
                "timestamp": self._now_ms(),
                "filled": 0.0,
            }
            self._paper_orders[order_id] = order
            logger.info(f"[PAPER] Limit {side} order: {qty} ETH @ ${price:.2f} (id: {order_id})")
            return order

        order = self.client.create_order(
            symbol=self.symbol,
            type="limit",
            side=side.lower(),
            amount=qty,
            price=price,
        )
        logger.info(f"Limit {side} order: {qty} ETH @ ${price:.2f} (id: {order['id']})")
        return order

    def create_market_order(self, side: str, qty: float) -> dict:
        """Create market order."""
        if self.paper:
            exit_price = self.get_ticker_price()
            order_id = self._next_order_id()
            side_lower = side.lower()

            if not self._paper_position:
                logger.warning("[PAPER] No position to close for market order")
                return {
                    "id": order_id,
                    "price": exit_price,
                    "average": exit_price,
                    "status": "closed",
                    "filled": 0.0,
                }

            position_side = self._paper_position["side"]
            expected_side = "sell" if position_side == "LONG" else "buy"
            if side_lower != expected_side:
                logger.warning(
                    f"[PAPER] Market order side mismatch: expected={expected_side}, got={side_lower}"
                )

            pos_size = float(self._paper_position["size"])
            close_qty = min(float(qty), pos_size)
            if close_qty <= 0:
                logger.warning("[PAPER] close_qty <= 0, skip market close")
                return {
                    "id": order_id,
                    "price": exit_price,
                    "average": exit_price,
                    "status": "closed",
                    "filled": 0.0,
                }

            entry_price = float(self._paper_position["entry_price"])
            if position_side == "LONG":
                gross_pnl = (exit_price - entry_price) * close_qty
                close_side = "SELL"
            else:
                gross_pnl = (entry_price - exit_price) * close_qty
                close_side = "BUY"

            fee = close_qty * exit_price * settings.FEE_TAKER
            realized_pnl = gross_pnl - fee
            self._paper_balance += realized_pnl
            self._record_paper_fill(close_side, exit_price, close_qty, fee)

            remaining = pos_size - close_qty
            if remaining <= 1e-10:
                self._paper_position = None
                self._paper_sl_tp = None
            else:
                self._paper_position["size"] = remaining

            logger.info(
                f"[PAPER] Market {side} order: {close_qty} ETH @ ${exit_price:.2f} "
                f"(id: {order_id}, PnL=${realized_pnl:+.2f})"
            )
            return {
                "id": order_id,
                "price": exit_price,
                "average": exit_price,
                "status": "closed",
                "filled": close_qty,
            }

        order = self.client.create_order(
            symbol=self.symbol,
            type="market",
            side=side.lower(),
            amount=qty,
        )
        logger.info(f"Market {side} order: {qty} ETH (id: {order['id']})")
        return order

    def set_sl_tp(self, sl_price: float, tp_price: float, side: str, qty: float):
        """Set SL/TP on exchange (Bybit trading stop)."""
        if settings.DRY_RUN:
            logger.info("[DRY_RUN] set_sl_tp skipped")
            return

        if self.paper:
            self._paper_sl_tp = {
                "sl": float(sl_price),
                "tp": float(tp_price),
                "side": side.upper(),
                "qty": float(qty),
            }
            logger.info(f"[PAPER] SL/TP set: SL=${sl_price:.2f}, TP=${tp_price:.2f}")
            return

        try:
            params = {
                "stopLoss": str(round(sl_price, 2)),
                "takeProfit": str(round(tp_price, 2)),
                "category": "linear",
                "symbol": self.symbol,
                "positionIdx": 0,
            }
            self.client.private_post_v5_position_trading_stop(params)
            logger.info(f"SL/TP set: SL=${sl_price:.2f}, TP=${tp_price:.2f}")
        except Exception as e:
            logger.error(f"Failed to set SL/TP: {e}")
            raise

    def cancel_order(self, order_id: str):
        """Cancel unfilled order."""
        if self.paper:
            order = self._paper_orders.get(order_id)
            if not order:
                logger.warning(f"[PAPER] Order not found: {order_id}")
                return
            if order["status"] == "open":
                order["status"] = "canceled"
                logger.info(f"[PAPER] Order canceled: {order_id}")
                return
            logger.warning(f"[PAPER] Order already {order['status']}: {order_id}")
            return

        try:
            self.client.cancel_order(order_id, self.symbol)
            logger.info(f"Order canceled: {order_id}")
        except ccxt.OrderNotFound:
            logger.warning(f"Order not found (already filled/canceled): {order_id}")

    def get_order_status(self, order_id: str) -> str:
        """Return order status: open/closed/canceled."""
        if self.paper:
            order = self._paper_orders.get(order_id)
            if not order:
                return "not_found"

            status = order.get("status", "unknown")
            if status == "open":
                current_price = self.get_ticker_price()
                should_fill = (
                    (order["side"] == "buy" and current_price <= float(order["price"]))
                    or (order["side"] == "sell" and current_price >= float(order["price"]))
                )
                if should_fill:
                    self._paper_fill_limit_order(order)
                    status = "closed"
            return status

        try:
            order = self.client.fetch_order(order_id, self.symbol)
            return order.get("status", "unknown")
        except ccxt.OrderNotFound:
            return "not_found"

    def fetch_recent_trades(self, since_ms: int | None = None, limit: int = 50) -> list[dict]:
        """Fetch recent fills."""
        if self.paper:
            trades = self._paper_trade_history
            if since_ms is not None:
                trades = [t for t in trades if (t.get("timestamp") or 0) >= since_ms]
            return [dict(t) for t in trades[-limit:]]

        try:
            trades = self.client.fetch_my_trades(self.symbol, since=since_ms, limit=limit)
            return [
                {
                    "id": t["id"],
                    "side": t["side"].upper(),
                    "price": float(t["price"]),
                    "amount": float(t["amount"]),
                    "fee": float(t["fee"]["cost"]) if t.get("fee") else 0,
                    "timestamp": t["timestamp"],
                }
                for t in trades
            ]
        except Exception as e:
            logger.error(f"Failed to fetch fills: {e}")
            return []

    def fetch_ohlcv(self, timeframe: str, limit: int = 100):
        """Fetch OHLCV for market data."""
        return self.client.fetch_ohlcv(self.symbol, timeframe, limit=limit)

    def get_ticker_price(self) -> float:
        """Fetch current market price."""
        ticker = self.client.fetch_ticker(self.symbol)
        return float(ticker["last"])
