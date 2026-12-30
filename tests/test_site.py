"""The built page (site/index.html): up to date, complete, and with numbers that match the data."""
import json
import re

import pandas as pd
import pytest

import build_site
from build_site import OG_IMAGE, SITE_DIR
from conftest import ROOT
from utils import data_palette as dp
from utils.charts import chart_germany_gap

POWERBI = ROOT / "data" / "powerbi"
REBUILD = "run: uv run python build_site.py"


@pytest.fixture(scope="module")
def index():
    return (SITE_DIR / "index.html").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def charts(index):
    data = re.search(r'<script type="application/json" id="chart-data">(.*?)</script>', index, flags=re.DOTALL)[1]
    return json.loads(data)["charts"]


def number(text):
    """'−0.5pp vs 2005' -> -0.5"""
    return float(re.search(r"[-+]?\d+(\.\d+)?", text.replace("−", "-")).group())


def test_page_is_up_to_date(index):
    assert build_site.build_page() == index, REBUILD


def test_every_chart_has_its_place_and_its_data(index, charts):
    assert len(charts) == 13
    assert sorted(re.findall(r'<div class="chart" id="chart-(\w+)"', index)) == sorted(charts)
    assert "__" not in re.sub(r"<script.*?</script>", "", index, flags=re.DOTALL)  # no placeholder left
    for chart in charts.values():
        for theme in dp.THEMES:
            assert chart["data"][theme]
            assert set(chart["layouts"][theme]) == {"wide", "phone"}


def test_every_topic_button_has_its_section(index):
    buttons = re.findall(r'data-topic-button="(\w+)"', index)
    assert len(buttons) == 6
    assert re.findall(r'<section id="topic-(\w+)"', index) == buttons


@pytest.mark.parametrize("label, column", [
    ("Import dependency (2024)", "avg_dependency"),
    ("EU renewable share (2024)", "renewable_share"),
])
def test_headline_numbers_match_the_data(index, label, column):
    series = pd.read_csv(POWERBI / "pbi_eu_trend.csv").set_index("year")[column]
    stats = {name: (value, change) for name, value, change in
             re.findall(r'<dt>(.*?)</dt><dd>(.*?)</dd><dd class="change good">(.*?)</dd>', index)}
    value, change = stats[label]
    assert number(value) == pytest.approx(series[2024], abs=0.051)
    assert number(change) == pytest.approx(series[2024] - series[2005], abs=0.051)


def test_every_linked_file_exists(index):
    linked = re.findall(r'(?:src|href)="([^":]+)"', index) + re.findall(r'url\("([^"]+)"\)', index)
    assert len(linked) == 8
    for link in linked:
        assert (SITE_DIR / link).is_file(), link
    assert f"{build_site.SITE_URL}{OG_IMAGE.name}?v={build_site.file_version(OG_IMAGE)}" in index


def test_only_this_version_of_the_chart_library():
    assert list(SITE_DIR.glob("plotly-*.js")) == [build_site.PLOTLY_FILE]


def test_germany_gap_shows_a_nuclear_gain_below_zero():
    """Nuclear output rose slightly in 2006, so that year is not a loss."""
    df = pd.read_csv(POWERBI / "pbi_germany.csv")
    loss = dict(zip(df["year"], chart_germany_gap(df).data[0].y))
    assert loss[2006] < 0 < loss[2024]
