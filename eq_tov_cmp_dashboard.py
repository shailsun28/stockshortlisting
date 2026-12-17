"""Streamlit dashboard: today's market turnover vs the previous trading day.

Reads the eq_tov_cmp table written by eq_tov_cmp.py (itself built from mintov_eq and tov_eq).
Run:  streamlit run eq_tov_cmp_dashboard.py
"""
import altair as alt
import pandas as pd
import streamlit as st

import pgstore  # PostgreSQL 'marketdata' tables

TABLE = "eq_tov_cmp"
SETTLE_MIN = 30   # running averages are unstable right after the open; zoom on the data after this

st.set_page_config(page_title="Turnover vs previous day", layout="wide")
try:  # refresh every 60 seconds when the add-on is installed
    from streamlit_autorefresh import st_autorefresh
    st_autorefresh(interval=60000, limit=None, key="refresh")
except ImportError:
    pass


@st.cache_data(ttl=30)
def load_options():
    dates = pgstore.read(TABLE, f"SELECT DISTINCT date FROM {TABLE} ORDER BY date DESC")
    instruments = pgstore.read(TABLE, f"SELECT DISTINCT instrument FROM {TABLE}")
    return dates.iloc[:, 0].tolist(), instruments.iloc[:, 0].tolist()


@st.cache_data(ttl=30)
def load_data(day, instrument):
    df = pgstore.read(TABLE, f"SELECT * FROM {TABLE} WHERE date = :d AND instrument = :i ORDER BY time",
                      d=day, i=instrument)
    df.columns = [c.lower() for c in df.columns]     # pgstore renames some columns to its own spellings
    df["DateTime"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y-%m-%d %H:%M", errors="coerce")
    df["trades_cr"] = df["trades"] / 1e7
    df["prev_trades_same_cr"] = df["prev_trades_same"] / 1e7
    df["prev_trades_eod_cr"] = df["prev_trades_eod"] / 1e7
    return df


# -----------------------------
# Chart helper
# -----------------------------
def line_chart(df, series, title, ref=None, ref_label=None, zoom=False, settle=False, height=260):
    """series: {legend label: column}. ref: optional constant drawn as a dashed rule.
    zoom: y-axis fits the data instead of starting at 0. settle: fit to the data after SETTLE_MIN."""
    cols = {label: col for label, col in series.items() if col in df.columns and df[col].notna().any()}
    if not cols:
        st.caption(f"{title}: no data for this selection.")
        return
    long = df.melt(id_vars="DateTime", value_vars=list(cols.values()), var_name="col", value_name="value").dropna()
    long["Series"] = long["col"].map({c: label for label, c in cols.items()})

    scale = alt.Scale()
    if zoom:
        base = long
        if settle:
            cutoff = long["DateTime"].min() + pd.Timedelta(minutes=SETTLE_MIN)
            late = long[long["DateTime"] >= cutoff]
            base = late if len(late) >= 5 else long
        lo, hi = float(base["value"].min()), float(base["value"].max())
        if ref is not None and not settle:
            lo, hi = min(lo, ref), max(hi, ref)
        pad = (hi - lo) * 0.10 or abs(hi) * 0.001
        scale = alt.Scale(domain=[lo - pad, hi + pad], zero=False, nice=False)

    chart = (alt.Chart(long)
             .mark_line(clip=True)
             .encode(x=alt.X("DateTime:T", title=None, axis=alt.Axis(format="%H:%M")),
                     y=alt.Y("value:Q", title=None, scale=scale),
                     color=alt.Color("Series:N", title=None, legend=alt.Legend(orient="top")),
                     tooltip=[alt.Tooltip("Series:N"), alt.Tooltip("value:Q", format=",.2f"),
                              alt.Tooltip("DateTime:T", title="Time", format="%H:%M")]))
    layers = [chart]
    if ref is not None:
        rule = alt.Chart(pd.DataFrame({"y": [ref]})).mark_rule(strokeDash=[6, 4], color="gray").encode(y="y:Q")
        layers.append(rule)
        if ref_label:
            text = alt.Chart(pd.DataFrame({"y": [ref], "t": [ref_label]})).mark_text(
                align="left", dx=4, dy=-6, color="gray").encode(y="y:Q", text="t:N")
            layers.append(text)
    st.markdown(f"#### {title}")
    st.altair_chart(alt.layer(*layers).properties(height=height).interactive(), use_container_width=True)


# -----------------------------
# Sidebar
# -----------------------------
st.title("📊 Turnover vs previous trading day")
try:
    dates, instruments = load_options()
except Exception:
    dates, instruments = [], []
if not dates:
    st.info(f"No data in {TABLE} yet. Run eq_tov_cmp.py (it reads mintov_eq and tov_eq).")
    st.stop()

instruments = sorted(instruments, key=lambda i: (i != "Equity", i))
instrument = st.sidebar.selectbox("Instrument", instruments, index=0)
day = st.sidebar.selectbox("Date", dates, index=0)
start = st.sidebar.text_input("Show from (HH:MM)", "09:20")
if st.sidebar.button("🔄 Refresh now"):
    load_options.clear()
    load_data.clear()
    st.rerun()

df = load_data(day, instrument)
if df.empty:
    st.info("No rows for this selection.")
    st.stop()
df = df[df["time"] >= start].reset_index(drop=True)
if df.empty:
    st.info(f"No snapshots at or after {start}.")
    st.stop()

prev = df["prev_date"].iloc[-1]
last = df.iloc[-1]
st.caption(f"{instrument} · {day} vs {prev} · latest snapshot {last['time']} "
           f"(market time {str(last['mkttimestamp'])[-8:]}) · {len(df)} snapshots shown")

# -----------------------------
# Headline numbers
# -----------------------------
def delta(v):
    return None if pd.isna(v) else f"{v - 100:+.1f}% vs {prev} same time"

c1, c2, c3, c4 = st.columns(4)
c1.metric("Value, % of previous full day", f"{last['value_pct_eod']:.1f}%", delta(last["value_pct_same"]))
c2.metric("Volume, % of previous full day", f"{last['volume_pct_eod']:.1f}%", delta(last["volume_pct_same"]))
c3.metric("Trades, % of previous full day", f"{last['trades_pct_eod']:.1f}%", delta(last["trades_pct_same"]))
c4.metric("Average trade (₹)", f"{last['avgtrade']:,.0f}", delta(last["avgtrade_pct_same"]))
st.caption("The delta under each number compares with the previous day at the same clock time. "
           "Today's totals are partial until the close.")

# -----------------------------
# Charts
# -----------------------------
line_chart(df, {"Value": "value_pct_eod", "Volume": "volume_pct_eod", "Trades": "trades_pct_eod"},
           f"Today as % of {prev} full-day total")

line_chart(df, {"Value": "value_pct_same", "Volume": "volume_pct_same", "Trades": "trades_pct_same"},
           f"Today vs {prev} at the same clock time (100% = same pace)",
           ref=100, ref_label="same pace", zoom=True)

prev_avg = df["prev_avgtrade_eod"].dropna()
line_chart(df, {"Today": "avgtrade", f"{prev} same time": "prev_avgtrade_same"},
           "Average trade size (₹)",
           ref=float(prev_avg.iloc[-1]) if len(prev_avg) else None, ref_label=f"{prev} full day",
           zoom=True, settle=True)

prev_trd = df["prev_trades_eod_cr"].dropna()
line_chart(df, {"Today": "trades_cr", f"{prev} same time": "prev_trades_same_cr"},
           "Number of trades (crore, cumulative)",
           ref=float(prev_trd.iloc[-1]) if len(prev_trd) else None, ref_label=f"{prev} full day")

# -----------------------------
# Data
# -----------------------------
with st.expander("Data table"):
    st.dataframe(df.drop(columns=["DateTime", "trades_cr", "prev_trades_same_cr", "prev_trades_eod_cr"],
                         errors="ignore").sort_values("time", ascending=False), use_container_width=True)
