"""Simple explorer for the Databricks `samples` catalog.

Credentials come from st.secrets (see .streamlit/secrets.toml.example).
"""

import pandas as pd
import streamlit as st
from databricks import sql

st.set_page_config(page_title="Databricks Sample Explorer", page_icon="📊", layout="wide")

CATALOG = "samples"


# ---------- Connection & queries ----------

@st.cache_resource(show_spinner=False)
def get_connection():
    cfg = st.secrets["databricks"]
    return sql.connect(
        server_hostname=cfg["server_hostname"],
        http_path=cfg["http_path"],
        access_token=cfg["access_token"],
    )


@st.cache_data(ttl=3600, show_spinner=False)
def run_query(query: str) -> pd.DataFrame:
    with get_connection().cursor() as cur:
        cur.execute(query)
        return cur.fetchall_arrow().to_pandas()


@st.cache_data(ttl=3600, show_spinner=False)
def list_tables() -> pd.DataFrame:
    return run_query(
        f"""
        SELECT table_schema, table_name
        FROM {CATALOG}.information_schema.tables
        WHERE table_schema <> 'information_schema'
        ORDER BY table_schema, table_name
        """
    )


def quote(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def has_credentials() -> bool:
    try:
        return "databricks" in st.secrets
    except FileNotFoundError:  # Streamlit raises this when there is no secrets.toml at all.
        return False


# ---------- UI ----------

st.title("📊 Databricks Sample Data Explorer")
st.caption(f"Browsing the `{CATALOG}` catalog in your Databricks workspace.")

if not has_credentials():
    st.error(
        "No Databricks credentials found. Add them to `.streamlit/secrets.toml` "
        "(locally) or the app's Secrets settings (Streamlit Community Cloud)."
    )
    st.stop()

try:
    with st.spinner("Connecting to Databricks (the SQL warehouse may take a minute to start)..."):
        tables = list_tables()
except Exception as e:  # noqa: BLE001
    st.error(f"Could not connect to Databricks: {e}")
    st.stop()

if tables.empty:
    st.warning(f"No tables found in the `{CATALOG}` catalog.")
    st.stop()

# Sidebar: pick a table
with st.sidebar:
    st.header("Table")
    schemas = sorted(tables["table_schema"].unique())
    default_schema = schemas.index("nyctaxi") if "nyctaxi" in schemas else 0
    schema = st.selectbox("Schema", schemas, index=default_schema)
    table = st.selectbox(
        "Table", tables.loc[tables["table_schema"] == schema, "table_name"].tolist()
    )
    row_limit = st.slider("Rows to load", 100, 10_000, 1_000, step=100)

full_name = f"{CATALOG}.{quote(schema)}.{quote(table)}"

with st.spinner(f"Loading {CATALOG}.{schema}.{table}..."):
    try:
        df = run_query(f"SELECT * FROM {full_name} LIMIT {int(row_limit)}")
    except Exception as e:  # noqa: BLE001
        st.error(f"Query failed: {e}")
        st.stop()

# Sidebar: filters
numeric_cols = df.select_dtypes("number").columns.tolist()
datetime_cols = df.select_dtypes(["datetime", "datetimetz"]).columns.tolist()
text_cols = [c for c in df.columns if c not in numeric_cols + datetime_cols]

filtered = df.copy()
with st.sidebar:
    st.header("Filters")
    filter_cols = st.multiselect("Filter on columns", df.columns.tolist())
    for col in filter_cols:
        series = filtered[col]
        if col in numeric_cols and series.notna().any():
            lo, hi = float(series.min()), float(series.max())
            if lo < hi:
                sel = st.slider(col, lo, hi, (lo, hi))
                filtered = filtered[series.between(*sel)]
        elif col in datetime_cols and series.notna().any():
            lo, hi = series.min().date(), series.max().date()
            sel = st.date_input(col, (lo, hi), min_value=lo, max_value=hi)
            if isinstance(sel, (tuple, list)) and len(sel) == 2:
                dates = series.dt.date
                filtered = filtered[(dates >= sel[0]) & (dates <= sel[1])]
        else:
            options = series.dropna().astype(str).value_counts().index[:200].tolist()
            sel = st.multiselect(col, options)
            if sel:
                filtered = filtered[series.astype(str).isin(sel)]

# Main area
c1, c2, c3 = st.columns(3)
c1.metric("Rows loaded", f"{len(df):,}")
c2.metric("Rows after filters", f"{len(filtered):,}")
c3.metric("Columns", len(df.columns))

st.subheader(f"{CATALOG}.{schema}.{table}")
st.dataframe(filtered, width="stretch", height=350)

st.subheader("Chart")
if filtered.empty:
    st.info("No rows match the current filters.")
else:
    chart_type = st.radio("Chart type", ["Histogram", "Bar (count by category)", "Line / scatter"], horizontal=True)

    if chart_type == "Histogram":
        if not numeric_cols:
            st.info("This table has no numeric columns.")
        else:
            col = st.selectbox("Numeric column", numeric_cols)
            bins = st.slider("Bins", 5, 100, 30)
            counts = pd.cut(filtered[col].dropna(), bins=bins).value_counts(sort=False)
            hist = pd.DataFrame({"count": counts.values}, index=[f"{i.left:.2f}" for i in counts.index])
            st.bar_chart(hist)

    elif chart_type == "Bar (count by category)":
        if not text_cols:
            st.info("This table has no text/category columns.")
        else:
            col = st.selectbox("Category column", text_cols)
            top = filtered[col].astype(str).value_counts().head(25)
            st.bar_chart(top.rename("count"))

    else:
        x_options = datetime_cols + numeric_cols
        if not x_options or not numeric_cols:
            st.info("Need a date or numeric column for X and a numeric column for Y.")
        else:
            x = st.selectbox("X axis", x_options)
            y = st.selectbox("Y axis", [c for c in numeric_cols if c != x] or numeric_cols)
            plot_df = filtered[[x, y]].dropna().sort_values(x)
            if x in datetime_cols:
                st.line_chart(plot_df, x=x, y=y)
            else:
                st.scatter_chart(plot_df, x=x, y=y)

with st.expander("Summary statistics"):
    st.dataframe(filtered.describe(include="all").T, width="stretch")
