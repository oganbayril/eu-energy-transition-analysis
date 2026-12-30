# Data notes

Where the data comes from, what was decided and why, and which issues are still
open. Raw material for the README.

Definitions are applied in code in `utils/queries.py` (energy) and
`notebooks/05_data_enrichment.ipynb` (GDP and prices). Numbers marked
*(live check)* come from one-off comparisons with the Eurostat API on
2026-12-29 and will drift as Eurostat revises its data.

## 1. Datasets

| Measure | Eurostat code | Filter used | Unit | Years | Downloaded |
|---|---|---|---|---|---|
| Imports, exports, gross available energy | `nrg_bal_c` | total energy | GWh | 2005-2024 | file dated 2026-12-17 |
| Fossil fuels: solid, gas, oil | `nrg_bal_c` | solid fossil fuels; natural gas; oil and petroleum products (excluding biofuel portion) | GWh | 2005-2024 | file dated 2026-12-17 |
| Renewables, hydro, wind, solar PV, nuclear heat | `nrg_bal_c` | primary production, gross available energy | GWh | 2005-2024 | file dated 2026-12-17 |
| GDP per capita | `nama_10_pc` | `na_item=B1GQ, unit=CP_PPS_EU27_2020_HAB` | PPS, current prices | 2005-2024 | API, 2026-12-29 |
| Household electricity price | `nrg_pc_204` | `nrg_cons=KWH2500-4999, tax=I_TAX, currency=EUR, unit=KWH` | EUR per kWh, all taxes included | 2007-2024 | API, 2026-12-29 |

Scope: the 27 current EU members for every year, including years before a
country joined.

## 2. Coverage

- **Energy tables:** complete. Every series has all 27 countries and all 20
  years, with no missing values or duplicates (`tests/test_data.py`).
- **GDP:** complete for 2005-2024.
- **Electricity prices:** nothing before 2007, and Italy starts in 2008.
- **`country_panel`:** 485 rows, 2007-2024. That is 540 country-years minus 54
  (2005 and 2006) minus Italy 2007.

## 3. Decisions

### D1. Renewable share = renewable production / all energy available
`primary production of renewables and biofuels / gross available energy (total) * 100`

This is **not** the EU's official renewable share, which measures renewables
against gross final consumption (`nrg_ind_ren`). The official figure is higher
*(live check)*:

| EU | 2005 | 2015 | 2022 | 2024 |
|---|---|---|---|---|
| This project | 7.16% | 13.51% | 17.43% | 19.76% |
| Official | 10.18% | 17.82% | 23.00% | 25.24% |

Never compare the project's figure with EU targets. The web page and README show the
official 2024 figure next to it. See L1 for what using
production does to individual countries.

### D2. EU dependency is weighted by energy
`(total imports - total exports) / total gross available energy * 100`, summed
over all 27 countries first. A simple average of the country rates would count
Malta as much as Germany. It gives 57.45% (2005) and 55.96% (2024), against
57.82% and 56.77% weighted, so it overstates the fall: -1.5 instead of -1.1
points. The project used the simple average until 2026-12-23.

Trade between EU countries cancels out, because it is an import for one member
and an export for another.

### D3. Dependency below 0% or above 100% is kept
- **Below 0%:** Denmark, 8 years. It exported more energy than it imported.
- **Above 100%:** Cyprus (2005, 2006, 2010) and Malta (2011-2013, 2016, 2017),
  at most 104.1%. This can happen when a country imports more than it uses in
  a year and stores the rest.

### D4. Never add up the renewable sources
`Renewables and biofuels` already includes hydro, wind and solar PV. The
aggregate is used for totals; the single sources only for breakdowns.

### D5. "Fossil fuels" means three groups
Solid fossil fuels, natural gas, and oil and petroleum products. Oil shale,
peat and non-renewable waste are not in the download (see L3).

### D6. Electricity price = average of the two half-years
Eurostat publishes prices for January-June and July-December. The annual value
is their plain average, or the single half if only one exists (see L5). Band DC
(2,500-4,999 kWh a year) stands for a typical household. Taxes are included,
because that is what households pay.

### D7. GDP is in current prices
PPS removes price differences between countries, not inflation over time. Part
of the rise in GDP is therefore inflation, which matters when reading the GDP
coefficient in notebook 06.

### D8. The energy data is a fixed snapshot that stops one year early
`data/download_energy_data.py` downloads the energy files. They then stay as they
are until it is run again (last run 2026-12-29). Notebook 05 fetches GDP and prices
live, so running it again can change `country_panel` slightly.

2025 is already available but not used, because the newest year is revised a lot
(see L4). It would change little: EU dependency was 56.71% in 2025 and the
renewable share 20.1% *(live check)*.

## 4. Known issues (data not altered)

### L1. Country rankings depend on using production
Production counts renewable energy where it is produced, even if it is then
exported. Countries that export it look better, and countries that import it
look worse. The alternative is renewable gross available energy, which counts
what is available for use in the country:

| 2024 | Production (used here) | Available in the country |
|---|---|---|
| Latvia | 69.9% | 45.7% |
| Estonia | 45.4% | 35.9% |
| Denmark | 30.5% | 42.4% |
| EU | 19.8% | 20.2% |

The EU figure barely changes, but the rankings do:
- **Highest share in 2024:** Latvia as used here; Sweden with the alternative.
- **Most growth since 2005:** Estonia (+33.1 points) as used here; Denmark
  (+28.2) with the alternative, ahead of Estonia (+25.4).

The project keeps the production view, and the web page, README and notebooks say so
next to the affected claims.

### L2. Nuclear is counted as heat, wind and solar as electricity
Eurostat records the heat a reactor produces, about three times the electricity
that comes out. Germany in 2005: 489,165 GWh of nuclear heat for 163,055 GWh of
electricity. Wind, solar and hydro are counted as the electricity itself.

This decides the answer to "did renewables cover Germany's nuclear gap?".
Change from 2005 to 2024:

| Measured as | Nuclear | Renewables | Covered? |
|---|---|---|---|
| Primary energy (the chart) | -489,165 GWh | +388,047 GWh | No, 101,118 GWh short |
| Electricity *(live check)* | -163,100 GWh | +221,500 GWh | Yes, 58,400 GWh more |

In electricity, renewables were ahead in every year from 2006 to 2024. Source:
`nrg_bal_c`, `nrg_bal=GEP` (gross electricity production), `siec=RA000` and
`N900H`. These figures are not in the database; the web page, README and notebook 03
quote them next to the chart.

Nuclear heat also counts as domestic production, even though the uranium is
imported. Closing reactors raises the dependency rate partly for this reason.

### L3. Estonia's fossil use is mostly missing
Oil shale is a separate Eurostat category and is not in the download. It was
48.6% of Estonia's energy in 2024 *(live check)*. In the data, 55% of Estonia's
energy that year is neither renewable, nuclear nor in the three fossil groups
(renewables counted as available in the country, see L1).

For the EU as a whole the effect is small: oil shale was 0.16% and peat 0.05%
*(live check)*. No chart shows Estonia's fossil use on its own.

### L4. The newest year changes after it is published
Until 2026-12-29 the project used Eurostat's data of 2026-03-06. In the update of
2026-12-17, 101 of 540 country totals for gross available energy were different by
more than 0.01%: none before 2010, 4 to 8 a year from 2010 to 2022, 13 in 2023 and
21 in 2024. Six changed by more than 1%, all from 2022 on:

| Country and year | Revision |
|---|---|
| France 2024 | 4.95% |
| Sweden 2024 | 2.16% |
| Netherlands 2023 | 1.16% |
| Romania 2024 | 1.07% |
| Romania 2023 | 1.06% |
| Greece 2022 | 1.04% |

The French revision is nuclear heat: 1,025,045 GWh became 1,153,090 GWh. Together
the changes moved a headline: the fall in EU dependency since 2005 went from 0.5 to
1.1 points (-0.51 to -1.05). Treat 2024 as provisional and quote it as "about 1 point".

### L5. Electricity prices: 2007 is thin, and some values are flagged
- **2007:** for 20 of the 26 countries, only one half-year exists. Leaving 2007
  out of the Ridge model in notebook 06 changes little: time +3.20 to +2.98,
  GDP -0.78 to -0.68, price +1.71 to +1.66.
- **Estimated (`e`):** Sweden (8 half-years, 2015-2019), Austria (5, 2022-2024),
  Finland (2022-S2).
- **Definition differs (`d`):** Romania, both halves of 2022.

### L6. GDP: provisional values and breaks
- **Provisional (`p`):** Germany and Greece 2023-2024; Cyprus, France,
  Luxembourg, Netherlands and Spain 2024.
- **Break in series (`b`):** Slovenia 2008; Belgium 2009; Italy 2010; Poland
  2010, 2020 and 2022; Slovakia 2011 and 2021; Croatia and Hungary 2012.

The flags are not stored in `country_panel`.

### L7. The energy files carry no flags
The `OBS_FLAG` column is empty in all three raw files, so estimated or
provisional energy values cannot be recognised.

### L8. Small negative values for Estonia
Solid fossil fuels, gross available energy, 2020-2023: -31.7, -104.5, -52.8 and
-4.8 GWh. They are in Eurostat's data and are kept. The effect on EU totals is
negligible.

## 5. Checks

**C1. EU dependency matches Eurostat's own indicator** (`nrg_ind_id`, *live
check*):

| EU | 2005 | 2015 | 2022 | 2024 |
|---|---|---|---|---|
| This project | 57.82% | 56.01% | 62.51% | 56.77% |
| Eurostat | 57.82% | 56.02% | 62.51% | 56.76% |

**C2. Automatic checks** (`uv run pytest`, also on GitHub): the energy tables are
complete, shares lie between 0 and 100%, `country_panel` matches the energy
tables, EU dependency is weighted, and the Power BI files are up to date.

**C3. Error found and corrected on 2026-12-23.** Notebook 05 had divided
renewable production by the available energy of renewables only, so the shares were
far too high: 64% to 144% by country, 98% on average instead of 16.5%. All results
in notebook 06 were recalculated. C2 now guards against this.
