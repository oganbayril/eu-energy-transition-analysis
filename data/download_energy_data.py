"""
Download the energy balances (nrg_bal_c) from the Eurostat API into data/raw/.
The files keep the layout of a Eurostat Data Browser export, which notebook 01 expects.

After running this, run in order: notebook 01, data/generate_powerbi_csvs.py, notebook 05,
then the other notebooks. Numbers written in text (README, web page, notebooks) need checking by hand.
"""
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).parent.parent))

from utils.config import RAW_DATA_DIR, RAW_DATASETS

URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/nrg_bal_c"
FIRST_YEAR = 2005
LAST_YEAR = 2024  # one year behind Eurostat: the newest year is still revised a lot (DATA_NOTES.md, D8)
EU27 = "AT BE BG CY CZ DE DK EE EL ES FI FR HR HU IE IT LT LU LV MT NL PL PT RO SE SI SK".split()

# Eurostat codes per file, in the order the rows are written
SERIES = {
    "energy_dependency": (["EXP", "GAE", "IMP"], ["TOTAL"]),
    "fossil_fuels": (["EXP", "GAE", "IMP", "PPRD"], ["C0000X0350-0370", "G3000", "O4000XBIO"]),
    "renewables": (["GAE", "PPRD"], ["N900H", "RA000", "RA100", "RA300", "RA420"]),
}


def download(balances, sources):
    """One row per balance, source, country and year, with Eurostat's labels."""
    response = requests.get(URL, timeout=90, params={
        "format": "JSON", "lang": "EN", "freq": "A", "unit": "GWH", "geo": EU27,
        "nrg_bal": balances, "siec": sources,
        "sinceTimePeriod": FIRST_YEAR, "untilTimePeriod": LAST_YEAR,
    })
    response.raise_for_status()
    data = response.json()

    # Values are numbered in the order of all dimension combinations
    categories = [data["dimension"][d]["category"] for d in data["id"]]
    codes = [sorted(c["index"], key=c["index"].get) for c in categories]
    table = pd.MultiIndex.from_product(codes, names=data["id"]).to_frame(index=False)
    table["OBS_VALUE"] = pd.Series({int(i): v for i, v in data["value"].items()}, dtype=float)
    table["OBS_FLAG"] = pd.Series({int(i): f for i, f in data.get("status", {}).items()}, dtype=object)

    expected = len(balances) * len(sources) * len(EU27) * (LAST_YEAR - FIRST_YEAR + 1)
    if len(table) != expected or table["OBS_VALUE"].isna().any():
        raise ValueError(f"Incomplete download: {table['OBS_VALUE'].notna().sum()} of {expected} values")

    table["nrg_bal"] = pd.Categorical(table["nrg_bal"], balances, ordered=True)
    table["siec"] = pd.Categorical(table["siec"], sources, ordered=True)
    table["geo"] = pd.Categorical(table["geo"], EU27, ordered=True)
    table = table.sort_values(["nrg_bal", "siec", "geo", "time"], ignore_index=True)
    for name, category in zip(data["id"], categories):
        if name != "time":
            table[name] = table[name].astype(str).map(category["label"])

    table["DATAFLOW"] = "ESTAT:NRG_BAL_C(1.0)"
    table["LAST UPDATE"] = datetime.fromisoformat(data["updated"]).strftime("%d/%m/%y %H:%M:%S")
    table["CONF_STATUS"] = None
    return table.rename(columns={"time": "TIME_PERIOD"})[[
        "DATAFLOW", "LAST UPDATE", "freq", "nrg_bal", "siec", "unit", "geo",
        "TIME_PERIOD", "OBS_VALUE", "OBS_FLAG", "CONF_STATUS",
    ]]


def main():
    tables = {name: download(*codes) for name, codes in SERIES.items()}  # all three, before writing any
    for name, table in tables.items():
        table.to_csv(RAW_DATA_DIR / RAW_DATASETS[name], index=False, float_format="%.3f")
        print(f"{RAW_DATASETS[name]:<24} {len(table)} rows, Eurostat update {table['LAST UPDATE'][0]}")


if __name__ == "__main__":
    main()
