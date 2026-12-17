"""Streamlit dashboard: each turnover snapshot as a percentage of the previous trading day's full-day total.

Market (left sidebar):
  Equity - eq_tov_cmp  (written by eq_tov_cmp.py,  from mintov_eq     and tov_eq)
  FNO    - fno_tov_cmp (written by fno_tov_cmp.py, from mintov_eq_drv and tov_eq_drv)
Every chart shows today's snapshots as % of yesterday's END-OF-DAY figure; the dashed 100% line is
yesterday's full-day total.
Run:  streamlit run eq_tov_cmp_dashboard.py
"""
import altair as alt
import pandas as pd
import streamlit as st

import pgstore  # PostgreSQL 'marketdata' tables

SETTLE_MIN = 30   # level-type lines are unstable right after the open; zoom on the data after this

st.set_page_config(page_title="Turnover vs yesterday's full day", layout="wide")
try:  # refresh every 60 seconds when the add-on is installed
    from streamlit_autorefresh import st_autorefresh
    st_autorefresh(interval=60000, limit=None, key="refresh")
except ImportError:
    pass


# -----------------------------
# What each market shows: (label, % column, today column, yesterday column, formatter, zoom y-axis?)
# -----------------------------
def rupees(v): return f"₹{v:,.0f}"
def lac_to_cr(v): return f"₹{v / 100:,.0f} cr"
def rupees_to_cr(v): return f"₹{v / 1e7:,.0f} cr"
def cr_shares(v): return f"{v / 100:,.1f} cr shares"
def lakh(v): return f"{v:,.2f} lakh"
def crore(v): return f"{v / 1e7:,.2f} cr"
def plain(v): return f"{v:,.0f}"

MARKETS = {
    "Equity": {
        "table": "eq_tov_cmp",
        "order": ["Equity", "ETF", "Others", "SME", "Total"],
        "measures": [
            ("Value", "value_pct_eod", "value_lac", "prev_value_eod", lac_to_cr, False),
            ("Volume", "volume_pct_eod", "volume_lac", "prev_volume_eod", cr_shares, False),
            ("Trades", "trades_pct_eod", "trades", "prev_trades_eod", crore, False),
            ("Average trade", "avgtrade_pct_eod", "avgtrade", "prev_avgtrade_eod", rupees, True),
        ],
    },
    "FNO": {
        "table": "fno_tov_cmp",
        "order": ["Index Futures", "Index Options"],
        "measures": [
            ("Value", "value_pct_eod", "value_lac", "prev_value_eod", lac_to_cr, False),
            ("Volume", "volume_pct_eod", "volume_lac", "prev_volume_eod", lakh, False),
            ("Premium turnover", "premium_pct_eod", "premiumturnover", "prev_premium_eod", rupees_to_cr, False),
            ("OI value", "oivalue_pct_eod", "oivalue", "prev_oivalue_eod", plain, True),
            ("Average trade", "avgtrade_pct_eod", "avgtrade", "prev_avgtrade_eod", rupees, True),
        ],
    },
}


@st.cache_data(ttl=30)
def load_options(table):
    dates = pgstore.read(table, f"SELECT DISTINCT date FROM {table} ORDER BY date DESC")
    instruments = pgstore.read(table, f"SELECT DISTINCT instrument FROM {table}")
    return dates.iloc[:, 0].tolist(), instruments.iloc[:, 0].tolist()


@st.cache_data(ttl=30)
def load_data(table, day, instrument):
    df = pgstore.read(table, f"SELECT * FROM {table} WHERE date = :d AND instrument = :i ORDER BY time",
                      d=day, i=instrument)
    df.columns = [c.lower() for c in df.columns]     # pgstore renames some columns to its own spellings
    df["DateTime"] = pd.to_datetime(df["date"] + " " + df["time"], format="%Y-%m-%d %H:%M", errors="coerce")
    return df


def pct_chart(df, col, title, zoom=False, height=280):
    """One line: the snapshot as % of yesterday's full day, with a dashed 100% line (= yesterday's total)."""
    if col not in df.columns:
        st.caption(f"{title}: no data for this selection.")
        return
    d = df[["DateTime", col]].dropna().rename(columns={col: "value"})
    if d.empty:
        st.caption(f"{title}: no data for this selection (the source value is 0 or missing).")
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
market = st.sidebar.selectbox("Market", list(MARKETS), index=0)
cfg = MARKETS[market]
table, measures = cfg["table"], cfg["measures"]

try:
    dates, instruments = load_options(table)
except Exception:
    dates, instruments = [], []
if not dates:
    st.info(f"No data in {table} yet. It is filled by "
            f"{'eq_tov_cmp.py' if market == 'Equity' else 'fno_tov_cmp.py'} every 2 minutes during market hours.")
    st.stop()

order = {name: i for i, name in enumerate(cfg["order"])}
instruments = sorted(instruments, key=lambda i: (order.get(i, 99), i))
instrument = st.sidebar.selectbox("Instrument", instruments, index=0)
day = st.sidebar.selectbox("Date", dates, index=0)
start = st.sidebar.text_input("Show from (HH:MM)", "09:20")
if st.sidebar.button("🔄 Refresh now"):
    load_options.clear()
    load_data.clear()
    st.rerun()

df = load_data(table, day, instrument)
if df.empty:
    st.info("No rows for this selection.")
    st.stop()
df = df[df["time"] >= start].reset_index(drop=True)
if df.empty:
    st.info(f"No snapshots at or after {start}.")
    st.stop()

prev = df["prev_date"].iloc[-1]
last = df.iloc[-1]
st.caption(f"{market} · {instrument} · {day} · compared with the full day of {prev} · latest snapshot "
           f"{last['time']} (market time {str(last['mkttimestamp'])[-8:]}) · {len(df)} snapshots shown")

# -----------------------------
# Headline numbers: latest snapshot as % of yesterday's full day
# -----------------------------
def pct_text(v):
    return "n/a" if pd.isna(v) else f"{v:.1f}%"

cards = st.columns(len(measures))
for box, (label, pct_col, today_col, prev_col, fmt, _) in zip(cards, measures):
    today_v = last.get(today_col)
    box.metric(label, pct_text(last.get(pct_col)),
               None if pd.isna(today_v) else f"{fmt(today_v)} so far", delta_color="off")
prev_bits = [f"{label} {fmt(last[prev_col])}" for label, _, _, prev_col, fmt, _ in measures
             if prev_col in df.columns and pd.notna(last[prev_col])]
st.caption(f"{prev} full day: " + " · ".join(prev_bits) + ". Today's figures are partial until the close.")

# -----------------------------
# Charts: each snapshot as % of yesterday's end-of-day value
# -----------------------------
left, right = st.columns(2)
for i, (label, pct_col, _, _, _, zoom) in enumerate(measures):
    with (left if i % 2 == 0 else right):
        pct_chart(df, pct_col, f"{label} as % of yesterday's full day", zoom=zoom)

# -----------------------------
# Data
# -----------------------------
with st.expander("Data table"):
    cols = ["time"] + [c for _, pct_col, today_col, prev_col, _, _ in measures for c in (today_col, prev_col, pct_col)]
    st.dataframe(df[[c for c in cols if c in df.columns]].sort_values("time", ascending=False),
                 use_container_width=True)
