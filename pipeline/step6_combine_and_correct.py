"""Steps 6 and 7 - combine human data with AI suggestions, then apply human corrections.

Rules (the human sheet always wins over AI):
  date          sheet date, unless AI gives a consistent but more precise one (or shows a
                day-1 date is really month-only). Contradictions keep the sheet value and are flagged.
  type          sheet value; AI suggestion only where the sheet is empty.
  jurisdiction  sheet value; AI suggestion only where the sheet is empty.
Each final value has a `<field>_from` column saying where it came from.
"""
import json
from datetime import date

import pandas as pd

from .common import COMBINED_DIR, DATA, FINAL_DIR, ROOT, SNAPSHOTS_DIR, info, load_config, step
from .step3_split_terms import parse_date

# Document columns copied onto every term row (so plots need one table only).
DOC_COLS_ON_TERMS = ["title", "organisation", "authors", "jurisdiction", "jurisdiction_from",
                     "date", "date_precision", "date_from", "type", "type_from",
                     "definition", "components", "source_urls"]
PRECISION = {4: "year", 7: "month", 10: "day"}


def final_date(r):
    """-> (date, precision, from, conflicting AI value)."""
    h, hp, a = r["date_sheet_iso"], r["date_sheet_precision"], r["date_ai"]
    if not h and not a:
        return "", "missing", "none", ""
    if not h:
        return a, PRECISION[len(a)], "ai", ""
    if not a:
        return h, hp, "sheet", ""
    if r["date_day1_suspect"] and a == h[:7]:
        return a, "month", "ai (day 1 was month-only)", ""
    if a.startswith(h) and len(a) > len(h):
        return a, PRECISION[len(a)], "ai (refines sheet)", ""
    if h.startswith(a):
        return h, hp, "sheet", ""
    return h, hp, "sheet, AI disagrees", a


def combine_docs(docs, enrich, type_options):
    d = docs.rename(columns={"date": "date_sheet", "date_iso": "date_sheet_iso",
                             "date_precision": "date_sheet_precision",
                             "type": "type_sheet", "jurisdiction": "jurisdiction_sheet"})
    d = d.merge(enrich, on="doc_id", how="left").fillna({c: "" for c in enrich.columns})

    dates = d.apply(final_date, axis=1)
    d["date"], d["date_precision"], d["date_from"], d["date_ai_conflict"] = zip(*dates)

    def pick(sheet, ai, valid=None):
        if sheet:
            return sheet, ("sheet" if valid is None or sheet in valid else "sheet (not a dropdown option)")
        return (ai, "ai") if ai else ("", "none")

    d["type"], d["type_from"] = zip(*[pick(s, a, type_options or None)
                                      for s, a in zip(d["type_sheet"], d["type_ai"])])
    d["jurisdiction"], d["jurisdiction_from"] = zip(*[pick(s, a)
                                                      for s, a in zip(d["jurisdiction_sheet"], d["jurisdiction_ai"])])
    for f in ("date", "type", "jurisdiction"):
        info(f"{f}: " + ", ".join(f"{k} {v}" for k, v in d[f"{f}_from"].value_counts().items()))
    return d


def join_terms(terms, docs, coding):
    cols = ["doc_id"] + [c for c in DOC_COLS_ON_TERMS if c in docs.columns]
    t = terms.merge(docs[cols], on="doc_id", how="left")
    return t.merge(coding, on="term_id", how="left") if coding is not None else t


def load_corrections():
    path = ROOT / load_config()["human_corrections"]
    if not path.exists():
        return pd.DataFrame(columns=["id", "field", "value", "note"])
    ov = pd.read_csv(path, dtype=str, keep_default_na=False)
    return ov.apply(lambda c: c.str.strip())


def apply(table, key, ov):
    """Apply corrections whose id is in table[key]. Returns (table, set of used rows)."""
    table = table.copy()
    if "overridden_fields" not in table.columns:
        table["overridden_fields"] = ""
    used = set()
    for i, o in ov.iterrows():
        rows = table.index[table[key] == o["id"]]
        if not len(rows):
            continue
        used.add(i)
        field, value = o["field"], o["value"]
        if field not in table.columns or field in (key, "overridden_fields"):
            info(f"WARNING correction row {i + 2}: unknown or protected field '{field}' - skipped")
            continue
        if field == "date":
            value, precision, _ = parse_date(value)
            if precision in ("unparsed", "missing"):
                info(f"WARNING correction row {i + 2}: cannot read date '{o['value']}' - skipped")
                continue
            table.loc[rows, "date_precision"] = precision
        table.loc[rows, field] = value
        if f"{field}_from" in table.columns:
            table.loc[rows, f"{field}_from"] = "correction"
        table.loc[rows, "overridden_fields"] = table.loc[rows, "overridden_fields"].map(
            lambda s: ";".join(filter(None, [s, field])))
    return table, used


def changelog(new_terms):
    path = FINAL_DIR / "terms.csv"
    if not path.exists():
        info("first build - no previous version to compare against")
        return
    old = pd.read_csv(path, dtype=str, keep_default_na=False).set_index("term_id")
    new = new_terms.fillna("").astype(str).set_index("term_id")
    added = sorted(set(new.index) - set(old.index))
    removed = sorted(set(old.index) - set(new.index))
    common = new.index.intersection(old.index)
    cols = new.columns.intersection(old.columns)
    diff = new.loc[common, cols] != old.loc[common, cols]
    changes = [f"{t}.{c}" for t, c in diff.stack()[lambda s: s].index]
    new_cols = sorted(set(new.columns) - set(old.columns))
    lines = [f"terms added: {len(added)} {added[:10]}",
             f"terms removed: {len(removed)} {removed[:10]}",
             f"values changed: {len(changes)} {changes[:10]}"]
    if new_cols:
        lines.append(f"new columns: {new_cols}")
    for l in lines:
        info(l)
    with (DATA / "changelog.txt").open("a", encoding="utf-8") as f:
        f.write(f"--- {date.today()}\n" + "\n".join(lines) + "\n")


def run(docs, terms, enrich, coding):
    step("Step 6 of 7 · Combine human data with AI suggestions (before corrections)")
    opts_file = SNAPSHOTS_DIR / "dropdown_options.json"
    type_options = json.loads(opts_file.read_text()).get("type", []) if opts_file.exists() else []
    c_docs = combine_docs(docs, enrich, type_options)
    c_terms = join_terms(terms, c_docs, coding)
    COMBINED_DIR.mkdir(parents=True, exist_ok=True)
    c_docs.to_csv(COMBINED_DIR / "documents.csv", index=False)
    c_terms.to_csv(COMBINED_DIR / "terms.csv", index=False)
    info(f"data/6_combined/: documents.csv ({len(c_docs)} rows), terms.csv ({len(c_terms)} rows)")

    step("Step 7 of 7 · Apply human corrections -> final")
    ov = load_corrections()
    info(f"{len(ov)} correction(s) in {load_config()['human_corrections']}")
    f_docs, used_d = apply(c_docs, "doc_id", ov)
    f_terms = join_terms(terms, f_docs, coding)
    f_terms["overridden_fields"] = f_terms["doc_id"].map(f_docs.set_index("doc_id")["overridden_fields"])
    f_terms, used_t = apply(f_terms, "term_id", ov)
    for i in sorted(set(ov.index) - used_d - used_t):
        info(f"WARNING correction row {i + 2}: id '{ov.at[i, 'id']}' not found - not applied")

    changelog(f_terms)
    FINAL_DIR.mkdir(parents=True, exist_ok=True)
    f_docs.to_csv(FINAL_DIR / "documents.csv", index=False)
    f_terms.to_csv(FINAL_DIR / "terms.csv", index=False)
    info(f"data/7_final/: documents.csv ({len(f_docs)} rows), terms.csv ({len(f_terms)} rows)")
