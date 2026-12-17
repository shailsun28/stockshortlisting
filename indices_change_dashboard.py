import pandas as pd
import streamlit as st
import pgstore  # PostgreSQL 'marketdata' tables
from datetime import date
import altair as alt
import numpy as np
import os
import streamlit as st
from streamlit_autorefresh import st_autorefresh

# Refresh every 60 seconds (60000 ms)
#st_autorefresh(interval=60000, key="refresh")
# Refresh every 60 seconds (60000 ms)
#st_autorefresh = st.experimental_autorefresh(interval=60000, limit=None, key="refresh")

# Refresh every 60 seconds (60000 ms)
st_autorefresh = st_autorefresh(interval=60000, limit=None, key="refresh")

# -----------------------------
# Config
# -----------------------------
from config import BASE_DIR_db  # machine-specific paths, see config.py
TODAY = date.today()

# -----------------------------
# Utility Functions
# -----------------------------
def safe_numeric(df, cols):
    for col in cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df

def diffprocess(df):
    df = safe_numeric(df.copy(), ['Tval','Tvol','noOfTrades','noOfOrders']) 
    df.fillna(0, inplace=True)

    if 'Tval' in df.columns:
        # Current row - next row
        df['Valchg'] = (df['Tval'] - df['Tval'].shift(-1)).round(2)
        df['Valchg%'] = ((df['Tval'] - df['Tval'].shift(-1)) * 100 / df['Tval'].shift(-1).replace(0, np.nan)).round(2)

    if 'Tvol' in df.columns:
        df['Volchg'] = (df['Tvol'] - df['Tvol'].shift(-1)).round(2)
        df['Volchg%'] = ((df['Tvol'] - df['Tvol'].shift(-1)) * 100 / df['Tvol'].shift(-1).replace(0, np.nan)).round(2)

    if {'Valchg','Volchg'}.issubset(df.columns):
        df['Chgavg'] = (df['Valchg'] * 100 / df['Volchg']).round(2)
        df['Tavgchg%'] = ((df['Chgavg'] - df['Chgavg'].shift(-1)) * 100 / df['Chgavg'].shift(-1).replace(0, np.nan)).round(2)

    if 'noOfOrders' in df.columns:
        df['Orderchg_lac'] = ((df['noOfOrders'] - df['noOfOrders'].shift(-1)) / 100000).round(3)
        df['Orderchg%'] = ((df['noOfOrders'] - df['noOfOrders'].shift(-1)) * 100 / df['noOfOrders'].shift(-1).replace(0, np.nan)).round(2)

    if 'noOfTrades' in df.columns:
        df['Trdnochg'] = (df['noOfTrades'] - df['noOfTrades'].shift(-1)).round(2)
        df['Trdnochg%'] = ((df['noOfTrades'] - df['noOfTrades'].shift(-1)) * 100 / df['noOfTrades'].shift(-1).replace(0, np.nan)).round(2)

    if {'Valchg%','Volchg%'}.issubset(df.columns):
        df['Var%'] = (df['Valchg%'] - df['Volchg%']).round(2)

    if {'Tval','Tvol'}.issubset(df.columns):
        df['Totavg'] = (df['Tval'] * 100 / df['Tvol']).round(2)

    # Forward fill for continuity (optional)
    df = df.fillna(method="ffill")
    return df

def valuechange(df):
    """Per-minute changes for one index and one day; expects rows ordered newest first."""
    df = df.rename(columns={
        'index': 'symbol', 'percChange': 'pchg', 'last': 'LTP', 'high': 'High', 'low': 'Low',
        'advance_symbol': 'Adv', 'decline_symbol': 'Dec',
        'value': 'Tval', 'volume': 'Tvol',   # already in Rs crore and lakh shares
    })

    # Convert numeric columns
    df = safe_numeric(df, ['Tval', 'Tvol', 'High', 'Low', 'LTP', 'previousClose',
                           'pchg', 'Adv', 'Dec', 'total_symbol'])
    df['chg'] = (df['LTP'] - df['previousClose']).round(2)
    df['Unchg'] = df['total_symbol'] - df['Adv'] - df['Dec']

    # Changes (current row - next row, so last row is NaN)
    df['Valchg'] = (df['Tval'] - df['Tval'].shift(-1)).round(3)
    df['Volchg'] = (df['Tvol'] - df['Tvol'].shift(-1)).round(3)

    # Percent changes (relative to next row, so last row is NaN)
    df['Valchg%'] = (df['Valchg'] * 100 / df['Tval'].shift(-1).replace(0, np.nan)).round(3)
    df['Volchg%'] = (df['Volchg'] * 100 / df['Tvol'].shift(-1).replace(0, np.nan)).round(3)

    # Other derived metrics
    df['Chgavg'] = (df['Valchg'] * 100 / df['Volchg'].replace(0, np.nan)).round(3)
    df['Tavgchg%'] = ((df['Chgavg'] - df['Chgavg'].shift(-1)) * 100 / df['Chgavg'].shift(-1).replace(0, np.nan)).round(3)
    df['Var%'] = (df['Valchg%'] - df['Volchg%']).round(3)
    df['rto%'] = (df['Valchg%'] / df['Volchg%'].replace(0, np.nan)).round(3)
    df['Totavg'] = (df['Tval'] * 100 / df['Tvol'].replace(0, np.nan)).round(3)
    df['Prng'] = (df['High'] - df['Low']).round(2)

    # Leave NaNs as-is so charts skip them (avoids misleading zeros)

    keep = [
        'symbol','Date','Time','runtime','pchg','Valchg','Volchg','Valchg%','Volchg%',
        'Var%','High','Low','LTP','chg','Adv','Dec','Unchg',
        'Tvol','Tval','Chgavg','Tavgchg%','rto%','Totavg','Prng'
    ]
    return df[[c for c in keep if c in df.columns]]

def load_sql(table, query):
    return pgstore.read(table, query)

def parse_time(df, fmt):
    if 'Time' in df.columns and 'Date' in df.columns:
        df['DateTime'] = pd.to_datetime(
            df['Date'].astype(str) + ' ' + df['Time'].astype(str),
            format=f"%Y-%m-%d {fmt}", errors="coerce"
        )
        #df.sort_values(by='DateTime', inplace=True)
        df.sort_values(by='DateTime', ascending=False, inplace=True)
        df.reset_index(drop=True, inplace=True)
    return df

# -----------------------------
# Chart Helpers
# -----------------------------
# Columns that are cumulative / level values: zoom the y-axis instead of starting at 0.
# Totavg is a running average (Tval/Tvol), so it is unstable right after the open and then barely
# moves; the range is therefore chosen from the data AFTER the first SETTLE_MIN minutes and the
# opening spike is clipped at the edge of the chart.
ZOOM_COLS = {"Totavg", "LTP", "Chgavg"}
SETTLE_MIN = 30

def y_scale(day_df, column):
    """Zoomed y-axis for level-type columns, Altair default for change-type columns."""
    if column not in ZOOM_COLS:
        return alt.Scale()
    s = day_df[column].dropna()
    if "DateTime" in day_df.columns and len(s) > 1:
        t0 = day_df["DateTime"].min()
        settled = day_df.loc[day_df["DateTime"] >= t0 + pd.Timedelta(minutes=SETTLE_MIN), column].dropna()
        if len(settled) >= 5:
            s = settled
    if len(s) < 2:
        return alt.Scale()
    lo, hi = float(s.min()), float(s.max())
    pad = (hi - lo) * 0.15 or abs(hi) * 0.001   # 15% margin; fallback when the line is flat
    return alt.Scale(domain=[lo - pad, hi + pad], zero=False, nice=False)

def plot_column_last_n_days(df, column, label, color="blue", fmt="%H:%M:%S", n=1):    
    if "Date" not in df.columns or column not in df.columns:
        return
    for d in sorted(df["Date"].unique())[-n:]:
        day_df = df[df["Date"] == d].copy()
        day_df = parse_time(day_df, fmt)

        # Convert to numeric just in case
        day_df[column] = pd.to_numeric(day_df[column], errors="coerce")

        # Ignore extreme negatives: keep only values above a threshold
        # e.g. drop anything below the 1st percentile
        q_low = day_df[column].quantile(0.01)
        day_df = day_df[day_df[column] >= q_low]

        st.markdown(f"#### {label} - {column} ({d})")
        chart = (
            alt.Chart(day_df)
            .mark_line(point=True, clip=True)   # clip=True: points outside the zoomed range are cut off
            .encode(
                x="DateTime:T",
                y=alt.Y(f"{column}:Q", scale=y_scale(day_df, column)),  # zoomed for level columns
                color=alt.value(color),
                tooltip=[
                    alt.Tooltip(f"{column}:Q", title="Value"),
                    alt.Tooltip("DateTime:T", title="Time", format="%H:%M:%S")
                    #alt.Tooltip("Time:T", title="Time")   # show only time
                    ]
            )
            .properties(width=800, height=200)
            .interactive()   # scroll to zoom, drag to pan
        )
        st.altair_chart(chart, use_container_width=True)

def plot_adv_dec(df, label):
    if {"Adv","Dec"}.issubset(df.columns):
        base = alt.Chart(df).encode(x="DateTime:T")
        adv_line = base.mark_line(color="green").encode(y="Adv:Q")
        dec_line = base.mark_line(color="red").encode(y="Dec:Q")
        chart = alt.layer(adv_line, dec_line).properties(
            width=800, height=200, title=f"{label} - Advance vs Decline"
        )
        st.altair_chart(chart, use_container_width=True)
def plot_adv_dec_last_n_days(df, label, fmt="%H:%M:%S", n=1):
    if {"Adv","Dec"}.issubset(df.columns):
        for d in sorted(df["Date"].unique())[-n:]:
            day_df = df[df["Date"] == d].copy()
            day_df = parse_time(day_df, fmt)
            day_df["Adv"] = pd.to_numeric(day_df["Adv"], errors="coerce")
            day_df["Dec"] = pd.to_numeric(day_df["Dec"], errors="coerce")

            st.markdown(f"#### {label} - Advance vs Decline ({d})")
            plot_adv_dec(day_df, label)


# Sidebar selectors slidebar
num_days = st.sidebar.slider("Number of days to show", min_value=1, max_value=90, value=1)

# -----------------------------
# Load Index Snapshots (written by sectorindices_livedata.py)
# -----------------------------

idx_all = parse_time(
    load_sql(
        'indices_adv',
        f"""
        SELECT *
        FROM indices_adv
        WHERE Date IN (
            SELECT DISTINCT Date FROM indices_adv ORDER BY Date DESC LIMIT {num_days}
        )
        """),
    "%H:%M"
)

# Changes are worked out within each day, because value and volume restart every morning
index_dataframes = {
    name: pd.concat(
        [valuechange(day) for _, day in group.groupby('Date', sort=False)],
        ignore_index=True)
    for name, group in idx_all.groupby('index', sort=False)
}

# -----------------------------
# Load Turnover Tables
# -----------------------------
tables = {
    'cm_total': ['Date','Time','pchg','Valchg','Volchg','Chgavg','Var%','Adv','Dec','Tavgchg%',
                 'Trdnochg','Orderchg_lac','averageTrade','Valchg%','Volchg%','Orderchg%','Trdnochg%','Totavg'],
    'fno_total': ['Date','Time','Valchg','Volchg','Chgavg','Var%','Adv','Dec','Tavgchg%',
                  'oival_lac','Trdnochg','Orderchg_lac','averageTrade','Ttrd','Unchg',
                  'Valchg%','Volchg%','Orderchg%','Trdnochg%','Totavg'],
    'grand_total': ['Date','Time','Valchg','Volchg','Chgavg','Var%','Adv','Dec','Tavgchg%',
                    'oival_lac','Trdnochg','averageTrade','noOfOrders','Ttrd','Unchg',
                    'Valchg%','Volchg%','Orderchg_lac','Orderchg%','Trdnochg%','Totavg']
}


results = {
    t: diffprocess(
        parse_time(
            load_sql(
                t,
                f"""
                SELECT *
                FROM {t}
                WHERE Date IN (
                    SELECT DISTINCT Date FROM {t} ORDER BY Date DESC LIMIT {num_days}
                )
                ORDER BY Date DESC
                """),
            "%H:%M"
        )
    )[cols]
    for t, cols in tables.items()
}

turnover_dataframes = {"CM": results['cm_total'], "FNO": results['fno_total'], "GT": results['grand_total']}

# -----------------------------
# Streamlit UI
# -----------------------------
st.set_page_config(page_title="Indices & Turnover Dashboard", layout="wide")
st.title("📊 Indices & Turnover Change Dashboard")
if st.button("🔄 Refresh now"):
    st.rerun()
    #st.experimental_rerun()
    #st.experimental_set_query_params(updated=str(time.time()))

# Sidebar selectors
#selected_index = st.sidebar.selectbox("Select an Index:", list(index_dataframes.keys()))
index_names = list(index_dataframes)
if not index_names:
    st.info("No index data yet. Check that sectorindices_livedata.py is running.")
    st.stop()
default_idx = index_names.index("Nifty Bank") if "Nifty Bank" in index_names else 0
selected_index = st.sidebar.selectbox("Select an Index:", index_names, index=default_idx)
selected_turnover = st.sidebar.selectbox("Select Turnover Table:", list(turnover_dataframes.keys()))

# Shared chart specs for both index and turnover
COMMON_CHART_SPECS = [
    ("Valchg", "blue", "Valchg (cr)"),
    ("Volchg", "green", "Volchg (lac)"),
    ("pchg", "orange", "% Change"),   # will be skipped if not present
    ("Totavg", "purple", "Avg price per qty"),
    ("Trdnochg", "yellow", "Trade No change"),
    ("chg", "black", "Price Change"),
#    ("Dec", "red", "Decline"),
]

# -----------------------------
# Index Section
# -----------------------------
st.subheader(f"{selected_index} Val(cr) & Vol(lac) change data for {num_days} days (every min) ")
dfidx = index_dataframes[selected_index].copy()
#dfidx = dfidx[dfidx['Time'] >= "09:35:00"]
for col, color, title in COMMON_CHART_SPECS:
    #st.markdown(f"### {selected_index} - {title}")
    plot_column_last_n_days(
        dfidx,
        column=col,
        label=selected_index,
        color=color,
        fmt="%H:%M",
        n=num_days
    )
# Adv/Dec combined

plot_adv_dec_last_n_days(dfidx, selected_index, fmt="%H:%M", n=num_days)
#plot_adv_dec_last_n_days(index_dataframes[selected_index].copy(), selected_index, fmt="%H:%M", n=num_days)
# Ensure default is Bank


# -----------------------------
# Turnover Section
# -----------------------------
st.subheader(f"{selected_turnover} Val(cr) & Vol(lac) change data for {num_days} days (every 2 min) ")
for col, color, title in COMMON_CHART_SPECS:
    #st.markdown(f"### {selected_turnover} - {title}")
    plot_column_last_n_days(
        turnover_dataframes[selected_turnover].copy(),
        column=col,
        label=selected_turnover,
        color=color,
        fmt="%H:%M",
        n=num_days
    )
  
plot_adv_dec_last_n_days(turnover_dataframes[selected_turnover].copy(), selected_turnover, fmt="%H:%M", n=num_days)

# -----------------------------
# Data Tables
# -----------------------------
st.subheader(f"{selected_index} Data Table")
st.dataframe(index_dataframes[selected_index])

st.subheader(f"{selected_turnover} Turnover Data Table")
st.dataframe(turnover_dataframes[selected_turnover])


