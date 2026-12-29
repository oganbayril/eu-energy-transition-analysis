"""The dashboard loads, and its headline numbers match the data."""
import re
import shutil
import sys

import pandas as pd
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from conftest import ROOT
from utils.charts import chart_germany_gap

POWERBI = ROOT / "data" / "powerbi"


def number(text):
    """'-0.5pp vs 2005' -> -0.5"""
    return float(re.search(r"[-+]?\d+(\.\d+)?", text.replace("−", "-")).group())


@pytest.fixture(scope="module")
def app():
    return AppTest.from_file(str(ROOT / "dashboard" / "app.py"), default_timeout=60).run()


def test_app_loads_without_errors(app):
    assert not app.exception
    assert len(app.metric) == 4
    assert len(app.get("plotly_chart")) == 13


@pytest.mark.parametrize("label, column", [
    ("Import dependency (2024)", "avg_dependency"),
    ("EU renewable share (2024)", "renewable_share"),
])
def test_headline_numbers_match_the_data(app, label, column):
    series = pd.read_csv(POWERBI / "pbi_eu_trend.csv").set_index("year")[column]
    metric = next(m for m in app.metric if m.label == label)
    assert number(metric.value) == pytest.approx(series[2024], abs=0.051)
    assert number(metric.delta) == pytest.approx(series[2024] - series[2005], abs=0.051)


def test_germany_gap_shows_a_nuclear_gain_below_zero():
    """Nuclear output rose slightly in 2006, so that year is not a loss."""
    df = pd.read_csv(POWERBI / "pbi_germany.csv")
    loss = dict(zip(df["year"], chart_germany_gap(df).data[0].y))
    assert loss[2006] < 0 < loss[2024]


def test_app_picks_up_new_files_without_a_restart(project_copy, monkeypatch):
    """Streamlit Cloud swaps the files while the server keeps running (outage of 2026-12-29)."""
    monkeypatch.setattr(sys, "path", list(sys.path))
    for name in [n for n in sys.modules if n.split(".")[0] == "utils"]:
        monkeypatch.delitem(sys.modules, name)
    st.cache_data.clear()
    shutil.copytree(ROOT / "dashboard", project_copy / "dashboard")
    queries = project_copy / "utils" / "queries.py"
    current = queries.read_text(encoding="utf-8")
    app = AppTest.from_file(str(project_copy / "dashboard" / "app.py"), default_timeout=60)

    queries.write_text(current.replace("net_imports_gwh_m", "old_name"), encoding="utf-8")
    assert "net_imports_gwh_m" in app.run().exception[0].message

    queries.write_text(current, encoding="utf-8")
    assert not app.run().exception
