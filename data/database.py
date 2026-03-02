"""SQLite 데이터베이스 관리"""

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data.db"


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """DB 테이블 생성"""
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            side TEXT NOT NULL,
            entry_price REAL NOT NULL,
            exit_price REAL,
            quantity REAL NOT NULL,
            leverage INTEGER NOT NULL,
            sl_price REAL,
            tp_price REAL,
            pnl REAL,
            fee REAL,
            exit_reason TEXT,
            exit_timestamp TEXT,
            order_id TEXT,
            status TEXT DEFAULT 'OPEN'
        );

        CREATE TABLE IF NOT EXISTS balance_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            balance REAL NOT NULL,
            unrealized_pnl REAL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS daily_performance (
            date TEXT PRIMARY KEY,
            starting_balance REAL,
            ending_balance REAL,
            total_trades INTEGER,
            winning_trades INTEGER,
            losing_trades INTEGER,
            total_pnl REAL,
            total_fees REAL,
            max_drawdown REAL
        );

        CREATE TABLE IF NOT EXISTS bot_state (
            key TEXT PRIMARY KEY,
            value TEXT,
            updated_at TEXT
        );
    """)
    conn.commit()
    conn.close()


def save_trade(trade: dict) -> int:
    """거래 기록 저장, ID 반환"""
    conn = get_connection()
    cur = conn.execute(
        """INSERT INTO trades
        (timestamp, side, entry_price, quantity, leverage, sl_price, tp_price, order_id, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            trade["timestamp"],
            trade["side"],
            trade["entry_price"],
            trade["quantity"],
            trade["leverage"],
            trade["sl_price"],
            trade["tp_price"],
            trade.get("order_id", ""),
            "OPEN",
        ),
    )
    conn.commit()
    trade_id = cur.lastrowid
    conn.close()
    return trade_id


def close_trade(trade_id: int, exit_price: float, pnl: float, fee: float, exit_reason: str):
    """거래 청산 업데이트"""
    now = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    conn.execute(
        """UPDATE trades SET exit_price=?, pnl=?, fee=?, exit_reason=?,
        exit_timestamp=?, status='CLOSED' WHERE id=?""",
        (exit_price, pnl, fee, exit_reason, now, trade_id),
    )
    conn.commit()
    conn.close()


def get_open_trade() -> dict | None:
    """현재 열린 거래 조회"""
    conn = get_connection()
    row = conn.execute("SELECT * FROM trades WHERE status='OPEN' ORDER BY id DESC LIMIT 1").fetchone()
    conn.close()
    return dict(row) if row else None


def save_balance_snapshot(balance: float, unrealized_pnl: float = 0.0):
    """잔고 스냅샷 저장"""
    now = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    conn.execute(
        "INSERT INTO balance_snapshots (timestamp, balance, unrealized_pnl) VALUES (?, ?, ?)",
        (now, balance, unrealized_pnl),
    )
    conn.commit()
    conn.close()


def get_today_trades(now: datetime | None = None) -> list[dict]:
    """오늘(UTC) 청산된 거래 목록 조회"""
    now_utc = now.astimezone(timezone.utc) if now is not None else datetime.now(timezone.utc)
    day_start = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
    day_end = day_start + timedelta(days=1)

    conn = get_connection()
    rows = conn.execute(
        """
        SELECT * FROM trades
        WHERE status='CLOSED'
          AND exit_timestamp IS NOT NULL
          AND exit_timestamp >= ?
          AND exit_timestamp < ?
        """,
        (day_start.isoformat(), day_end.isoformat()),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_trades_by_utc_date(date_str: str) -> list[dict]:
    """지정한 UTC 날짜(YYYY-MM-DD)에 청산된 거래 목록 조회"""
    day_start = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    day_end = day_start + timedelta(days=1)

    conn = get_connection()
    rows = conn.execute(
        """
        SELECT * FROM trades
        WHERE status='CLOSED'
          AND exit_timestamp IS NOT NULL
          AND exit_timestamp >= ?
          AND exit_timestamp < ?
        """,
        (day_start.isoformat(), day_end.isoformat()),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_recent_trades(limit: int = 10) -> list[dict]:
    """최근 거래 조회"""
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM trades WHERE status='CLOSED' ORDER BY id DESC LIMIT ?",
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_state(key: str) -> str | None:
    """봇 상태 조회"""
    conn = get_connection()
    row = conn.execute("SELECT value FROM bot_state WHERE key=?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else None


def set_state(key: str, value: str):
    """봇 상태 저장"""
    now = datetime.now(timezone.utc).isoformat()
    conn = get_connection()
    conn.execute(
        "INSERT OR REPLACE INTO bot_state (key, value, updated_at) VALUES (?, ?, ?)",
        (key, value, now),
    )
    conn.commit()
    conn.close()


def save_daily_performance(
    date: str,
    starting_balance: float,
    ending_balance: float,
    total_trades: int,
    winning_trades: int,
    losing_trades: int,
    total_pnl: float,
    total_fees: float,
    max_drawdown: float,
):
    """일별 성과 저장 (upsert)"""
    conn = get_connection()
    conn.execute(
        """INSERT OR REPLACE INTO daily_performance
        (date, starting_balance, ending_balance, total_trades, winning_trades, losing_trades,
         total_pnl, total_fees, max_drawdown)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (date, starting_balance, ending_balance, total_trades, winning_trades, losing_trades,
         total_pnl, total_fees, max_drawdown),
    )
    conn.commit()
    conn.close()


def get_peak_balance() -> float:
    """최고 잔고 조회"""
    conn = get_connection()
    row = conn.execute("SELECT MAX(balance) as peak FROM balance_snapshots").fetchone()
    conn.close()
    return row["peak"] if row and row["peak"] else 0.0
