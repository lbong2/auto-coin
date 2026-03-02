"""ETH 자동매매 봇 - Streamlit 대시보드 (v2)"""

import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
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

# === 커스텀 CSS ===
st.markdown("""
<style>
/* KPI 카드 스타일 */
div[data-testid="stMetric"] {
    background: linear-gradient(135deg, #1A1E2E 0%, #232840 100%);
    border: 1px solid #2D3250;
    border-radius: 12px;
    padding: 16px 20px;
    box-shadow: 0 4px 12px rgba(0,0,0,0.3);
}
div[data-testid="stMetric"] label {
    color: #8892B0 !important;
    font-size: 0.85rem !important;
}
div[data-testid="stMetric"] [data-testid="stMetricValue"] {
    font-size: 1.5rem !important;
    font-weight: 700 !important;
}

/* 이익/손실 색상 */
.profit { color: #26a69a !important; }
.loss { color: #ef5350 !important; }

/* 포지션 카드 */
.position-card {
    background: linear-gradient(135deg, #1A1E2E 0%, #232840 100%);
    border: 1px solid #2D3250;
    border-radius: 12px;
    padding: 20px;
    margin: 8px 0;
}
.position-card.long { border-left: 4px solid #26a69a; }
.position-card.short { border-left: 4px solid #ef5350; }

/* 섹션 간격 */
.block-container { padding-top: 1.5rem; }

/* 탭 스타일 */
button[data-baseweb="tab"] {
    font-size: 0.9rem !important;
}

/* 테이블 */
.stDataFrame { border-radius: 8px; overflow: hidden; }

/* Footer */
.footer-text {
    text-align: center;
    color: #555;
    font-size: 0.8rem;
    padding: 12px;
}
</style>
""", unsafe_allow_html=True)


# =============================================
# 데이터 로딩 함수
# =============================================
def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


@st.cache_data(ttl=25)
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


@st.cache_data(ttl=25)
def load_trades() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM trades ORDER BY id DESC", conn)
    conn.close()
    if not df.empty:
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        if "exit_timestamp" in df.columns:
            df["exit_timestamp"] = pd.to_datetime(df["exit_timestamp"], errors="coerce")
    return df


@st.cache_data(ttl=25)
def load_daily_performance() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM daily_performance ORDER BY date DESC", conn)
    conn.close()
    return df


@st.cache_data(ttl=25)
def load_bot_state() -> dict:
    conn = get_connection()
    rows = conn.execute("SELECT key, value, updated_at FROM bot_state").fetchall()
    conn.close()
    return {r["key"]: {"value": r["value"], "updated_at": r["updated_at"]} for r in rows}


def load_open_trade() -> dict | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM trades WHERE status='OPEN' ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def load_log_lines(n: int = 100, level_filter: str = "ALL") -> list[str]:
    """logs/bot.log에서 최근 n줄 읽기"""
    log_path = PROJECT_ROOT / "logs" / "bot.log"
    if not log_path.exists():
        return []
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            lines = f.readlines()
        recent = lines[-n:] if len(lines) > n else lines
        if level_filter != "ALL":
            recent = [l for l in recent if f"[{level_filter}]" in l]
        return recent
    except Exception:
        return []


# =============================================
# 데이터 로딩
# =============================================
if not DB_PATH.exists():
    st.warning("⚠️ data.db 파일이 없습니다. 봇을 먼저 실행해주세요.")
    st.stop()

df_balance = load_balance_snapshots()
df_trades = load_trades()
df_daily = load_daily_performance()
bot_state = load_bot_state()
open_trade = load_open_trade()

# 기본값
has_balance_data = not df_balance.empty
has_trade_data = not df_trades.empty
closed_trades = df_trades[df_trades["status"] == "CLOSED"] if has_trade_data else pd.DataFrame()
has_closed_trades = not closed_trades.empty


# =============================================
# 헤더
# =============================================
st.markdown("## 📈 ETH 자동매매 봇")

# 봇 상태 & 환경
from config import settings
env_label = "🧪 TESTNET" if settings.TESTNET else "🔴 MAINNET"
if settings.PAPER_TRADING:
    env_label = "📝 PAPER"
if settings.DRY_RUN:
    env_label = "👀 DRY_RUN"

# 마지막 활동 시간
last_activity = ""
if bot_state:
    updated_times = [v["updated_at"] for v in bot_state.values() if v.get("updated_at")]
    if updated_times:
        try:
            last_ts = max(pd.to_datetime(t) for t in updated_times)
            now = datetime.now(timezone.utc)
            if last_ts.tzinfo is None:
                last_ts = last_ts.replace(tzinfo=timezone.utc)
            diff = now - last_ts
            mins = int(diff.total_seconds() / 60)
            if mins < 60:
                last_activity = f" · {mins}분 전"
            elif mins < 1440:
                last_activity = f" · {mins // 60}시간 전"
            else:
                last_activity = f" · {mins // 1440}일 전"
        except Exception:
            pass

status_icon = "🟢" if bot_state else "⚪"
st.caption(f"{env_label} | {status_icon} {'운영중' if bot_state else '데이터 없음'}{last_activity} | {settings.SYMBOL} | {settings.LEVERAGE}x")


# =============================================
# 1. 상단 KPI 카드 (6개)
# =============================================
if has_balance_data:
    latest_balance = df_balance.iloc[-1]["balance"]
    first_balance = df_balance.iloc[0]["balance"]
    total_return = (latest_balance - first_balance) / first_balance * 100 if first_balance > 0 else 0

    # 전일 대비 변동
    yesterday_balance = None
    if len(df_balance) > 24:
        yesterday_balance = df_balance.iloc[-25]["balance"]
    delta_balance = latest_balance - yesterday_balance if yesterday_balance else None

    # 오늘 PnL
    today_pnl = 0.0
    if has_closed_trades:
        today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        today_trades = closed_trades[
            closed_trades["exit_timestamp"].dt.strftime("%Y-%m-%d") == today_str
        ] if "exit_timestamp" in closed_trades.columns and closed_trades["exit_timestamp"].notna().any() else pd.DataFrame()
        today_pnl = today_trades["pnl"].sum() if not today_trades.empty else 0.0

    # 승률
    total_closed = len(closed_trades) if has_closed_trades else 0
    total_wins = len(closed_trades[closed_trades["pnl"] > 0]) if has_closed_trades else 0
    win_rate = (total_wins / total_closed * 100) if total_closed > 0 else 0

    # MDD
    peak_balance = df_balance["balance"].max()
    mdd = (peak_balance - latest_balance) / peak_balance * 100 if peak_balance > 0 else 0

    col1, col2, col3, col4, col5, col6 = st.columns(6)
    col1.metric(
        "💰 현재 잔고",
        f"${latest_balance:,.2f}",
        delta=f"${delta_balance:+,.2f}" if delta_balance is not None else None,
    )
    col2.metric("📈 총 수익률", f"{total_return:+.2f}%")
    col3.metric(
        "📊 오늘 PnL",
        f"${today_pnl:+,.2f}",
    )
    col4.metric("🎯 승률", f"{win_rate:.0f}%" if total_closed > 0 else "-")
    col5.metric("📉 MDD", f"{mdd:.1f}%")
    col6.metric("🔢 총 거래", f"{total_closed}건")
else:
    st.info("아직 잔고 데이터가 없습니다. 봇을 실행하면 여기에 표시됩니다.")

st.divider()

# =============================================
# 2. 포지션 현황
# =============================================
st.subheader("📌 현재 포지션")
if open_trade:
    side = open_trade["side"]
    side_class = "long" if side == "LONG" else "short"
    side_emoji = "🟢" if side == "LONG" else "🔴"

    # 미실현 손익 (최신 스냅샷)
    unrealized = df_balance.iloc[-1]["unrealized_pnl"] if has_balance_data else 0
    entry_price = open_trade["entry_price"]
    qty = open_trade["quantity"]
    unrealized_pct = (unrealized / (entry_price * qty / settings.LEVERAGE)) * 100 if entry_price > 0 and qty > 0 else 0

    # 보유 시간
    holding_time = ""
    try:
        entry_ts = pd.to_datetime(open_trade["timestamp"])
        if entry_ts.tzinfo is None:
            entry_ts = entry_ts.replace(tzinfo=timezone.utc)
        diff = datetime.now(timezone.utc) - entry_ts
        hours = int(diff.total_seconds() / 3600)
        minutes = int((diff.total_seconds() % 3600) / 60)
        if hours > 0:
            holding_time = f"{hours}시간 {minutes}분"
        else:
            holding_time = f"{minutes}분"
    except Exception:
        holding_time = "-"

    pcol1, pcol2, pcol3, pcol4, pcol5 = st.columns(5)
    pcol1.metric(f"{side_emoji} 방향", side)
    pcol2.metric("진입가", f"${entry_price:,.2f}")
    pcol3.metric("수량", f"{qty} ETH")
    pcol4.metric(
        "미실현 손익",
        f"${unrealized:+,.2f}",
        delta=f"{unrealized_pct:+.2f}%",
    )
    pcol5.metric("보유 시간", holding_time)

    # SL/TP 시각화 바
    sl = open_trade.get("sl_price", 0)
    tp = open_trade.get("tp_price", 0)
    if sl and tp:
        sl_dist = abs(entry_price - sl) / entry_price * 100
        tp_dist = abs(tp - entry_price) / entry_price * 100
        st.caption(f"🛑 SL: ${sl:,.2f} (-{sl_dist:.2f}%)　|　🎯 TP: ${tp:,.2f} (+{tp_dist:.2f}%)　|　손익비 1:{tp_dist/sl_dist:.1f}" if sl_dist > 0 else "")
else:
    st.info("현재 보유 포지션 없음")

st.divider()


# =============================================
# 3~7. 탭 기반 메인 콘텐츠
# =============================================
tab_equity, tab_analytics, tab_trades, tab_daily, tab_log, tab_settings = st.tabs(
    ["💰 잔고 추이", "📊 성과 분석", "📋 거래 내역", "📅 일별 성과", "📝 로그", "⚙️ 설정"]
)


# === 탭 1: 잔고 추이 ===
with tab_equity:
    if has_balance_data:
        # 기간 필터
        period = st.radio(
            "기간", ["24시간", "7일", "30일", "전체"],
            horizontal=True, label_visibility="collapsed",
        )
        now_utc = datetime.now(timezone.utc)
        period_map = {
            "24시간": pd.Timedelta(hours=24),
            "7일": pd.Timedelta(days=7),
            "30일": pd.Timedelta(days=30),
        }
        if period in period_map:
            cutoff = now_utc - period_map[period]
            df_filtered = df_balance[df_balance["timestamp"] >= cutoff]
        else:
            df_filtered = df_balance

        if df_filtered.empty:
            st.info(f"선택한 기간({period})에 데이터가 없습니다.")
        else:
            # Plotly 이중 차트 (잔고 + 미실현 PnL)
            fig = make_subplots(
                rows=2, cols=1, shared_xaxes=True,
                vertical_spacing=0.06,
                row_heights=[0.7, 0.3],
                subplot_titles=("잔고 (USDT)", "미실현 손익 (USDT)"),
            )

            # 잔고 라인
            fig.add_trace(
                go.Scatter(
                    x=df_filtered["timestamp"], y=df_filtered["balance"],
                    mode="lines", name="잔고",
                    line=dict(color="#4FC3F7", width=2),
                    fill="tozeroy", fillcolor="rgba(79,195,247,0.08)",
                ),
                row=1, col=1,
            )

            # 초기 잔고 기준선
            initial_bal = df_filtered.iloc[0]["balance"]
            fig.add_hline(
                y=initial_bal, line_dash="dash", line_color="#555",
                opacity=0.6, row=1, col=1,
                annotation_text=f"기준: ${initial_bal:.2f}",
                annotation_position="bottom right",
            )

            # 최고/최저 마커
            max_idx = df_filtered["balance"].idxmax()
            min_idx = df_filtered["balance"].idxmin()
            fig.add_trace(
                go.Scatter(
                    x=[df_filtered.loc[max_idx, "timestamp"]],
                    y=[df_filtered.loc[max_idx, "balance"]],
                    mode="markers+text",
                    marker=dict(color="#26a69a", size=10, symbol="star"),
                    text=[f"${df_filtered.loc[max_idx, 'balance']:.2f}"],
                    textposition="top center",
                    textfont=dict(size=10, color="#26a69a"),
                    showlegend=False,
                ),
                row=1, col=1,
            )
            fig.add_trace(
                go.Scatter(
                    x=[df_filtered.loc[min_idx, "timestamp"]],
                    y=[df_filtered.loc[min_idx, "balance"]],
                    mode="markers+text",
                    marker=dict(color="#ef5350", size=10, symbol="star"),
                    text=[f"${df_filtered.loc[min_idx, 'balance']:.2f}"],
                    textposition="bottom center",
                    textfont=dict(size=10, color="#ef5350"),
                    showlegend=False,
                ),
                row=1, col=1,
            )

            # 미실현 손익 바
            colors_unreal = [
                "#26a69a" if v >= 0 else "#ef5350"
                for v in df_filtered["unrealized_pnl"]
            ]
            fig.add_trace(
                go.Bar(
                    x=df_filtered["timestamp"], y=df_filtered["unrealized_pnl"],
                    marker_color=colors_unreal, name="미실현 PnL",
                    opacity=0.7,
                ),
                row=2, col=1,
            )

            fig.update_layout(
                height=550, template="plotly_dark",
                showlegend=False,
                margin=dict(l=0, r=0, t=30, b=0),
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("잔고 데이터가 없습니다.")


# === 탭 2: 성과 분석 ===
with tab_analytics:
    if has_closed_trades and len(closed_trades) > 0:
        # 핵심 통계 카드
        total_pnl = closed_trades["pnl"].sum()
        total_fees = closed_trades["fee"].sum() if "fee" in closed_trades.columns else 0
        avg_pnl = closed_trades["pnl"].mean()
        wins = closed_trades[closed_trades["pnl"] > 0]
        losses = closed_trades[closed_trades["pnl"] <= 0]
        gross_profit = wins["pnl"].sum() if len(wins) > 0 else 0
        gross_loss = abs(losses["pnl"].sum()) if len(losses) > 0 else 0
        profit_factor = gross_profit / gross_loss if gross_loss > 0 else float("inf")
        avg_win = wins["pnl"].mean() if len(wins) > 0 else 0
        avg_loss = losses["pnl"].mean() if len(losses) > 0 else 0
        best_trade = closed_trades["pnl"].max()
        worst_trade = closed_trades["pnl"].min()

        sc1, sc2, sc3, sc4 = st.columns(4)
        sc1.metric("총 PnL", f"${total_pnl:+,.2f}")
        sc2.metric("수익 팩터", f"{profit_factor:.2f}" if profit_factor != float("inf") else "∞")
        sc3.metric("평균 거래 PnL", f"${avg_pnl:+,.2f}")
        sc4.metric("총 수수료", f"${total_fees:,.2f}")

        sc5, sc6, sc7, sc8 = st.columns(4)
        sc5.metric("평균 이익", f"${avg_win:+,.2f}")
        sc6.metric("평균 손실", f"${avg_loss:+,.2f}")
        sc7.metric("최대 수익", f"${best_trade:+,.2f}")
        sc8.metric("최대 손실", f"${worst_trade:+,.2f}")

        st.divider()

        # 차트 2열 배치
        chart_col1, chart_col2 = st.columns(2)

        # 누적 수익 커브
        with chart_col1:
            st.markdown("##### 📈 누적 수익")
            sorted_trades = closed_trades.sort_values("exit_timestamp")
            sorted_trades["cumulative_pnl"] = sorted_trades["pnl"].cumsum()
            fig_cum = go.Figure()
            fig_cum.add_trace(go.Scatter(
                x=sorted_trades["exit_timestamp"],
                y=sorted_trades["cumulative_pnl"],
                mode="lines+markers",
                line=dict(color="#4FC3F7", width=2),
                marker=dict(
                    size=6,
                    color=["#26a69a" if p > 0 else "#ef5350" for p in sorted_trades["pnl"]],
                ),
                fill="tozeroy",
                fillcolor="rgba(79,195,247,0.08)",
            ))
            fig_cum.add_hline(y=0, line_dash="dash", line_color="#555", opacity=0.5)
            fig_cum.update_layout(
                height=320, template="plotly_dark",
                margin=dict(l=0, r=0, t=10, b=0),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                xaxis_title="", yaxis_title="누적 PnL ($)",
            )
            st.plotly_chart(fig_cum, use_container_width=True)

        # 청산 사유 분포
        with chart_col2:
            st.markdown("##### 🏷️ 청산 사유 분포")
            if "exit_reason" in closed_trades.columns:
                reason_counts = closed_trades["exit_reason"].value_counts()
                colors_map = {
                    "SL": "#ef5350", "TP": "#26a69a", "SIGNAL": "#FFA726",
                    "SOFT_STOP": "#AB47BC", "RSI_EXTREME": "#42A5F5",
                    "EXCHANGE_CLOSED": "#78909C",
                }
                fig_reason = go.Figure(data=[go.Pie(
                    labels=reason_counts.index,
                    values=reason_counts.values,
                    marker=dict(colors=[colors_map.get(r, "#888") for r in reason_counts.index]),
                    hole=0.45,
                    textinfo="label+percent",
                    textfont=dict(size=12),
                )])
                fig_reason.update_layout(
                    height=320, template="plotly_dark",
                    margin=dict(l=0, r=0, t=10, b=0),
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                    showlegend=False,
                )
                st.plotly_chart(fig_reason, use_container_width=True)

        chart_col3, chart_col4 = st.columns(2)

        # LONG vs SHORT 비교
        with chart_col3:
            st.markdown("##### ⚔️ LONG vs SHORT 성과")
            side_stats = []
            for side_name in ["LONG", "SHORT"]:
                side_data = closed_trades[closed_trades["side"] == side_name]
                if len(side_data) > 0:
                    side_wins = len(side_data[side_data["pnl"] > 0])
                    side_stats.append({
                        "방향": side_name,
                        "거래 수": len(side_data),
                        "승률": side_wins / len(side_data) * 100,
                        "총 PnL": side_data["pnl"].sum(),
                        "평균 PnL": side_data["pnl"].mean(),
                    })
            if side_stats:
                df_side = pd.DataFrame(side_stats)
                fig_side = go.Figure()
                fig_side.add_trace(go.Bar(
                    x=df_side["방향"], y=df_side["승률"],
                    name="승률 (%)",
                    marker_color=["#26a69a", "#ef5350"],
                    text=df_side["승률"].apply(lambda x: f"{x:.0f}%"),
                    textposition="auto",
                ))
                fig_side.update_layout(
                    height=320, template="plotly_dark",
                    margin=dict(l=0, r=0, t=10, b=0),
                    plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                    yaxis_title="승률 (%)",
                )
                st.plotly_chart(fig_side, use_container_width=True)

                # 세부 테이블
                st.dataframe(
                    df_side.style.format({
                        "승률": "{:.1f}%",
                        "총 PnL": "${:+,.2f}",
                        "평균 PnL": "${:+,.2f}",
                    }),
                    use_container_width=True, hide_index=True,
                )

        # PnL 분포 히스토그램
        with chart_col4:
            st.markdown("##### 📊 거래별 PnL 분포")
            fig_hist = go.Figure()
            fig_hist.add_trace(go.Histogram(
                x=closed_trades["pnl"],
                nbinsx=20,
                marker_color="#4FC3F7",
                opacity=0.8,
            ))
            fig_hist.add_vline(x=0, line_dash="dash", line_color="#ef5350", opacity=0.7)
            fig_hist.update_layout(
                height=320, template="plotly_dark",
                margin=dict(l=0, r=0, t=10, b=0),
                plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
                xaxis_title="PnL ($)", yaxis_title="빈도",
            )
            st.plotly_chart(fig_hist, use_container_width=True)
    else:
        st.info("성과 분석을 위한 청산 거래 데이터가 없습니다.")


# === 탭 3: 거래 내역 ===
with tab_trades:
    if has_trade_data:
        # 필터
        fcol1, fcol2 = st.columns(2)
        with fcol1:
            side_filter = st.selectbox("방향 필터", ["전체", "LONG", "SHORT"], key="side_filter")
        with fcol2:
            reason_options = ["전체"]
            if has_closed_trades and "exit_reason" in closed_trades.columns:
                reason_options += sorted(closed_trades["exit_reason"].dropna().unique().tolist())
            reason_filter = st.selectbox("청산 사유 필터", reason_options, key="reason_filter")

        display_df = closed_trades.copy() if has_closed_trades else pd.DataFrame()

        if not display_df.empty:
            if side_filter != "전체":
                display_df = display_df[display_df["side"] == side_filter]
            if reason_filter != "전체":
                display_df = display_df[display_df["exit_reason"] == reason_filter]

        if not display_df.empty:
            display_cols = ["timestamp", "side", "entry_price", "exit_price", "quantity", "pnl", "fee", "exit_reason"]
            available_cols = [c for c in display_cols if c in display_df.columns]

            st.caption(f"총 {len(display_df)}건")
            st.dataframe(
                display_df[available_cols].style
                .format({
                    "entry_price": "${:,.2f}",
                    "exit_price": "${:,.2f}",
                    "pnl": "${:+,.2f}",
                    "fee": "${:,.2f}",
                }, na_rep="-")
                .applymap(
                    lambda v: "color: #26a69a" if isinstance(v, (int, float)) and v > 0
                    else ("color: #ef5350" if isinstance(v, (int, float)) and v < 0 else ""),
                    subset=["pnl"] if "pnl" in available_cols else [],
                ),
                use_container_width=True, height=500,
            )
        else:
            st.info("필터 조건에 맞는 거래가 없습니다.")

        # 열린 주문 표시
        open_trades = df_trades[df_trades["status"] == "OPEN"] if has_trade_data else pd.DataFrame()
        if not open_trades.empty:
            st.markdown("##### 📌 진행 중인 주문")
            open_cols = ["timestamp", "side", "entry_price", "quantity", "sl_price", "tp_price"]
            available_open = [c for c in open_cols if c in open_trades.columns]
            st.dataframe(open_trades[available_open], use_container_width=True, hide_index=True)
    else:
        st.info("거래 내역이 없습니다.")


# === 탭 4: 일별 성과 ===
with tab_daily:
    if not df_daily.empty:
        df_daily_sorted = df_daily.sort_values("date")

        # PnL 바 + 누적 수익률 라인 오버레이
        fig_daily = make_subplots(specs=[[{"secondary_y": True}]])

        # 일별 PnL 바
        colors_daily = [
            "#26a69a" if v >= 0 else "#ef5350" for v in df_daily_sorted["total_pnl"]
        ]
        fig_daily.add_trace(
            go.Bar(
                x=df_daily_sorted["date"], y=df_daily_sorted["total_pnl"],
                marker_color=colors_daily, name="일별 PnL",
                opacity=0.8,
                hovertemplate="날짜: %{x}<br>PnL: $%{y:+,.2f}<extra></extra>",
            ),
            secondary_y=False,
        )

        # 누적 수익률 라인
        df_daily_sorted["cumulative_pnl"] = df_daily_sorted["total_pnl"].cumsum()
        fig_daily.add_trace(
            go.Scatter(
                x=df_daily_sorted["date"], y=df_daily_sorted["cumulative_pnl"],
                mode="lines+markers", name="누적 PnL",
                line=dict(color="#FFA726", width=2),
                marker=dict(size=5),
            ),
            secondary_y=True,
        )

        fig_daily.update_layout(
            height=400, template="plotly_dark",
            margin=dict(l=0, r=0, t=10, b=0),
            plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        fig_daily.update_yaxes(title_text="일별 PnL ($)", secondary_y=False)
        fig_daily.update_yaxes(title_text="누적 PnL ($)", secondary_y=True)
        st.plotly_chart(fig_daily, use_container_width=True)

        # 테이블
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


# === 탭 5: 로그 ===
with tab_log:
    log_col1, log_col2 = st.columns([1, 4])
    with log_col1:
        level = st.selectbox("로그 레벨", ["ALL", "ERROR", "WARNING", "INFO"], key="log_level")
        line_count = st.selectbox("표시 줄 수", [50, 100, 200, 500], index=1, key="log_lines")

    log_lines = load_log_lines(n=line_count, level_filter=level)
    if log_lines:
        log_text = "".join(log_lines)
        st.code(log_text, language="log", line_numbers=True)
    else:
        st.info("로그 파일이 없거나 비어있습니다. (logs/bot.log)")


# === 탭 6: 설정 ===
with tab_settings:
    scol1, scol2, scol3 = st.columns(3)

    with scol1:
        st.markdown("##### 📐 지표 파라미터")
        st.markdown(f"""
| 항목 | 값 |
|------|-----|
| EMA (fast/slow/trend) | `{settings.EMA_FAST}` / `{settings.EMA_SLOW}` / `{settings.EMA_TREND}` |
| RSI 기간 | `{settings.RSI_PERIOD}` |
| ATR 기간 | `{settings.ATR_PERIOD}` |
| ADX 기간 / 임계값 | `{settings.ADX_PERIOD}` / `{settings.ADX_MIN}` |
| Volume SMA 기간 | `{settings.VOLUME_SMA_PERIOD}` |
""")

    with scol2:
        st.markdown("##### 🎯 진입 / 청산")
        st.markdown(f"""
| 항목 | 값 |
|------|-----|
| 최소 진입 점수 | LONG `{settings.SIGNAL_SCORE_LONG_MIN}` / SHORT `{settings.SIGNAL_SCORE_SHORT_MIN}` |
| RSI 밴드 | `{settings.RSI_LOWER}` ~ `{settings.RSI_UPPER}` |
| RSI 청산 | LONG >`{settings.RSI_EXIT_LONG}` / SHORT <`{settings.RSI_EXIT_SHORT}` |
| SL 배수 | ATR × `{settings.ATR_SL_MULTIPLIER}` |
| TP 배수 | ATR × `{settings.ATR_TP_MULTIPLIER}` |
| Limit 오프셋 | `{settings.LIMIT_OFFSET_PCT * 100:.2f}%` |
| 미체결 취소 | `{settings.UNFILLED_CANCEL_BARS}`봉 |
""")

    with scol3:
        st.markdown("##### 🛡️ 리스크 관리")
        st.markdown(f"""
| 항목 | 값 |
|------|-----|
| 1회 리스크 | `{settings.RISK_PER_TRADE * 100:.0f}%` |
| 일일 손실 한도 | `{settings.MAX_DAILY_LOSS * 100:.0f}%` |
| 연속 손실 한도 | `{settings.MAX_CONSECUTIVE_LOSSES}`회 |
| 최대 드로다운 | `{settings.MAX_DRAWDOWN * 100:.0f}%` |
| 레버리지 | `{settings.LEVERAGE}x` |
| 최대 동시 포지션 | `{settings.MAX_POSITIONS}` |
| Maker 수수료 | `{settings.FEE_MAKER * 100:.3f}%` |
| Taker 수수료 | `{settings.FEE_TAKER * 100:.4f}%` |
""")

    # 모드 상태
    st.divider()
    mode_col1, mode_col2, mode_col3, mode_col4 = st.columns(4)
    mode_col1.metric("네트워크", "테스트넷" if settings.TESTNET else "⚠️ 메인넷")
    mode_col2.metric("Paper 모드", "✅ ON" if settings.PAPER_TRADING else "OFF")
    mode_col3.metric("DRY_RUN", "✅ ON" if settings.DRY_RUN else "OFF")
    mode_col4.metric("CHOP_LOCK", "✅ ON" if settings.CHOP_LOCK_ENABLED else "OFF")


# =============================================
# Footer
# =============================================
st.markdown("---")
now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
st.markdown(
    f'<div class="footer-text">마지막 업데이트: {now_str} · 30초마다 자동 새로고침</div>',
    unsafe_allow_html=True,
)

# 자동 새로고침 (meta refresh)
import streamlit.components.v1 as components
components.html(
    '<meta http-equiv="refresh" content="30">',
    height=0,
)
