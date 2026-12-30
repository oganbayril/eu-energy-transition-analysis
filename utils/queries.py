"""The SQL behind the web page, the Power BI files and notebooks 04 and 05.

Each function takes a database connection and returns a DataFrame. Definitions:

- Renewable share: renewable primary production / gross available energy (all sources).
- Dependency rate: (imports - exports) / gross available energy. The EU rate uses EU
  totals, so large countries weigh more than small ones.
"""
import sqlite3

import pandas as pd

from .config import DB_PATH


def connect(path=DB_PATH):
    """Read-only connection. sqlite3 alone would silently create a missing database."""
    if not path.exists():
        raise FileNotFoundError(f"Database not found: {path}. Run notebooks/01_cleaning.ipynb to create it.")
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)


# One row per country and year, in GWh. Every query below starts from this.
_BASE = """
    energy AS (
        SELECT year, country,
            SUM(CASE WHEN balance_type = 'Gross available energy' THEN value_gwh ELSE 0 END) AS total,
            SUM(CASE WHEN balance_type = 'Imports' THEN value_gwh ELSE 0 END)
            - SUM(CASE WHEN balance_type = 'Exports' THEN value_gwh ELSE 0 END) AS net_imports
        FROM energy_dependency WHERE energy_source = 'Total' GROUP BY year, country
    ),
    production AS (
        SELECT year, country,
            SUM(CASE WHEN energy_source = 'Renewables and biofuels' THEN value_gwh ELSE 0 END) AS renewable,
            SUM(CASE WHEN energy_source = 'Nuclear heat' THEN value_gwh ELSE 0 END) AS nuclear,
            SUM(CASE WHEN energy_source = 'Wind' THEN value_gwh ELSE 0 END) AS wind
        FROM renewables WHERE balance_type = 'Primary production' GROUP BY year, country
    ),
    fossil_use AS (
        SELECT year, country, SUM(value_gwh) AS fossil
        FROM fossil_fuels WHERE balance_type = 'Gross available energy' GROUP BY year, country
    ),
    base AS (
        SELECT * FROM energy JOIN production USING (year, country) JOIN fossil_use USING (year, country)
    ),
    eu AS (
        SELECT year, SUM(total) AS total, SUM(net_imports) AS net_imports, SUM(renewable) AS renewable,
            SUM(wind) AS wind, SUM(fossil) AS fossil
        FROM base GROUP BY year
    )
"""

_RATES = """
    ROUND(renewable / NULLIF(total, 0) * 100, 2) AS renewable_share,
    ROUND(net_imports / NULLIF(total, 0) * 100, 2) AS dependency_rate
"""


def yoy_changes(conn):
    """EU year-over-year change (%) in fossil use and renewable production."""
    return pd.read_sql(f"""
        WITH {_BASE}
        SELECT year,
            ROUND((fossil - LAG(fossil) OVER w) / LAG(fossil) OVER w * 100, 2) AS fossil_yoy_pct,
            ROUND((renewable - LAG(renewable) OVER w) / LAG(renewable) OVER w * 100, 2) AS renewable_yoy_pct
        FROM eu WINDOW w AS (ORDER BY year) ORDER BY year
    """, conn)


def eu_trend(conn):
    """EU rates with 3-year rolling averages, and EU totals in million GWh."""
    return pd.read_sql(f"""
        WITH {_BASE},
        rates AS (SELECT *, {_RATES} FROM eu)
        SELECT year, renewable_share,
            ROUND(AVG(renewable_share) OVER last3, 2) AS rolling_share,
            dependency_rate,
            ROUND(AVG(dependency_rate) OVER last3, 2) AS rolling_dependency,
            ROUND(fossil / 1e6, 3) AS fossil_gwh_m,
            total / 1e6 AS energy_gwh_m,
            net_imports / 1e6 AS net_imports_gwh_m,
            wind / 1e6 AS wind_gwh_m
        FROM rates
        WINDOW last3 AS (ORDER BY year ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
        ORDER BY year
    """, conn)


def country_trends(conn):
    """Rates for all 27 countries, with a 3-year rolling share and the EU rank by share."""
    return pd.read_sql(f"""
        WITH {_BASE},
        rates AS (SELECT year, country, renewable / total AS exact_share, {_RATES} FROM base)
        SELECT year, country, renewable_share,
            ROUND(AVG(renewable_share) OVER (
                PARTITION BY country ORDER BY year ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
            ), 2) AS rolling_share,
            dependency_rate,
            -- Not by the rounded share: Romania and Italy would share a place in 2021.
            RANK() OVER (PARTITION BY year ORDER BY exact_share DESC) AS rank
        FROM rates ORDER BY country, year
    """, conn)


def germany_transition(conn):
    """Germany indexed to the first year = 100, and cumulative change in million GWh."""
    return pd.read_sql(f"""
        WITH {_BASE},
        germany AS (SELECT *, {_RATES} FROM base WHERE country = 'Germany'),
        yearly AS (
            SELECT year,
                ROUND(nuclear / FIRST_VALUE(nuclear) OVER w * 100, 1) AS nuclear_idx,
                ROUND(renewable / FIRST_VALUE(renewable) OVER w * 100, 1) AS renewable_idx,
                ROUND(fossil / FIRST_VALUE(fossil) OVER w * 100, 1) AS fossil_idx,
                ROUND(dependency_rate / FIRST_VALUE(dependency_rate) OVER w * 100, 1) AS dependency_idx,
                nuclear - LAG(nuclear) OVER w AS nuclear_change,
                renewable - LAG(renewable) OVER w AS renewable_change
            FROM germany WINDOW w AS (ORDER BY year)
        )
        SELECT year, nuclear_idx, renewable_idx, fossil_idx, dependency_idx,
            ROUND(SUM(nuclear_change) OVER (ORDER BY year) / 1e6, 3) AS nuclear_loss_cumulative,
            ROUND(SUM(renewable_change) OVER (ORDER BY year) / 1e6, 3) AS renewable_gain_cumulative
        FROM yearly ORDER BY year
    """, conn)


def country_scorecard(conn):
    """Growth in renewable share per country, 2005 to 2024."""
    return pd.read_sql(f"""
        WITH {_BASE},
        rates AS (SELECT year, country, {_RATES} FROM base),
        ends AS (
            SELECT country,
                MAX(CASE WHEN year = 2005 THEN renewable_share END) AS share_2005,
                MAX(CASE WHEN year = 2024 THEN renewable_share END) AS share_2024
            FROM rates GROUP BY country
        )
        SELECT country, share_2005, share_2024, ROUND(share_2024 - share_2005, 2) AS growth
        FROM ends WHERE growth IS NOT NULL ORDER BY growth DESC
    """, conn)
