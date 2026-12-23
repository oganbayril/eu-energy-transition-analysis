"""The committed data is complete, plausible and consistent with itself."""
import subprocess
import sys

import pandas as pd
import pytest

from conftest import ROOT

POWERBI = ROOT / "data" / "powerbi"
ENERGY_TABLES = ["energy_dependency", "fossil_fuels", "renewables"]


@pytest.fixture
def rates(conn):
    """Renewable share and dependency per country and year, worked out from the energy tables."""
    keys = ["year", "country"]
    energy = pd.read_sql("SELECT * FROM energy_dependency WHERE energy_source = 'Total'", conn)
    energy = energy.pivot(index=keys, columns="balance_type", values="value_gwh")
    renewables = pd.read_sql(
        "SELECT year, country, value_gwh FROM renewables "
        "WHERE energy_source = 'Renewables and biofuels' AND balance_type = 'Primary production'",
        conn,
    ).set_index(keys)["value_gwh"]
    total = energy["Gross available energy"]
    return pd.DataFrame({
        "share": renewables / total * 100,
        "dependency": (energy["Imports"] - energy["Exports"]) / total * 100,
    })


@pytest.mark.parametrize("table", ENERGY_TABLES)
def test_energy_tables_are_complete(conn, table):
    df = pd.read_sql(f"SELECT * FROM {table}", conn)
    assert df.notna().all().all()
    assert not df.duplicated(["balance_type", "energy_source", "country", "year"]).any()
    for series, group in df.groupby(["balance_type", "energy_source"]):
        assert len(group) == 27 * 20, series
        assert group["country"].nunique() == 27, series
        assert set(group["year"]) == set(range(2005, 2025)), series


def test_renewable_shares_are_percentages(rates):
    assert rates["share"].between(0, 100).all()


def test_country_panel_matches_the_energy_tables(conn, rates):
    """Notebook 05 once divided by renewable energy only, so every share was near 100%."""
    panel = pd.read_sql("SELECT * FROM country_panel", conn).set_index(["year", "country"])
    assert panel.index.is_unique
    assert panel.notna().all().all()
    expected = rates.loc[panel.index]
    assert (panel["renewable_share"] - expected["share"]).abs().max() <= 0.01
    assert (panel["dependency_rate"] - expected["dependency"]).abs().max() <= 0.01


def test_eu_dependency_is_energy_weighted(conn):
    totals = pd.read_sql(
        "SELECT year, balance_type, SUM(value_gwh) AS gwh FROM energy_dependency GROUP BY year, balance_type", conn
    ).pivot(index="year", columns="balance_type", values="gwh")
    expected = (totals["Imports"] - totals["Exports"]) / totals["Gross available energy"] * 100
    exported = pd.read_csv(POWERBI / "pbi_eu_trend.csv").set_index("year")["avg_dependency"]
    assert (exported - expected).abs().max() <= 0.01


def test_powerbi_files_are_up_to_date(project_copy):
    """Running the export again gives exactly the committed files."""
    subprocess.run([sys.executable, project_copy / "data" / "generate_powerbi_csvs.py"], check=True)
    committed = sorted(POWERBI.glob("*.csv"))
    assert committed
    for path in committed:
        fresh = pd.read_csv(project_copy / "data" / "powerbi" / path.name)
        pd.testing.assert_frame_equal(fresh, pd.read_csv(path), obj=path.name)
