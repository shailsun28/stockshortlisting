"""Streamlit app to browse every table in the PostgreSQL 'marketdata' database (read only).

    streamlit run db_browser_app.py

Pick a table in the sidebar, filter it, look at the rows, download them as CSV.
The "SQL" tab runs your own SELECT queries.
"""
from datetime import date, datetime

import pandas as pd
import streamlit as st
from sqlalchemy import inspect, text

from db_reader import ENGINE

st.set_page_config(page_title="Market data browser", layout="wide")

ROW_CHOICES = [100, 500, 1000, 5000, 20000]


@st.cache_data(ttl=300)
def list_tables() -> pd.DataFrame:
    """Table names with an approximate row count (fast, from PostgreSQL's statistics)."""
    names = inspect(ENGINE).get_table_names()
    with ENGINE.connect() as conn:
        counts = dict(conn.execute(text("SELECT relname, n_live_tup FROM pg_stat_user_tables")).fetchall())
    table = pd.DataFrame({"table": sorted(names)})
    table["rows"] = table["table"].map(counts).fillna(0).astype(int)
    return table


@st.cache_data(ttl=300)
def table_columns(table: str) -> pd.DataFrame:
    cols = inspect(ENGINE).get_columns(table)
    return pd.DataFrame({"column": [c["name"] for c in cols], "type": [str(c["type"]) for c in cols]})


@st.cache_data(ttl=60)
def run_query(sql: str, params: dict | None = None) -> pd.DataFrame:
    with ENGINE.connect() as conn:
        conn.execute(text("SET TRANSACTION READ ONLY"))
        return pd.read_sql_query(text(sql), conn, params=params or {})


def browse_tab(table: str) -> None:
    columns = table_columns(table)
    names = columns["column"].tolist()
    day_expr = 'left("date"::text, 10)'  # works whether date is text or a timestamp

    with st.expander(f"Columns ({len(names)})"):
        st.dataframe(columns, hide_index=True, use_container_width=True)

    where, params = [], {}
    c1, c2, c3 = st.columns([2, 2, 1])

    if "date" in names:
        bounds = run_query(f'SELECT min({day_expr}) AS lo, max({day_expr}) AS hi FROM "{table}"').iloc[0]
        if bounds["lo"] and bounds["hi"]:
            lo, hi = date.fromisoformat(bounds["lo"]), date.fromisoformat(bounds["hi"])
            picked = c1.date_input("Dates", value=(lo, hi), min_value=lo, max_value=hi, key=f"dates_{table}")
            if isinstance(picked, (tuple, list)) and len(picked) == 2:
                where.append(f"{day_expr} BETWEEN :d_from AND :d_to")
                params.update(d_from=picked[0].isoformat(), d_to=picked[1].isoformat())

    filter_col = c2.selectbox("Filter column", ["(none)"] + names, key=f"fcol_{table}")
    if filter_col != "(none)":
        needle = c2.text_input("contains", key=f"fval_{table}")
        if needle:
            where.append(f'"{filter_col}"::text ILIKE :needle')
            params["needle"] = f"%{needle}%"

    limit = c3.selectbox("Rows", ROW_CHOICES, index=1, key=f"limit_{table}")

    order = [f'"{c}" DESC' for c in ("date", "time") if c in names]  # newest first
    sql = f'SELECT * FROM "{table}"'
    if where:
        sql += " WHERE " + " AND ".join(where)
    if order:
        sql += " ORDER BY " + ", ".join(order)
    sql += f" LIMIT {int(limit)}"

    df = run_query(sql, params)
    st.write(f"**{len(df):,}** rows shown")
    st.dataframe(df, use_container_width=True, hide_index=True, height=600)
    st.download_button("Download CSV", df.to_csv(index=False).encode(),
                       file_name=f"{table}_{datetime.now():%Y%m%d_%H%M}.csv", mime="text/csv")


def sql_tab() -> None:
    st.caption("Read only: one SELECT (or WITH) statement. Add your own LIMIT for big tables.")
    sql = st.text_area("SQL", 'SELECT * FROM mintov_eq ORDER BY date DESC, time DESC LIMIT 50', height=140)
    if st.button("Run"):
        cleaned = sql.strip().rstrip(";")
        if ";" in cleaned or not cleaned.lower().startswith(("select", "with")):
            st.error("Only a single SELECT / WITH statement is allowed.")
            return
        try:
            df = run_query(cleaned)
        except Exception as e:  # show the database's message instead of a traceback
            st.error(str(e).split("\n")[0])
            return
        st.write(f"**{len(df):,}** rows")
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.download_button("Download CSV", df.to_csv(index=False).encode(), file_name="query.csv", mime="text/csv")


tables = list_tables()
st.sidebar.header("Tables")
search = st.sidebar.text_input("Search table name")
shown = tables[tables["table"].str.contains(search, case=False, regex=False)] if search else tables
if st.sidebar.button("Refresh lists"):
    st.cache_data.clear()
st.sidebar.caption(f"{len(shown)} of {len(tables)} tables")

st.title("Market data browser")
tab_browse, tab_sql, tab_all = st.tabs(["Browse a table", "SQL", "All tables"])

with tab_browse:
    if shown.empty:
        st.info("No table matches the search.")
    else:
        labels = [f"{r.table}  ({r.rows:,})" for r in shown.itertuples()]
        choice = st.sidebar.radio("Table", labels, label_visibility="collapsed")
        browse_tab(choice.rsplit("  (", 1)[0])

with tab_sql:
    sql_tab()

with tab_all:
    st.dataframe(tables.rename(columns={"rows": "approx rows"}), hide_index=True, use_container_width=True)
