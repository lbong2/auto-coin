"""data/database.py 단위 테스트 (in-memory SQLite)"""

import sqlite3
from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from data import database as db


@pytest.fixture(autouse=True)
def in_memory_db(monkeypatch, tmp_path):
    """모든 테스트에서 임시 파일 DB 사용 (각 함수가 conn.close() 하므로 in-memory 공유 불가)"""
    db_path = tmp_path / "test.db"

    def mock_get_connection():
        conn = sqlite3.connect(str(db_path))
        conn.row_factory = sqlite3.Row
        return conn

    monkeypatch.setattr("data.database.get_connection", mock_get_connection)
    db.init_db()
    yield db_path


def _sample_trade():
    return {
        "timestamp": "2026-01-15T10:00:00+00:00",
        "side": "LONG",
        "entry_price": 2000.0,
        "quantity": 0.05,
        "leverage": 3,
        "sl_price": 1950.0,
        "tp_price": 2100.0,
        "order_id": "test-order-001",
    }


class TestInitDb:
    def test_tables_created(self, in_memory_db):
        """테이블 생성 확인"""
        conn = sqlite3.connect(str(in_memory_db))
        conn.row_factory = sqlite3.Row
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        conn.close()
        table_names = {row["name"] for row in tables}
        assert "trades" in table_names
        assert "balance_snapshots" in table_names
        assert "daily_performance" in table_names
        assert "bot_state" in table_names


class TestTrades:
    def test_save_and_get(self):
        """저장 후 조회 일치"""
        trade_id = db.save_trade(_sample_trade())
        assert trade_id > 0

        open_trade = db.get_open_trade()
        assert open_trade is not None
        assert open_trade["side"] == "LONG"
        assert open_trade["entry_price"] == 2000.0
        assert open_trade["status"] == "OPEN"

    def test_close_trade(self):
        """청산 업데이트"""
        trade_id = db.save_trade(_sample_trade())
        db.close_trade(trade_id, exit_price=2050.0, pnl=2.5, fee=0.05, exit_reason="TP")

        open_trade = db.get_open_trade()
        assert open_trade is None

    def test_get_open_trade_none(self):
        """열린 거래 없으면 None"""
        assert db.get_open_trade() is None

    def test_get_recent_trades_limit(self):
        """limit 파라미터 동작"""
        for i in range(5):
            tid = db.save_trade(_sample_trade())
            db.close_trade(tid, 2050.0, 2.5, 0.05, "TP")

        trades = db.get_recent_trades(limit=3)
        assert len(trades) == 3

    def test_get_recent_trades_empty(self):
        """거래 없으면 빈 리스트"""
        trades = db.get_recent_trades()
        assert trades == []


class TestBalanceSnapshot:
    def test_save_and_peak(self):
        """잔고 스냅샷 저장 및 최고 잔고 조회"""
        db.save_balance_snapshot(100.0)
        db.save_balance_snapshot(120.0)
        db.save_balance_snapshot(110.0)

        assert db.get_peak_balance() == 120.0

    def test_peak_no_data(self):
        """스냅샷 없으면 0.0"""
        assert db.get_peak_balance() == 0.0


class TestBotState:
    def test_set_and_get(self):
        """봇 상태 저장/조회"""
        db.set_state("last_signal", "LONG")
        assert db.get_state("last_signal") == "LONG"

    def test_get_nonexistent(self):
        """없는 키 → None"""
        assert db.get_state("nonexistent") is None

    def test_update_state(self):
        """상태 업데이트 (upsert)"""
        db.set_state("mode", "active")
        db.set_state("mode", "paused")
        assert db.get_state("mode") == "paused"


class TestDailyPerformance:
    def test_save_daily(self):
        """일별 성과 저장"""
        db.save_daily_performance(
            date="2026-01-15",
            starting_balance=100.0,
            ending_balance=105.0,
            total_trades=3,
            winning_trades=2,
            losing_trades=1,
            total_pnl=5.0,
            total_fees=0.15,
            max_drawdown=0.03,
        )
        # upsert 테스트
        db.save_daily_performance(
            date="2026-01-15",
            starting_balance=100.0,
            ending_balance=108.0,
            total_trades=5,
            winning_trades=3,
            losing_trades=2,
            total_pnl=8.0,
            total_fees=0.25,
            max_drawdown=0.04,
        )
