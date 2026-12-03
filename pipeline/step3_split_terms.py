"""Step 3 - split into terms: documents table + one row per term. Deterministic code, no AI."""
from datetime import datetime

import pandas as pd

from .common import SPLIT_DIR, info, norm_text, slug, step, urls

DATE_FORMATS = [  # (format, precision) - first match wins
    ("%Y-%m-%d", "day"), ("%d-%b-%Y", "day"), ("%d %b %Y", "day"), ("%d %B %Y", "day"),
    ("%Y-%m", "month"), ("%b-%Y", "month"), ("%b %Y", "month"), ("%B %Y", "month"),
    ("%Y", "year"),
]
ISO = {"day": "%Y-%m-%d", "month": "%Y-%m", "year": "%Y"}
NO_TERM = {"", "-", "n/a", "none"}


def parse_date(raw):
    """-> (iso string, precision, day-1 suspect)."""
    if not raw:
        return "", "missing", False
    for fmt, precision in DATE_FORMATS:
        try:
            d = datetime.strptime(raw, fmt)
        except ValueError:
            continue
        return d.strftime(ISO[precision]), precision, precision == "day" and d.day == 1
    return "", "unparsed", False


def split_terms(cell):
    if norm_text(cell) in NO_TERM:
        return []
    return [t.strip() for t in cell.split(";") if t.strip()]


def run(df):
    step("Step 3 of 7 · Split documents into one row per term")
    docs = df.copy()

    parsed = docs["date"].map(parse_date)
    docs["date_iso"] = [p[0] for p in parsed]
    docs["date_precision"] = [p[1] for p in parsed]
    docs["date_day1_suspect"] = [p[2] for p in parsed]
    counts = docs["date_precision"].value_counts().to_dict()
    info(f"dates by precision: {counts}; day-1 (maybe month-only): {docs['date_day1_suspect'].sum()}")
    for _, r in docs[docs["date_precision"] == "unparsed"].iterrows():
        info(f"  could not parse date '{r['date']}' ({r['doc_id']})")

    docs["source_urls"] = docs["source"].map(lambda s: "\n".join(urls(s)))
    docs["n_sources"] = docs["source"].map(lambda s: len(urls(s)))

    terms = []
    for _, r in docs.iterrows():
        seen = set()
        for k, term in enumerate(split_terms(r["terminology"]), start=1):
            tid = f"{r['doc_id']}:{slug(term)}"
            while tid in seen:  # same term twice in one cell
                tid += "-2"
            seen.add(tid)
            terms.append({"term_id": tid, "doc_id": r["doc_id"], "term_order": k,
                          "term": term, "term_key": norm_text(term)})
    terms = pd.DataFrame(terms, columns=["term_id", "doc_id", "term_order", "term", "term_key"])

    docs["n_terms"] = docs["doc_id"].map(terms["doc_id"].value_counts()).fillna(0).astype(int)
    docs["has_term"] = docs["n_terms"] > 0
    # 'none' = marked "-" (checked, no term used); 'blank' = cell empty (maybe not filled in yet)
    docs["term_status"] = [
        "has_term" if n else ("blank" if t == "" else "none")
        for n, t in zip(docs["n_terms"], docs["terminology"])]
    info(f"{len(docs)} documents -> {len(terms)} terms "
         f"({terms['term_key'].nunique()} distinct after lowercasing)")
    for status, label in [("none", "marked '-' (no LoC term; kept for reference)"),
                          ("blank", "with EMPTY Terminology cell (gap?)")]:
        sel = docs[docs["term_status"] == status]
        if len(sel):
            info(f"{len(sel)} document(s) {label}: "
                 + "; ".join(f"{d} {t[:35]}" for d, t in zip(sel["doc_id"], sel["title"])))
    multi = docs[docs["n_terms"] > 1]
    info(f"{len(multi)} document(s) split into several terms: "
         + ", ".join(f"{d} ({n})" for d, n in zip(multi["doc_id"], multi["n_terms"])))

    SPLIT_DIR.mkdir(parents=True, exist_ok=True)
    docs.to_csv(SPLIT_DIR / "documents.csv", index=False)
    terms.to_csv(SPLIT_DIR / "terms.csv", index=False)
    info("written: data/3_split_terms/documents.csv, terms.csv")
    return docs, terms
