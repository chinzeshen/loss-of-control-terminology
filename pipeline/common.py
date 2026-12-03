"""Shared helpers: paths, config, progress printing, text normalisation."""
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SNAPSHOTS_DIR = DATA / "1_manual_snapshots"  # dated copies of the hand-compiled sheet
IDS_DIR = DATA / "2_document_ids"            # which ID belongs to which document
SPLIT_DIR = DATA / "3_split_terms"           # one row per term (plain code)
ENRICH_DIR = DATA / "4_ai_enrichment"        # AI: exact date, Type, jurisdiction per document
CODING_DIR = DATA / "5_ai_coding"            # AI: Appendix C dimension scores per term
COMBINED_DIR = DATA / "6_combined"           # everything merged, before human corrections
FINAL_DIR = DATA / "7_final"                 # after human corrections - use for plots


def load_config():
    return yaml.safe_load((ROOT / "config.yaml").read_text())


def step(msg):
    print(f"\n=== {msg}")


def info(msg):
    print(f"    {msg}")


def norm_text(s):
    """Lowercase and collapse whitespace, for matching (never for display)."""
    return re.sub(r"\s+", " ", str(s)).strip().lower()


URL_RE = re.compile(r"https?://\S+")


def urls(s):
    return URL_RE.findall(str(s))


def url_key(u):
    """Normalise a URL for matching: no scheme, no www., no trailing slash."""
    u = re.sub(r"^https?://", "", u.strip().lower())
    u = re.sub(r"^www\.", "", u)
    return u.split("#")[0].rstrip("/")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", norm_text(s)).strip("-")[:60] or "x"
