"""Step 1 - read the manual sheet: pull the human sheet, clean it mechanically, snapshot it.

No AI. The sheet itself is never written to.
Two downloads of the same sheet:
  - CSV export   -> the cell values (exactly as displayed in Google Sheets)
  - Excel export -> the dropdown options (CSV cannot carry them)
"""
import csv
import io
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from datetime import date

import pandas as pd

from .common import ROOT, SNAPSHOTS_DIR, info, load_config, norm_text, step

# Sheet header -> internal column name. Several spellings may map to one name.
COLUMN_MAP = {
    "Title": "title",
    "Organisation": "organisation",
    "Jurisdiction": "jurisdiction",
    "Authors": "authors",
    "Date": "date",
    "Type": "type",
    "Teminology used": "terminology",
    "Terminology used": "terminology",
    "Actual definition": "definition",
    "Components": "components",
    "Legacy": "legacy",
    "Notes": "notes",
    "Source": "source",
}
REQUIRED = ["title", "terminology", "date", "source"]
DROPDOWNS_FILE = SNAPSHOTS_DIR / "dropdown_options.json"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}


def internal_name(header):
    header = header.strip()
    return COLUMN_MAP.get(header) or re.sub(r"[^a-z0-9]+", "_", header.lower()).strip("_") or "unnamed"


def export_url(src, fmt):
    url = f"https://docs.google.com/spreadsheets/d/{src['sheet_id']}/export?format={fmt}"
    return url + (f"&gid={src['gid']}" if fmt == "csv" else "")


def fetch(cfg):
    src = cfg["source"]
    if src.get("local_csv"):
        info(f"reading local file {src['local_csv']}")
        return (ROOT / src["local_csv"]).read_text(encoding="utf-8")
    info(f"downloading the '{src['tab']}' tab as CSV (cell values)")
    with urllib.request.urlopen(export_url(src, "csv"), timeout=60) as r:
        return r.read().decode("utf-8")


def col_index(letters):
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n - 1


def fetch_dropdowns(cfg, headers):
    """Read every dropdown (list validation) on the tab -> {column: [options]}."""
    src = cfg["source"]
    if src.get("local_csv"):
        info("local CSV in use - dropdown options unavailable, check skipped")
        return {}
    info("downloading the sheet as Excel to read its dropdown options")
    with urllib.request.urlopen(export_url(src, "xlsx"), timeout=60) as r:
        z = zipfile.ZipFile(io.BytesIO(r.read()))

    # Find which worksheet file inside the Excel package is our tab.
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rid = next((s.get(f"{{{NS['r']}}}id") for s in wb.iterfind("m:sheets/m:sheet", NS)
                if s.get("name") == src["tab"]), None)
    target = next((r.get("Target") for r in rels if r.get("Id") == rid), None)
    if not target:
        raise SystemExit(f"ERROR: tab '{src['tab']}' not found in the spreadsheet")
    ws = ET.fromstring(z.read("xl/" + target.lstrip("/").removeprefix("xl/")))

    options = {}
    for dv in ws.iterfind(".//m:dataValidation", NS):
        if dv.get("type") != "list":
            continue  # e.g. the Date column's "must be a date" rule
        formula = (dv.findtext("m:formula1", default="", namespaces=NS) or "").strip()
        for ref in dv.get("sqref", "").split():
            letters = re.match(r"[A-Z]+", ref).group()
            i = col_index(letters)
            name = internal_name(headers[i]) if i < len(headers) else letters
            if formula.startswith('"') and formula.endswith('"'):
                options[name] = [o.strip() for o in formula[1:-1].split(",") if o.strip()]
            else:
                info(f"NOTE: dropdown in column {letters} takes its options from a cell range "
                     f"({formula}) - not supported yet, skipped")
    for name, opts in options.items():
        info(f"dropdown '{name}': {len(opts)} options read from the sheet")
    return options


def clean(raw_csv):
    df = pd.read_csv(io.StringIO(raw_csv), dtype=str, keep_default_na=False)
    df.columns = [c.strip() for c in df.columns]

    # Drop unnamed columns that are entirely empty (sheet padding).
    for c in list(df.columns):
        if (c == "" or c.startswith("Unnamed")) and (df[c].str.strip() == "").all():
            df = df.drop(columns=c)

    for c in df.columns:
        if c not in COLUMN_MAP:
            info(f"NOTE: new column in sheet '{c}' -> kept as '{internal_name(c)}'")
    df = df.rename(columns={c: internal_name(c) for c in df.columns})

    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise SystemExit(f"ERROR: sheet is missing required column(s): {missing}")

    df = df.apply(lambda col: col.str.strip())
    before = len(df)
    df = df[(df != "").any(axis=1)]
    df.insert(0, "sheet_row", df.index + 2)  # row number as seen in Google Sheets (row 1 = header)
    df = df.reset_index(drop=True)
    info(f"{len(df)} non-empty rows ({before - len(df)} empty rows dropped)")
    return df


def check_dropdowns(df, dropdowns):
    """Warn about values that are not one of their column's dropdown options."""
    for col, opts in dropdowns.items():
        if col not in df.columns:
            continue
        filled = df[df[col] != ""]
        info(f"'{col}' filled in for {len(filled)} of {len(df)} rows")
        bad = filled[~filled[col].isin(opts)]
        for value, rows in bad.groupby(col):
            sheet_rows = ", ".join(str(r) for r in rows["sheet_row"])
            info(f"WARNING '{col}' value '{value}' is not a dropdown option "
                 f"({len(rows)} rows; sheet rows {sheet_rows})")


def report(df, dropdowns):
    placeholder = df["title"].str.lower().str.startswith("(placeholder")
    info(f"{placeholder.sum()} placeholder row(s) - will be skipped downstream")
    check_dropdowns(df, dropdowns)
    real = df[~placeholder]
    for col, label in [("source", "no source"), ("date", "no date")]:
        empty = real[real[col] == ""]
        if len(empty):
            info(f"{len(empty)} row(s) with {label}: "
                 + "; ".join(t[:50] for t in empty["title"]))
    dup = real[real["title"].map(norm_text).duplicated(keep=False)]
    if len(dup):
        info(f"WARNING duplicate titles: {sorted(set(dup['title']))}")


def snapshot(df, dropdowns):
    SNAPSHOTS_DIR.mkdir(parents=True, exist_ok=True)
    if dropdowns:  # latest dropdown options, for later steps (e.g. the AI step)
        DROPDOWNS_FILE.write_text(json.dumps(dropdowns, indent=2, ensure_ascii=False) + "\n")
    previous = sorted(SNAPSHOTS_DIR.glob("compilation_*.csv"))
    new_csv = df.to_csv(index=False)
    if previous and previous[-1].read_text(encoding="utf-8") == new_csv:
        info(f"sheet unchanged since {previous[-1].name} - no new snapshot written")
        return
    path = SNAPSHOTS_DIR / f"compilation_{date.today()}.csv"
    path.write_text(new_csv, encoding="utf-8")
    info(f"snapshot saved: {path.relative_to(ROOT)}")


def run():
    step("Step 1 of 7 · Read the manual sheet")
    cfg = load_config()
    raw = fetch(cfg)
    headers = next(csv.reader(io.StringIO(raw)))
    df = clean(raw)
    dropdowns = fetch_dropdowns(cfg, headers)
    report(df, dropdowns)
    snapshot(df, dropdowns)
    return df
