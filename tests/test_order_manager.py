"""core/order_manager.py 단위 테스트"""

from unittest.mock import MagicMock, patch

import pytest

from core.order_manager import OrderManager
from core.strategy import Signal


@pytest.fixture
def mock_exchange():
    ex = MagicMock()
    ex.get_balance.return_value = 100.0
    ex.create_limit_order.return_value = {"id": "order-001", "price": 2000.0}
    ex.create_market_order.return_value = {"id": "order-002", "average": 2050.0, "price": 2050.0}
    ex.get_order_status.return_value = "closed"
    ex.get_position.return_value = None
    return ex


@pytest.fixture
def mock_notifier():
    return MagicMock()


@pytest.fixture
def order_mgr(mock_exchange, mock_notifier):
    return OrderManager(mock_exchange, mock_notifier)


class TestPlaceEntryOrder:
    @patch("core.order_manager.db")
    def test_long_order(self, mock_db, order_mgr, monkeypatch):
        """LONG limit 주문 생성"""
        monkeypatch.setattr("config.settings.DRY_RUN", False)
        monkeypatch.setattr("config.settings.LIMIT_OFFSET_PCT", 0.0005)
        monkeypatch.setattr("config.settings.LEVERAGE", 3)
        mock_db.save_trade.return_value = 1

        result = order_mgr.place_entry_order(
            Signal.LONG, close_price=2000.0, qty=0.05, sl=1950.0, tp=2100.0
        )

        assert result is True
        order_mgr.exchange.create_limit_order.assert_called_once()
        call_args = order_mgr.exchange.create_limit_order.call_args
        assert call_args[0][0] == "buy"  # side
        assert call_args[0][2] < 2000.0  # price < close (LONG offset)

    @patch("core.order_manager.db")
    def test_short_order(self, mock_db, order_mgr, monkeypatch):
        """SHORT limit 주문 생성"""
        monkeypatch.setattr("config.settings.DRY_RUN", False)
        monkeypatch.setattr("config.settings.LIMIT_OFFSET_PCT", 0.0005)
        monkeypatch.setattr("config.settings.LEVERAGE", 3)
        mock_db.save_trade.return_value = 1

        result = order_mgr.place_entry_order(
            Signal.SHORT, close_price=2000.0, qty=0.05, sl=2050.0, tp=1900.0
        )

        assert result is True
        call_args = order_mgr.exchange.create_limit_order.call_args
        assert call_args[0][0] == "sell"
        assert call_args[0][2] > 2000.0  # price > close (SHORT offset)

    def test_dry_run(self, order_mgr, monkeypatch):
        """DRY_RUN=True → False 반환, API 미호출"""
        monkeypatch.setattr("config.settings.DRY_RUN", True)

        result = order_mgr.place_entry_order(
            Signal.LONG, 2000.0, 0.05, 1950.0, 2100.0
        )

        assert result is False
        order_mgr.exchange.create_limit_order.assert_not_called()


class TestCheckPendingOrder:
    @patch("core.order_manager.db")
    def test_filled(self, mock_db, order_mgr):
        """체결 완료 → 'filled'"""
        order_mgr.pending_order_id = "order-001"
        order_mgr.exchange.get_order_status.return_value = "closed"
        mock_db.get_open_trade.return_value = {
            "id": 1, "sl_price": 1950.0, "tp_price": 2100.0,
            "side": "LONG", "quantity": 0.05,
        }

        result = order_mgr.check_pending_order()

        assert result == "filled"
        assert order_mgr.pending_order_id is None
        order_mgr.exchange.set_sl_tp.assert_called_once()

    @patch("core.order_manager.db")
    def test_timeout_cancel(self, mock_db, order_mgr, monkeypatch):
        """UNFILLED_CANCEL_BARS 초과 → 취소"""
        monkeypatch.setattr("config.settings.UNFILLED_CANCEL_BARS", 3)
        order_mgr.pending_order_id = "order-001"
        order_mgr.pending_order_bars = 2
        order_mgr.current_trade_id = 1
        order_mgr.exchange.get_order_status.return_value = "open"

        result = order_mgr.check_pending_order()

        assert result == "canceled"
        order_mgr.exchange.cancel_order.assert_called_once_with("order-001")

    def test_none_when_no_pending(self, order_mgr):
        """pending 없음 → 'none'"""
        assert order_mgr.check_pending_order() == "none"


class TestHasPendingOrder:
    def test_true(self, order_mgr):
        order_mgr.pending_order_id = "order-001"
        assert order_mgr.has_pending_order is True

    def test_false(self, order_mgr):
        assert order_mgr.has_pending_order is False


class TestHandleExit:
    @patch("core.order_manager.db")
    def test_long_exit_pnl(self, mock_db, order_mgr, monkeypatch):
        """LONG 청산 PnL 계산"""
        monkeypatch.setattr("config.settings.DRY_RUN", False)
        monkeypatch.setattr("config.settings.FEE_TAKER", 0.00055)
        order_mgr.current_trade_id = 1

        position = {"side": "LONG", "size": 0.05, "entry_price": 2000.0}
        result = order_mgr.handle_exit(position, "TP")

        assert result is True
        order_mgr.exchange.create_market_order.assert_called_once_with("sell", 0.05)

    @patch("core.order_manager.db")
    def test_short_exit_pnl(self, mock_db, order_mgr, monkeypatch):
        """SHORT 청산 PnL 계산"""
        monkeypatch.setattr("config.settings.DRY_RUN", False)
        monkeypatch.setattr("config.settings.FEE_TAKER", 0.00055)
        order_mgr.current_trade_id = 1

        position = {"side": "SHORT", "size": 0.05, "entry_price": 2000.0}
        result = order_mgr.handle_exit(position, "SL")

        assert result is True
        order_mgr.exchange.create_market_order.assert_called_once_with("buy", 0.05)

    def test_dry_run_exit(self, order_mgr, monkeypatch):
        """DRY_RUN → False 반환"""
        monkeypatch.setattr("config.settings.DRY_RUN", True)
        position = {"side": "LONG", "size": 0.05, "entry_price": 2000.0}
        result = order_mgr.handle_exit(position, "SL")
        assert result is False


class TestSetSlTp:
    def test_retry_success(self, order_mgr):
        """1회 실패 → 재시도 후 성공"""
        order_mgr.exchange.set_sl_tp.side_effect = [Exception("timeout"), None]

        trade = {"sl_price": 1950.0, "tp_price": 2100.0, "side": "LONG", "quantity": 0.05}
        order_mgr._set_sl_tp(trade, _max_retries=2)

        assert order_mgr.exchange.set_sl_tp.call_count == 2

    @patch("core.order_manager.db")
    def test_failsafe_market_close(self, mock_db, order_mgr):
        """2회 실패 → 시장가 청산 (fail-safe)"""
        order_mgr.exchange.set_sl_tp.side_effect = Exception("always fail")
        order_mgr.current_trade_id = 1

        trade = {"sl_price": 1950.0, "tp_price": 2100.0, "side": "LONG", "quantity": 0.05}
        order_mgr._set_sl_tp(trade, _max_retries=2)

        order_mgr.exchange.create_market_order.assert_called_once_with("sell", 0.05)


class TestSyncState:
    @patch("core.order_manager.db")
    def test_position_exists(self, mock_db, order_mgr):
        """재시작 시 포지션 복구"""
        mock_db.get_open_trade.return_value = {
            "id": 1, "order_id": "order-001",
            "sl_price": 1950.0, "tp_price": 2100.0,
            "side": "LONG", "quantity": 0.05,
        }
        order_mgr.exchange.get_position.return_value = {
            "side": "LONG", "size": 0.05, "entry_price": 2000.0,
        }

        order_mgr.sync_state()

        assert order_mgr.current_trade_id == 1
        order_mgr.exchange.set_sl_tp.assert_called_once()

    @patch("core.order_manager.db")
    def test_no_position_cancel(self, mock_db, order_mgr):
        """DB에 거래 있지만 거래소 포지션 없고 주문 취소됨 → 정리"""
        mock_db.get_open_trade.return_value = {
            "id": 1, "order_id": "order-001",
            "sl_price": 1950.0, "tp_price": 2100.0,
            "side": "LONG", "quantity": 0.05,
        }
        order_mgr.exchange.get_position.return_value = None
        order_mgr.exchange.get_order_status.return_value = "canceled"

        order_mgr.sync_state()

        mock_db.close_trade.assert_called_once()
