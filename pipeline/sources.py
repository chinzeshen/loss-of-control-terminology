"""Download a document's source and turn it into a short text excerpt for the AI step.

PDFs: built-in metadata (creation date, title) + text of the first pages.
Web pages: visible text + date-related <meta> tags.
Each URL is downloaded once and saved under data/4_ai_enrichment/sources/.
Downloaded content is only parsed as data - never executed.
"""
import io
import json
import re
import urllib.request
from html.parser import HTMLParser

from .ai import key
from .common import ENRICH_DIR

SOURCES_DIR = ENRICH_DIR / "sources"
PDF_PAGES = 10
MAX_CHARS = 30_000
MAX_BYTES = 40_000_000
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; research-pipeline/1.0)"}


class _Text(HTMLParser):
    """Visible text + <meta> tags that mention a date/time."""
    SKIP = {"script", "style", "noscript", "svg", "nav", "footer", "header"}

    def __init__(self):
        super().__init__()
        self.parts, self.meta, self._skip = [], {}, 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        if tag == "meta":
            a = dict(attrs)
            name = (a.get("name") or a.get("property") or a.get("itemprop") or "").lower()
            if re.search(r"date|time|published|issued|created|modified", name) and a.get("content"):
                self.meta[name] = a["content"][:100]

    def handle_endtag(self, tag):
        if tag in self.SKIP and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(data.strip())


def _pdf(raw):
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(raw))
    meta = {k.lstrip("/").lower(): str(v)[:100] for k, v in (reader.metadata or {}).items()
            if k.lstrip("/").lower() in ("creationdate", "moddate", "title", "author")}
    pages = [p.extract_text() or "" for p in reader.pages[:PDF_PAGES]]
    note = f"PDF, first {min(PDF_PAGES, len(reader.pages))} of {len(reader.pages)} pages"
    return "\n".join(pages), meta, note


def _html(raw, charset):
    p = _Text()
    p.feed(raw.decode(charset or "utf-8", errors="replace"))
    return "\n".join(p.parts), p.meta, "web page text"


def fetch(url):
    """Return {status, kind, meta, text}. Cached on disk per URL."""
    path = SOURCES_DIR / f"{key(url)}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    rec = {"url": url, "status": "ok", "kind": "", "meta": {}, "text": ""}
    try:
        req = urllib.request.Request(url, headers=HEADERS)
        with urllib.request.urlopen(req, timeout=45) as r:
            raw = r.read(MAX_BYTES)
            ctype = r.headers.get_content_type()
            charset = r.headers.get_content_charset()
        if ctype == "application/pdf" or raw[:5] == b"%PDF-":
            text, meta, kind = _pdf(raw)
        else:
            text, meta, kind = _html(raw, charset)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if len(text) < 200:
            rec["status"] = "inaccessible: page has almost no readable text (blocked or needs JavaScript)"
        full = len(text)
        if full > MAX_CHARS:
            text = text[:MAX_CHARS]
            kind += f", excerpt {MAX_CHARS:,} of {full:,} characters"
        rec.update(kind=kind, meta=meta, text=text)
    except Exception as e:  # network errors, HTTP 403/404, unreadable PDFs ...
        rec["status"] = f"inaccessible: {type(e).__name__}: {str(e)[:150]}"
        return rec  # not saved: retried on the next run
    SOURCES_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return rec
