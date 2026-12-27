"""Turns the EIA workbooks into small CSV files that the tests read.

    python prepare_data.py <folder with the files>

The folder needs the files listed in DATA_SOURCES.md; download.sh gets the public ones.

Series are found by the EIA key in each workbook's "Sourcekey" row, never by column position.
"""
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pandas as pd
import xlrd

HERE = Path(__file__).parent


def sheets(path):
    """{sheet: rows} of an .xlsx or .xls file, with real dates in the first column of the data."""
    if path.suffix == ".xlsx":
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
        return {n: list(book[n].iter_rows(values_only=True)) for n in book.sheetnames}
    book = xlrd.open_workbook(path)
    out = {}
    for sheet in book.sheets():
        rows = [[None if c == "" else c for c in sheet.row_values(i)] for i in range(sheet.nrows)]
        out[sheet.name] = [[xlrd.xldate_as_datetime(r[0], 0), *r[1:]] if r and isinstance(r[0], float) else r for r in rows]
    return out


def weekly(path, product):
    series = {}
    for sheet, rows in list(sheets(path).items())[1:]:
        assert rows[1][0] == "Sourcekey" and rows[2][0] == "Date", sheet
        days = [r for r in rows[3:] if r[0] is not None]
        for col, key in enumerate(rows[1]):
            if not col or not key:
                continue
            area = key.split("_")[3]
            assert key == f"EMM_{product}_PTE_{area}_DPG", key
            series[area] = pd.Series({r[0]: r[col] for r in days}, dtype=float)
            assert len(series[area]) == len(days), f"{key}: a date appears twice"
    table = pd.DataFrame(series).sort_index()
    table.index = pd.to_datetime(table.index).strftime("%Y-%m-%d")
    table.index.name = "week"
    return table


def seds(folder):
    """Dollars per million Btu (MGTCD) from pr_all.csv, and expenditures (MGTCV) from pr_ex_mg.xlsx."""
    with open(folder / "pr_all.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["MSN"] == "MGTCD"]
    years = [k for k in rows[0] if k.isdigit()]
    price = pd.DataFrame({r["State"]: {y: float(r[y]) for y in years} for r in rows}).sort_index()
    book = openpyxl.load_workbook(folder / "pr_ex_mg.xlsx", read_only=True, data_only=True)

    def sheet(name):
        lines = [r for r in book[name].iter_rows(values_only=True) if r[0]]
        head = next(i for i, r in enumerate(lines) if r[0] == "State")
        return pd.DataFrame({r[0]: {str(y): float(v) for y, v in zip(lines[head][1:], r[1:]) if y} for r in lines[head + 1:]}).sort_index()

    check, spent = sheet("Prices"), sheet("Expenditures")
    apart = (check[price.columns] - price).abs().max().max()
    print(f"SEDS: {price.shape[1]} areas, {years[0]} to {years[-1]}. Largest gap between the two files: {apart}")
    return price, spent[price.columns]


def taxes(path):
    """State taxes and fees on a gallon of gasoline, twice a year. Local taxes are not in EIA's total."""
    from common import REGION_OF, STATE_NAMES
    out = {}
    for sheet, rows in sheets(path).items():
        month, year = sheet.replace("_", " ").split()[:2]
        found = {}
        for r in rows:
            name = str(r[0] or "").split("[")[0].strip(" *")
            if name in STATE_NAMES:
                found[STATE_NAMES[name]] = round(float(r[3] if r[3] is not None else (r[1] or 0) + (r[2] or 0)), 5)
        assert set(found) == set(REGION_OF), (sheet, set(REGION_OF) - set(found))
        out[datetime.strptime(f"{month[:3]} {year}", "%b %Y").strftime("%Y-%m")] = found
    return pd.DataFrame(out).T.sort_index()


def monthly_cities(folder, code):
    """Average prices of 23 metro areas from the Bureau of Labor Statistics, series APU + area + fuel."""
    found = {}
    for path in sorted(folder.glob(f"bls-{code}-*.json")):
        answer = json.loads(path.read_text())
        for series in (answer.get("Results") or {}).get("series", []):
            assert series["seriesID"].endswith(code)
            for r in series["data"]:
                if r["period"] != "M13" and r["value"] not in ("-", ""):
                    found.setdefault(series["seriesID"][3:7], {})[f"{r['year']}-{r['period'][1:]}"] = float(r["value"])
    return pd.DataFrame(found).sort_index().sort_index(axis=1)


def history(path):
    """One long EIA series in a sheet called Data 1."""
    rows = sheets(path)["Data 1"]
    s = pd.Series({r[0]: r[1] for r in rows[3:] if r[0] is not None}, dtype=float).dropna()
    s.index = pd.to_datetime(s.index).strftime("%Y-%m-%d")
    return s


# Spot prices of oil and wholesale gasoline are left out on purpose: EIA republishes them with permission from Refinitiv
OTHER = {"stocks": "WGTSTUS1w", "refineries": "WPULEUS3w"}

if __name__ == "__main__":
    source = Path(sys.argv[1])
    out = HERE / "data"
    for product, name in {"EPMR": "regular", "EPM0": "all-grades", "EPMM": "midgrade", "EPMP": "premium"}.items():
        path = next(p for e in ("xlsx", "xls") if (p := source / f"PET_PRI_GND_A_{product}_PTE_DPGAL_W.{e}").exists())
        table = weekly(path, product)
        table.to_csv(out / f"weekly-{name}.csv")
        print(f"{name}: {table.shape[0]} weeks, {table.shape[1]} areas, {table.index[0]} to {table.index[-1]}, {int(table.notna().sum().sum())} prices")
    price, spent = seds(source)
    price.to_csv(out / "seds-price.csv", index_label="year")
    spent.to_csv(out / "seds-spent.csv", index_label="year")
    tax = taxes(source / "fueltaxes.xlsx")
    tax.to_csv(out / "state-taxes.csv", index_label="month")
    print(f"State taxes: {len(tax)} dates, {tax.index[0]} to {tax.index[-1]}")
    for code, name in {"74714": "regular", "74715": "midgrade", "74716": "premium"}.items():
        table = monthly_cities(source, code)
        table.to_csv(out / f"monthly-cities-{name}.csv", index_label="month")
        print(f"BLS {name}: {table.shape[1]} metros, {table.index[0]} to {table.index[-1]}, {int(table.notna().sum().sum())} prices")
    for name, key in OTHER.items():
        s = history(source / f"{key}.xls")
        s.to_csv(out / f"other-{name}.csv", index_label="day", header=["value"])
        print(f"{name}: {len(s)} values, {s.index[0]} to {s.index[-1]}")
