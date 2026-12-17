"""Streamlit dashboard: each turnover snapshot as a percentage of the previous trading day's full-day total.

Reads the eq_tov_cmp table written by eq_tov_cmp.py (built from mintov_eq and tov_eq).
Every chart shows today's snapshots as % of yesterday's END-OF-DAY figure; the dashed 100% line is
yesterday's full-day total.
Run:  streamlit run eq_tov_cmp_dashboard.py
"""
import altair as alt
import pandas as pd
import streamlit as st

import pgstore  # PostgreSQL 'marketdata' tables

TABLE = "eq_tov_cmp"
SETTLE_MIN = 30   # the average-trade line is unstable right after the open; zoom on the data after this

st.set_page_config(page_title="Turnover vs yesterday's full day", layout="wide")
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
    return df


def pct_chart(df, col, title, zoom=False, height=280):
    """One line: the snapshot as % of yesterday's full day, with a dashed 100% line (= yesterday's total)."""
    d = df[["DateTime", col]].dropna().rename(columns={col: "value"})
    if d.empty:
        st.caption(f"{title}: no data for this selection.")
        return
    scale = alt.Scale()
    if zoom:   # fit the axis to the data after the first SETTLE_MIN minutes and clip the opening spike
        late = d[d["DateTime"] >= d["DateTime"].min() + pd.Timedelta(minutes=SETTLE_MIN)]
        base = late if len(late) >= 5 else d
        lo, hi = float(min(base["value"].min(), 100)), float(max(base["value"].max(), 100))
        pad = (hi - lo) * 0.10 or 1
        scale = alt.Scale(domain=[lo - pad, hi + pad], zero=False, nice=False)
    line = (alt.Chart(d).mark_line(clip=True, point=alt.OverlayMarkDef(size=14))
            .encode(x=alt.X("DateTime:T", title=None, axis=alt.Axis(format="%H:%M")),
                    y=alt.Y("value:Q", title="% of yesterday's full day", scale=scale),
                    tooltip=[alt.Tooltip("DateTime:T", title="Time", format="%H:%M"),
                             alt.Tooltip("value:Q", title="% of yesterday", format=".2f")]))
    rule = alt.Chart(pd.DataFrame({"y": [100]})).mark_rule(strokeDash=[6, 4], color="gray").encode(y="y:Q")
    label = alt.Chart(pd.DataFrame({"y": [100], "t": ["yesterday's full day = 100%"]})).mark_text(
        align="left", dx=4, dy=-6, color="gray").encode(y="y:Q", text="t:N")
    st.markdown(f"#### {title}")
    st.altair_chart(alt.layer(line, rule, label).properties(height=height).interactive(),
                    use_container_width=True)


# -----------------------------
# Sidebar
# -----------------------------
st.title("📊 Turnover vs yesterday's full day")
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
st.caption(f"{instrument} · {day} · compared with the full day of {prev} · latest snapshot {last['time']} "
           f"(market time {str(last['mkttimestamp'])[-8:]}) · {len(df)} snapshots shown")

# -----------------------------
# Headline numbers: latest snapshot as % of yesterday's full day
# -----------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Value", f"{last['value_pct_eod']:.1f}%", f"₹{last['value_lac'] / 100:,.0f} cr so far", delta_color="off")
c2.metric("Volume", f"{last['volume_pct_eod']:.1f}%", f"{last['volume_lac'] / 100:,.1f} cr shares so far", delta_color="off")
c3.metric("Trades", f"{last['trades_pct_eod']:.1f}%", f"{last['trades'] / 1e7:,.2f} cr so far", delta_color="off")
c4.metric("Average trade", f"{last['avgtrade_pct_eod']:.1f}%", f"₹{last['avgtrade']:,.0f}", delta_color="off")
st.caption(f"{prev} full day: value ₹{last['prev_value_eod'] / 100:,.0f} cr · "
           f"volume {last['prev_volume_eod'] / 100:,.1f} cr shares · "
           f"trades {last['prev_trades_eod'] / 1e7:,.2f} cr · average trade ₹{last['prev_avgtrade_eod']:,.0f}. "
           "Today's figures are partial until the close.")

# -----------------------------
# Charts: each snapshot as % of yesterday's end-of-day value
# -----------------------------
left, right = st.columns(2)
with left:
    pct_chart(df, "value_pct_eod", "Value (₹) as % of yesterday's full day")
    pct_chart(df, "trades_pct_eod", "Number of trades as % of yesterday's full day")
with right:
    pct_chart(df, "volume_pct_eod", "Volume (shares) as % of yesterday's full day")
    pct_chart(df, "avgtrade_pct_eod", "Average trade size as % of yesterday's full-day average", zoom=True)

# -----------------------------
# Data
# -----------------------------
with st.expander("Data table"):
    cols = ["time", "value_lac", "prev_value_eod", "value_pct_eod", "volume_lac", "prev_volume_eod",
            "volume_pct_eod", "trades", "prev_trades_eod", "trades_pct_eod", "avgtrade", "prev_avgtrade_eod",
            "avgtrade_pct_eod"]
    st.dataframe(df[[c for c in cols if c in df.columns]].sort_values("time", ascending=False),
                 use_container_width=True)
