"""
Run this script to regenerate all Power BI CSVs from the SQLite database.
Output files land in data/powerbi/. The .pbix refers to these column names, so keep them.
It reads the files from the main branch on GitHub: merge them first, then refresh the .pbix and save it.
"""
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from utils import queries

OUT = Path(__file__).parent / "powerbi"


def build_tables(conn):
    """File name -> table, with the column names the .pbix expects."""
    trend = queries.eu_trend(conn).rename(columns={
        "rolling_share": "rolling_renewable",
        "dependency_rate": "avg_dependency",  # the EU-wide rate; old name kept for the .pbix
    })
    countries = queries.country_trends(conn).rename(columns={
        "renewable_share": "renewable_share_pct",
        "dependency_rate": "dependency_rate_pct",
    })
    return {
        "pbi_yoy.csv": queries.yoy_changes(conn),
        "pbi_eu_trend.csv": trend[[
            "year", "renewable_share", "rolling_renewable", "avg_dependency", "rolling_dependency", "fossil_gwh_m",
        ]],
        "pbi_germany.csv": queries.germany_transition(conn),
        "pbi_scorecard.csv": queries.country_scorecard(conn).rename(columns={"growth": "growth_pp"}),
        "pbi_country_metrics.csv": countries[["year", "country", "renewable_share_pct", "dependency_rate_pct"]],
    }


def main():
    OUT.mkdir(exist_ok=True)
    with closing(queries.connect()) as conn:
        for name, table in build_tables(conn).items():
            table.to_csv(OUT / name, index=False)
            print(f"{name:<24} {len(table)} rows")
    print("\nAll CSVs saved to data/powerbi/")


if __name__ == "__main__":
    main()
