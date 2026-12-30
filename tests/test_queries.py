"""The shared queries agree with notebook 03, and fail clearly without a database."""
import json
import re

import pandas as pd
import pytest

from conftest import ROOT
from utils import queries

ARCHETYPES = ["Germany", "France", "Italy", "Denmark"]


def expected_results(conn):
    """The shared result for each query in notebook 03, in notebook order."""
    yoy, eu = queries.yoy_changes(conn), queries.eu_trend(conn)
    germany, countries = queries.germany_transition(conn), queries.country_trends(conn)
    four = countries[countries["country"].isin(ARCHETYPES)]
    return [
        yoy[["year", "renewable_yoy_pct"]].rename(columns={"renewable_yoy_pct": "yoy_change_pct"}),
        yoy,
        eu[["year", "dependency_rate", "rolling_dependency"]].rename(columns={"rolling_dependency": "rolling_avg"}),
        four[["year", "country", "rolling_share"]],
        germany[["year", "nuclear_idx", "renewable_idx", "fossil_idx", "dependency_idx"]],
        germany[["year", "nuclear_loss_cumulative", "renewable_gain_cumulative"]],
        four[["year", "country", "renewable_share"]],
        four[["year", "country", "dependency_rate"]],
        four[["year", "country", "rank"]],
        eu[["year", "renewable_share", "rolling_share"]],
        eu[["year", "fossil_gwh_m"]],
        queries.country_scorecard(conn),
    ]


def test_notebook_03_agrees_with_the_shared_queries(conn):
    """Notebook 03 keeps its own SQL because it teaches window functions."""
    notebook = json.loads((ROOT / "notebooks" / "03_time_series.ipynb").read_text(encoding="utf-8"))
    code = "\n".join("".join(c["source"]) for c in notebook["cells"] if c["cell_type"] == "code")
    sql = re.findall(r'read_sql\("""(.*?)"""', code, re.S)
    expected = expected_results(conn)
    assert len(sql) == len(expected)
    for query, shared in zip(sql, expected):
        pd.testing.assert_frame_equal(pd.read_sql(query, conn), shared.reset_index(drop=True), atol=0.011, rtol=0)


def test_ranks_come_from_the_exact_shares(conn):
    """Shares rounded to two decimals once put Italy level with Romania in 2021 (10th instead of 11th)."""
    ranks = queries.country_trends(conn).set_index(["year", "country"])["rank"]
    assert ranks[2021, "Italy"] == ranks[2021, "Romania"] + 1 == 11
    assert not ranks.reset_index().duplicated(["year", "rank"]).any()


def test_missing_database_gives_a_clear_error(tmp_path):
    missing = tmp_path / "energy.db"
    with pytest.raises(FileNotFoundError, match="01_cleaning"):
        queries.connect(missing)
    assert not missing.exists()
