"""ETH 자동매매 봇 - Streamlit 대시보드"""

import sqlite3
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

# 프로젝트 루트를 path에 추가
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# DB 경로
DB_PATH = PROJECT_ROOT / "data.db"

# DB 자동 초기화 (테이블 없으면 생성)
from data.database import init_db
init_db()

# 페이지 설정
st.set_page_config(page_title="ETH 자동매매 봇", page_icon="📈", layout="wide")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def load_balance_snapshots() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT timestamp, balance, unrealized_pnl FROM balance_snapshots ORDER BY timestamp",
        conn,
    )
    conn.close()
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def load_trades() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM trades ORDER BY id DESC",
        conn,
    )
    conn.close()
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
    return df


def load_daily_performance() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query(
        "SELECT * FROM daily_performance ORDER BY date DESC",
        conn,
    )
    conn.close()
    return df


def load_bot_state() -> dict:
    conn = get_connection()
    rows = conn.execute("SELECT key, value, updated_at FROM bot_state").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}


def load_open_trade() -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM trades WHERE status='OPEN' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    return dict(row) if row else None


# === 헤더 ===
st.title("📈 ETH 자동매매 봇")

if not DB_PATH.exists():
    st.warning("data.db 파일이 없습니다. 봇을 먼저 실행해주세요.")
    st.stop()

# 잔고 데이터
df_balance = load_balance_snapshots()

if df_balance.empty:
    st.info("아직 잔고 데이터가 없습니다.")
    st.stop()

latest_balance = df_balance.iloc[-1]["balance"]
first_balance = df_balance.iloc[0]["balance"]
total_return = (latest_balance - first_balance) / first_balance * 100 if first_balance > 0 else 0

col1, col2, col3 = st.columns(3)
col1.metric("현재 잔고", f"${latest_balance:,.2f}")
col2.metric("총 수익률", f"{total_return:+.2f}%")

bot_state = load_bot_state()
status_text = "🟢 운영중" if bot_state else "⚪ 데이터 없음"
col3.metric("봇 상태", status_text)

st.divider()

# === 포지션 현황 ===
st.subheader("📌 현재 포지션")
open_trade = load_open_trade()
if open_trade:
    pcol1, pcol2, pcol3, pcol4 = st.columns(4)
    pcol1.metric("방향", open_trade["side"])
    pcol2.metric("진입가", f"${open_trade['entry_price']:,.2f}")
    pcol3.metric("수량", f"{open_trade['quantity']} ETH")
    pcol4.metric("SL / TP", f"${open_trade['sl_price']:,.2f} / ${open_trade['tp_price']:,.2f}")
else:
    st.info("현재 보유 포지션 없음")

st.divider()

# === 수익률 차트 ===
st.subheader("💰 잔고 추이")
fig_balance = px.line(
    df_balance,
    x="timestamp",
    y="balance",
    labels={"timestamp": "시간", "balance": "잔고 (USDT)"},
)
fig_balance.update_layout(height=400)
st.plotly_chart(fig_balance, use_container_width=True)

# === 거래 내역 ===
st.subheader("📋 거래 내역")
df_trades = load_trades()

if not df_trades.empty:
    closed_trades = df_trades[df_trades["status"] == "CLOSED"].head(20)
    if not closed_trades.empty:
        display_cols = ["timestamp", "side", "entry_price", "exit_price", "quantity", "pnl", "fee", "exit_reason"]
        available_cols = [c for c in display_cols if c in closed_trades.columns]
        st.dataframe(
            closed_trades[available_cols].style.format({
                "entry_price": "${:,.2f}",
                "exit_price": "${:,.2f}",
                "pnl": "${:+,.2f}",
                "fee": "${:,.2f}",
            }, na_rep="-"),
            use_container_width=True,
        )
    else:
        st.info("아직 청산된 거래가 없습니다.")
else:
    st.info("거래 내역이 없습니다.")

st.divider()

# === 일별 성과 ===
st.subheader("📊 일별 성과")
df_daily = load_daily_performance()

if not df_daily.empty:
    fig_daily = px.bar(
        df_daily.sort_values("date"),
        x="date",
        y="total_pnl",
        color=df_daily.sort_values("date")["total_pnl"].apply(lambda x: "이익" if x >= 0 else "손실"),
        color_discrete_map={"이익": "#26a69a", "손실": "#ef5350"},
        labels={"date": "날짜", "total_pnl": "PnL (USDT)", "color": ""},
    )
    fig_daily.update_layout(height=350)
    st.plotly_chart(fig_daily, use_container_width=True)

    st.dataframe(
        df_daily.style.format({
            "starting_balance": "${:,.2f}",
            "ending_balance": "${:,.2f}",
            "total_pnl": "${:+,.2f}",
            "total_fees": "${:,.2f}",
            "max_drawdown": "{:.2%}",
        }, na_rep="-"),
        use_container_width=True,
    )
else:
    st.info("일별 성과 데이터가 없습니다.")

st.divider()

# === 설정 ===
st.subheader("⚙️ 전략 설정")
from config import settings

scol1, scol2 = st.columns(2)
with scol1:
    st.markdown("**지표 파라미터**")
    st.text(f"EMA: {settings.EMA_FAST}/{settings.EMA_SLOW}/{settings.EMA_TREND}")
    st.text(f"RSI: {settings.RSI_PERIOD} (진입: {settings.RSI_LOWER}-{settings.RSI_UPPER})")
    st.text(f"ATR: {settings.ATR_PERIOD}")
    st.text(f"SL: ATR × {settings.ATR_SL_MULTIPLIER} / TP: ATR × {settings.ATR_TP_MULTIPLIER}")

with scol2:
    st.markdown("**리스크 관리**")
    st.text(f"1회 리스크: {settings.RISK_PER_TRADE*100}%")
    st.text(f"일일 손실 한도: {settings.MAX_DAILY_LOSS*100}%")
    st.text(f"연속 손실 한도: {settings.MAX_CONSECUTIVE_LOSSES}회")
    st.text(f"최대 드로다운: {settings.MAX_DRAWDOWN*100}%")
    st.text(f"레버리지: {settings.LEVERAGE}x")

# === 자동 새로고침 ===
st.markdown("---")
st.caption("30초마다 자동 새로고침됩니다.")
st_autorefresh = st.empty()

# streamlit-autorefresh 없이 meta refresh 사용
import streamlit.components.v1 as components
components.html(
    '<meta http-equiv="refresh" content="30">',
    height=0,
)
