"""Stable document IDs, assigned automatically - nobody types them.

The ID list (data/2_document_ids/doc_ids.csv) remembers every document ever seen.
Each sheet row is matched to a known document by, in order:
  1. same normalised title
  2. same first source URL            (title was edited)
  3. title >= 85% similar, unique     (small wording / typo fix)
otherwise it gets a new ID. IDs are never reused or renumbered.
"""
from datetime import date
from difflib import SequenceMatcher

import pandas as pd

from .common import IDS_DIR, info, norm_text, step, url_key, urls

REGISTRY = IDS_DIR / "doc_ids.csv"
LOG = IDS_DIR / "id_log.txt"
FUZZY_MIN = 0.85
COLS = ["doc_id", "title_key", "source_key", "last_title", "first_seen", "last_seen", "status"]


def first_url_key(source):
    u = urls(source)
    return url_key(u[0]) if u else ""


def load_registry():
    if REGISTRY.exists():
        return pd.read_csv(REGISTRY, dtype=str, keep_default_na=False)
    return pd.DataFrame(columns=COLS)


def assign(df):
    """Return df with a doc_id column; updates the registry on disk."""
    step("Step 2 of 7 · Match each document to its stable ID")
    today = str(date.today())
    reg = load_registry()
    log = []
    taken = set()
    ids = [""] * len(df)

    rows = [(i, norm_text(r.title), first_url_key(r.source), r.title)
            for i, r in enumerate(df.itertuples())
            if not r.title.lower().startswith("(placeholder")]

    def claim(i, reg_idx, how, title):
        doc_id = reg.at[reg_idx, "doc_id"]
        ids[i] = doc_id
        taken.add(doc_id)
        if how != "title":
            log.append(f"{doc_id}: matched by {how}: '{reg.at[reg_idx, 'last_title'][:60]}' -> '{title[:60]}'")
        if reg.at[reg_idx, "status"] == "missing":
            log.append(f"{doc_id}: reappeared in sheet")

    # Pass 1: exact title. Pass 2: source URL. Pass 3: fuzzy title.
    for how in ("title", "source URL", "similar title"):
        for i, tkey, skey, title in rows:
            if ids[i]:
                continue
            free = reg[~reg["doc_id"].isin(taken)]
            label = how
            if how == "title":
                hit = free.index[free["title_key"] == tkey]
            elif how == "source URL":
                hit = free.index[(free["source_key"] == skey) & (skey != "")]
            else:
                scores = {j: SequenceMatcher(None, tkey, free.at[j, "title_key"]).ratio()
                          for j in free.index}
                hit = [j for j, s in scores.items() if s >= FUZZY_MIN]
                if len(hit) == 1:
                    label = f"similar title ({scores[hit[0]]:.0%})"
            if len(hit) == 1:
                claim(i, hit[0], label, title)
            elif len(hit) > 1:
                log.append(f"AMBIGUOUS ({label}) for '{title[:60]}' - treated as new")

    # Anything still unmatched is a new document.
    next_n = 1 + max([int(d[1:]) for d in reg["doc_id"]] or [0])
    for i, tkey, skey, title in rows:
        if not ids[i]:
            doc_id = f"D{next_n:04d}"
            next_n += 1
            ids[i] = doc_id
            taken.add(doc_id)
            reg.loc[len(reg)] = [doc_id, tkey, skey, title, today, today, "active"]
            log.append(f"{doc_id}: NEW '{title[:70]}'")

    # Refresh registry entries for everything seen; mark the rest missing.
    for i, tkey, skey, title in rows:
        j = reg.index[reg["doc_id"] == ids[i]][0]
        reg.loc[j, ["title_key", "source_key", "last_title", "last_seen", "status"]] = \
            [tkey, skey or reg.at[j, "source_key"], title, today, "active"]
    gone = (~reg["doc_id"].isin(taken)) & (reg["status"] == "active")
    for d in reg.loc[gone, "doc_id"]:
        log.append(f"{d}: MISSING from sheet (ID kept, never reused)")
    reg.loc[gone, "status"] = "missing"

    IDS_DIR.mkdir(parents=True, exist_ok=True)
    reg.sort_values("doc_id").to_csv(REGISTRY, index=False)
    new = sum("NEW" in l for l in log)
    info(f"{len(rows)} documents: {len(rows) - new} known, {new} new")
    others = [l for l in log if "NEW" not in l]
    for l in others:
        info(l)
    if log:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(f"--- {today}\n" + "\n".join(log) + "\n")

    out = df.copy()
    out.insert(0, "doc_id", ids)
    return out[out["doc_id"] != ""].reset_index(drop=True)
