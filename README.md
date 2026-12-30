# EU Energy Transition Analysis (2005–2024)

An end-to-end data analysis and machine learning project examining the EU's energy transition over two decades — from exploratory analysis of 27 member states to a regularised panel regression that shows what goes together with a higher renewable share.

## Dashboards

**Web page** — [eu-energy-transition.oganbayril.com](https://eu-energy-transition.oganbayril.com/)
Interactive charts with time series analysis, country archetypes, and rolling averages, as a static page that needs no server-side code.

**Power BI** — `dashboard/eu-energy-transition-analysis.pbix`
5-page BI dashboard with dynamic DAX measures, synchronized slicers, and conditional formatting. It opens in Power BI Desktop. **Refresh** reads the CSV files in `data/powerbi/` from this repo's `main` branch on GitHub, so it works on any computer (choose "Anonymous" if asked how to connect).

## Project Structure

```
├── dashboard/
│   └── eu-energy-transition-analysis.pbix  # Power BI dashboard
├── data/
│   ├── raw/                          # Source CSVs (Eurostat)
│   ├── clean/                        # Cleaned CSVs
│   ├── powerbi/                      # Power BI input CSVs
│   ├── download_energy_data.py       # Downloads the raw CSVs from the Eurostat API
│   └── generate_powerbi_csvs.py      # Generates Power BI CSVs from SQLite
├── database/
│   └── energy.db                     # SQLite database
├── notebooks/
│   ├── 01_cleaning.ipynb             # Data cleaning
│   ├── 02_eda.ipynb                  # Exploratory analysis
│   ├── 03_time_series.ipynb          # Time series & indexing
│   ├── 04_forecasting.ipynb          # ML forecasting (train/test, baselines, evaluation)
│   ├── 05_data_enrichment.ipynb      # Eurostat API: GDP & electricity price panel
│   └── 06_modeling.ipynb             # Panel regression, Ridge/Lasso, expanding-window CV
├── page/                             # Source of the web page: text, styles, scripts
├── site/                             # The built page, exactly as it is online
├── deploy/                           # Uploads site/ to the server
├── tests/                            # Data, web page and notebook checks
├── utils/                            # Shared utility functions
└── build_site.py                     # Builds site/ from the database, the chart code and page/
```

## Dashboards Overview

### Web page (6 topics)
- **Year-over-Year** — EU renewable and fossil YoY % change (bar charts)
- **Rolling Averages** — 3-year rolling average for dependency and renewable share across four country archetypes
- **Germany: Phaseout** — Indexed energy mix showing nuclear phaseout in context (2005=100)
- **Germany: The Gap** — Cumulative nuclear loss vs renewable gain since 2005
- **Country Archetypes** — Germany, France, Italy, Denmark comparison with Denmark Paradox callout
- **Reality Check** — EU renewable share vs dependency side by side with full analytical interpretation

### Power BI (5 pages)
- **Overview** — EU-wide KPI cards + renewable vs dependency trend line
- **Year-over-Year Changes** — Fossil vs renewable YoY divergence (clustered bar)
- **Country Comparison** — Multi-country line charts with dynamic table
- **Germany Case Study** — Indexed trends showing nuclear phaseout impact
- **Renewable Growth Ranking** — All 27 countries ranked by growth (pp, 2005→2024)

## Key Findings & Interpretation

EU renewable share nearly tripled from 7.2% to 19.8% over 19 years, and absolute fossil consumption fell from ~15M to ~10.4M GWh. (This is the share of all available energy. The EU's official figure, 25.2% in 2024, is measured against final consumption only.) Not all of the fossil drop is renewables replacing fossil fuels: total energy use also fell, by 3.5M GWh, while renewables added 1.7M GWh and nuclear lost 0.8M GWh. With 2005's energy use, the 2024 share would be 16.1%.

However, EU import dependency only fell from 57.8% to 56.8% (about 1pp) over the same period. (This is the EU-wide rate: total net imports divided by total gross available energy.) Import dependency is shaped by far more than renewable share alone — domestic fossil production, nuclear policy, total demand, and trade patterns all move it. Several countries that built renewables aggressively also closed nuclear plants, pushing dependency in the opposite direction.

**What the data can say:** renewables grew substantially and fossil consumption fell in real terms.

**What it cannot say:** whether a different mix of investments would have reduced dependency more significantly.

### Forecasting (notebook 04)

The forecasting notebook extends the analysis with a first machine-learning workflow, deliberately kept simple given only 20 annual data points. It forecasts two EU metrics and contrasts the results: a time-ordered train/test split (2005–2018 train, 2019–2024 test), a naive persistence baseline, linear regression, and an overfitting demonstration, all evaluated with MAE/RMSE/MAPE.

The contrast is the finding. **Renewable share** has a strong trend a linear model rides easily — it cuts test error to ~1/5 of the naive baseline (MAE 0.6 vs 3.0pp, train R²=0.97) and projects ~23% by 2030. **Dependency rate** resists prediction: the naive baseline *beats* the trend model (MAE 1.9 vs 3.1pp, train R²=0.11), because — exactly as the analysis concluded — dependency is driven by many forces at once with no single direction. The ML restates the project's central finding in predictive terms: one metric carries signal a simple model can ride, the other does not, and honest evaluation is what tells them apart.

Additional findings:
- **Denmark Paradox** — Denmark is one of the EU's strongest renewable growers, yet it flipped from a net energy exporter (-51% dependency) to a net importer (+39%) over the period. North Sea fossil reserves depleted faster than wind could compensate — electricity and oil/gas serve different end uses. A country can lead on renewables and still become more import-dependent.
- **Germany** — completed nuclear phaseout by 2024 but energy dependency *rose* to 110.0 (index: 2005=100) even though renewables grew 2.9×
- **Did renewables replace German nuclear?** It depends on how nuclear is counted. In primary energy, which counts reactor heat, renewables fell ~0.10M GWh short by 2024. Measured as electricity, they more than covered it: +0.22M GWh against −0.16M GWh.
- **Estonia** led EU renewable growth (+33.1pp), **Malta** lagged (+1.8pp). This counts energy where it is produced, including exports; counting what is available for use in each country, Denmark leads (+28.2pp)
- Renewable production kept growing after 2015, but more slowly: 3.2% a year on average in 2016–2024, against 5.5% in 2006–2015. Fossil use fell in most of those later years, but rose in 2016, 2017 and 2021

## How to Run

This project uses [uv](https://github.com/astral-sh/uv) for dependency management.

```bash
# Install dependencies
uv sync

# Open the web page locally, at http://localhost:8000
uv run python -m http.server -d site

# Build it again after changing the data, page/ or utils/
uv run python build_site.py

# Refresh the raw energy data from Eurostat (what to run next is listed in the script)
uv run python data/download_energy_data.py

# Regenerate Power BI CSVs (once they are on main, refresh the .pbix and save it)
uv run python data/generate_powerbi_csvs.py

# Run the checks (also run on GitHub for every pull request, except
# tests/test_browser.py, which opens the page in Edge or Chrome)
uv run pytest

# Put the page online (with access to the server)
bash deploy/upload.sh --check   # only list what differs
bash deploy/upload.sh
```

### Data Enrichment (notebook 05)

The first four notebooks treat each country as a single time series. Notebook 05 builds a 27-country panel by pulling two additional dimensions from the Eurostat Statistics REST API: GDP per capita (PPS, current prices) and household electricity prices (€/kWh, band 2 500–4 999 kWh/year). Both datasets are fetched programmatically, parsed from Eurostat's SDMX-JSON format, cleaned, and merged with the existing energy data into a `country_panel` table in SQLite — 485 rows covering 2007–2024.

The enrichment is validated with seven sanity checks before being stored: price range bounds, the 2022 German energy crisis spike, GDP plausibility, Luxembourg's known outlier status, absence of duplicates, Sweden's high renewable baseline, and an exact match with the renewable shares used in the dashboards.

### Panel Regression (notebook 06)

The final notebook uses the enriched panel to look at what goes together with a higher renewable share. Every country gets the same time trend, so it does not explain why some countries move faster than others. A regularised linear model — country fixed effects (26 dummies, Austria as reference) plus three continuous predictors — is evaluated with expanding-window cross-validation: each fold trains on all years up to *t* and tests on *t+1*, avoiding any leakage of future data.

Key findings:
- **Persistence is a hard baseline** — renewable share shifts by only about 1.2 pp per year per country, so "same as last year" (MAE 1.2 pp) beats both Ridge (2.1 pp) and Lasso (2.6 pp). The model shows what goes together with a higher share within a country over time. It is not a better forecaster, and it does not explain why countries differ: the country dummies absorb those differences.
- **Time trend (+3.2 pp per SD, roughly +0.6 pp per year)** — the largest of the three continuous predictors: most of the growth is a steady rise shared across the EU.
- **Electricity price (+1.7 pp per SD, about €0.065/kWh)** — higher household prices go together with higher renewable shares. This is an association; the model does not show which causes which.
- **GDP per capita (−0.8 pp per SD)** — a weak effect that Lasso drops entirely, the only one of 29 features it removes. Once country and time are accounted for, GDP adds little. GDP is in current prices, so it also carries inflation.
- **Country effects** — **Latvia, Sweden and Finland** sit above Austria (the reference country) after accounting for the three predictors; **Malta, Belgium, Cyprus, Luxembourg and the Netherlands** sit furthest below. Latvia's lead is partly due to counting exported renewable energy.

## Data Sources

- [Eurostat Energy Balances (nrg_bal_c)](https://ec.europa.eu/eurostat/databrowser/product/view/nrg_bal_c) — energy dependency, imports/exports, fossil and renewable production (GWh, 2005–2024)
- [Eurostat National Accounts (nama_10_pc)](https://ec.europa.eu/eurostat/databrowser/product/view/nama_10_pc) — GDP per capita in PPS (current prices, EU27 from 2020)
- [Eurostat Electricity Prices (nrg_pc_204)](https://ec.europa.eu/eurostat/databrowser/product/view/nrg_pc_204) — household electricity prices by band (€/kWh, 2007–2024)

Definitions, decisions and known data issues: [DATA_NOTES.md](DATA_NOTES.md).

## Tech Stack

**Languages:** Python, SQL, DAX, HTML, CSS, JavaScript

**Libraries:** Pandas, Plotly, Matplotlib, scikit-learn, Requests, SQLite3

**Tools:** Power BI Desktop, Jupyter, uv