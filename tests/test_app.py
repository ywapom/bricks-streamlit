"""Runs the whole app with Streamlit's AppTest and a fake Databricks connection."""

from pathlib import Path

import pandas as pd
import pyarrow as pa
import pytest
import streamlit as st
from databricks import sql
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "app.py")

TABLES = pd.DataFrame({"table_schema": ["nyctaxi"], "table_name": ["trips"]})
TRIPS = pd.DataFrame({
    "pickup": pd.to_datetime(["2016-02-01", "2016-02-02", "2016-02-03"]),
    "fare": [5.0, 12.5, 30.0],
    "zip": ["10001", "10001", "10002"],
})


class FakeCursor:
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, query):
        self.result = TABLES if "information_schema" in query else TRIPS

    def fetchall_arrow(self):
        return pa.Table.from_pandas(self.result)


class FakeConnection:
    def cursor(self):
        return FakeCursor()


@pytest.fixture(autouse=True)
def clear_caches():
    st.cache_data.clear()
    st.cache_resource.clear()


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setattr(sql, "connect", lambda **kwargs: FakeConnection())
    at = AppTest.from_file(APP, default_timeout=30)
    at.secrets["databricks"] = {"server_hostname": "host", "http_path": "path", "access_token": "token"}
    return at


def metrics(at):
    return {m.label: m.value for m in at.metric}


def test_missing_secrets_shows_setup_help(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    assert "No Databricks credentials found" in at.error[0].value


def test_failed_connection_shows_an_error(app, monkeypatch):
    def refuse(**kwargs):
        raise RuntimeError("token expired")

    monkeypatch.setattr(sql, "connect", refuse)
    app.run()
    assert not app.exception
    assert "token expired" in app.error[0].value


def test_loads_the_selected_table(app):
    app.run()
    assert not app.exception
    assert metrics(app) == {"Rows loaded": "3", "Rows after filters": "3", "Columns": "3"}


def test_text_filter_narrows_the_rows(app):
    app.run()
    app.multiselect[0].select("zip").run()
    app.multiselect[1].select("10001").run()
    assert not app.exception
    assert metrics(app)["Rows after filters"] == "2"


@pytest.mark.parametrize("chart", ["Histogram", "Bar (count by category)", "Line / scatter"])
def test_every_chart_type_renders(app, chart):
    app.run()
    app.radio[0].set_value(chart).run()
    assert not app.exception
