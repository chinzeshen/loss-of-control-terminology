"""Generate the Corpus EDA Report using only the Python standard library."""
import argparse
import csv
import hashlib
from collections import Counter, defaultdict
from html import escape
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/7_final"
PLAIN = "loss of control"


CODES_LONG = ROOT / "data/5_ai_coding/codes_long.csv"


def read_table(name):
    with (DATA / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def uncoded_pairs():
    """(term_id, dimension) pairs the coding step has not scored yet (blank score, not N/A).

    In the final table both "N/A" and "not coded yet" are blank; only the coding step's
    long table tells them apart.
    """
    if not CODES_LONG.exists():
        return set()
    with CODES_LONG.open(encoding="utf-8-sig", newline="") as stream:
        return {(r["term_id"], r["dimension"]) for r in csv.DictReader(stream) if not r["score"].strip()}


def table(headers, rows, shades=None):
    def cell(value, share):
        style = "" if share is None else (
            f' style="background:rgba(41,109,153,{0.08 + 0.36 * share:.2f})"'
        )
        return f"<td{style}>{escape(str(value))}</td>"

    head = "".join(f"<th scope='col'>{escape(str(h))}</th>" for h in headers)
    if shades is None:
        shades = [[None] * len(headers) for _ in rows]
    body = "".join("<tr>" + "".join(cell(value, share) for value, share in zip(row, row_shades))
                   + "</tr>" for row, row_shades in zip(rows, shades))
    return f"<div class='scroll'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def jurisdiction_bars(counts, regions, total):
    rows = []
    for region in regions:
        count = counts[region]
        share = count / total if total else 0
        tone = "unknown" if region == "Unknown" else "uk" if region == "UK" else ""
        rows.append(
            f'<div class="bar share {tone}"><span>{escape(region)}</span>'
            f'<div class="track"><div style="width:{share:.2%}"></div></div>'
            f'<strong>{count}/{total} ({share:.1%})</strong></div>'
        )
    return "".join(rows)

def bars(counts, scale):
    return "".join(
        f'<div class="bar"><span>{escape(str(label))}</span>'
        f'<div class="track"><div style="width:{100 * n / max(scale, 1):.2f}%"></div></div>'
        f'<strong>{n}</strong></div>'
        for label, n in counts
    )


def section(number, title, figures, note):
    return (
        f'<section id="figure-{number}"><h2>{number}. {title}</h2>{figures}'
        f'<aside><strong>How to read it</strong><p>{note}</p></aside></section>'
    )


def build_report(documents, terms, uncoded=frozenset()):
    docs = {row["doc_id"]: row for row in documents}
    if len(docs) != len(documents) or len({r["term_id"] for r in terms}) != len(terms):
        raise ValueError("Duplicate document or term ID")
    by_doc = defaultdict(list)
    by_phrase = defaultdict(set)
    for term in terms:
        if term["doc_id"] not in docs:
            raise ValueError(f"Unknown document {term['doc_id']}")
        by_doc[term["doc_id"]].append(term)
        by_phrase[term["term_key"]].add(term["doc_id"])
    if any(len(by_doc[key]) != int(row["n_terms"]) for key, row in docs.items()):
        raise ValueError("Term counts do not match document table")

    groups = defaultdict(list)
    for row in documents:
        groups[row["type"].strip() or "Unknown type"].append(row)
    groups = dict(sorted(groups.items(), key=lambda item: (-len(item[1]), item[0])))
    years = Counter(r["date"][:4] or "Undated" for r in documents)
    regions = Counter(r["jurisdiction"].strip() or "Unknown" for r in documents)
    region_order = sorted(regions, key=lambda value: (value == "Unknown", value))
    matrix = []
    for group, rows in groups.items():
        counts = Counter(r["jurisdiction"].strip() or "Unknown" for r in rows)
        matrix.append([group, *(counts[k] for k in region_order), len(rows)])
    matrix.append(["All documents", *(regions[k] for k in region_order), len(documents)])
    matrix_shades = [[None, *(n / row[-1] for n in row[1:-1]), None] for row in matrix]
    regulation = Counter(r["jurisdiction"].strip() or "Unknown"
                         for r in documents if r["type"].strip().casefold() == "regulation")
    regulation_total = sum(regulation.values())
    chart_order = sorted((k for k in region_order if k != "Unknown"),
                         key=lambda k: (-regions[k], k)) + ["Unknown"]
    figures = [section(1, "Corpus coverage",
        "<h3>Documents by publication year</h3>" + bars(sorted(years.items()), max(years.values()))
        + "<h3>Jurisdiction across all documents</h3>"
        + jurisdiction_bars(regions, chart_order, len(documents))
        + "<h3>Jurisdiction among regulations</h3>"
        + jurisdiction_bars(regulation, chart_order, regulation_total)
        + "<h3>Document type × jurisdiction</h3>"
        + table(["Document type", *region_order, "Total"], matrix, matrix_shades),
        f"The largest publication-year group is {max(years, key=years.get)} ({max(years.values())} documents). "
        f"Jurisdiction is unknown for {regions['Unknown']} of {len(documents)}. "
        f"The regulation view uses its own denominator of {regulation_total}, including "
        f"{regulation['Unknown']} with unknown jurisdiction. Both bar charts use a 0–100% scale. "
        "UK is highlighted in teal and Unknown in gray. Darker table cells indicate a larger share "
        "of that document type. Year counts describe the collected sources.")]

    def document_link(key):
        return f'<a href="#evidence-{escape(key)}">{escape(key)} · {escape(docs[key]["title"])}</a>'

    def evidence_table(headers, rows):
        head = "".join(f"<th scope='col'>{escape(h)}</th>" for h in headers)
        body = "".join("<tr>" + "".join(f"<td>{value}</td>" for value in row) + "</tr>" for row in rows)
        return f"<div class='scroll'><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"

    missingness = []
    for key, row in docs.items():
        statuses = [
            ("Recorded", "present") if row[field].strip() else ("Missing", "missing")
            for field in ("date", "jurisdiction", "type", "definition", "components")
        ]
        term_status = {"has_term": ("Recorded", "present"), "none": ("Marked no term", "marked"),
                       "blank": ("Missing", "missing")}[row["term_status"]]
        statuses.insert(3, term_status)
        gap_count = sum(tone == "missing" for _, tone in statuses)
        cells = [f'<span class="status {tone}">{label}</span>' for label, tone in statuses]
        missingness.append((gap_count, key, [document_link(key), *cells, str(gap_count)]))
    missingness.sort(key=lambda entry: (-entry[0], entry[1]))
    missingness_map = (
        '<h3 id="missingness">Document-level missingness map</h3>'
        '<p>All documents, ordered by missing field count. A no-term marker is a recorded response. '
        'Date, jurisdiction, and type use the final merged values.</p>'
        + evidence_table(["Document", "Date", "Jurisdiction", "Type", "Terminology",
                          "Definition", "Components", "Missing fields"],
                         [cells for _, _, cells in missingness])
    )

    extraction = []
    wording = []
    extraction_shades = []
    wording_shades = []
    categories = ["Plain phrase only", "Other wording only", "Both", "No captured wording"]
    for group, rows in groups.items():
        n = len(rows)
        counts = Counter(r["term_status"] for r in rows)
        extracted = [counts["has_term"], counts["none"], counts["blank"],
                     sum(bool(r["definition"].strip()) for r in rows),
                     sum(bool(r["components"].strip()) for r in rows)]
        extraction.append([group, *(f"{value}/{n}" for value in extracted)])
        extraction_shades.append([None, *(value / n for value in extracted)])
        evidence = [[] for _ in categories]
        for row in rows:
            key = row["doc_id"]
            phrases = {term["term_key"] for term in by_doc[key]}
            category = 2 if PLAIN in phrases and len(phrases) > 1 else (
                0 if PLAIN in phrases else 1 if phrases else 3
            )
            evidence[category].append(key)
        wording.append([group, *(f"{len(ids)} · {', '.join(ids)}" if ids else "0" for ids in evidence), n])
        wording_shades.append([None, *(len(ids) / n for ids in evidence), None])
    figures.append(section(2, "Extraction coverage",
        table(["Document type", "Terminology captured", "Marked as no term", "Terminology cell empty",
               "Definition captured", "Components captured"], extraction, extraction_shades) + missingness_map,
        f"Definitions are captured for {sum(bool(r['definition'].strip()) for r in documents)} "
        f"of {len(documents)} documents. Each fraction uses all documents of that type. "
        "Darker shading means a higher fraction within the document type. Marked as no term means "
        "the terminology cell contains a no-term marker such as a dash, N/A, or none. Terminology cell "
        "empty means no entry was recorded, so the source may still need review."))

    phrases = sorted(((phrase, len(ids)) for phrase, ids in by_phrase.items()), key=lambda pair: (-pair[1], pair[0]))
    recurring = [(phrase, count) for phrase, count in phrases if count > 1]
    per_doc = Counter(len(rows) for rows in by_doc.values())
    figures.append(section(3, "Wording frequency and concentration",
        "<h3>Repeated phrases by distinct document count</h3>"
        + bars(recurring, max((count for _, count in recurring), default=1))
        + "<h3>Documents by number of recorded terms</h3>"
        + bars([(f"{n} terms", count) for n, count in sorted(per_doc.items())], max(per_doc.values())),
        f"{sum(count == 1 for _, count in phrases)} of {len(phrases)} normalized phrases occur in just one "
        "document. A source may appear under several phrases. The lower chart shows how concentrated the term records are."))

    figures.append(section(4, "Wording by document type",
        table(["Document type", *categories, "Total"], wording, wording_shades),
        "Every document appears in one cell. Darker shading indicates a larger share of the document type. The IDs let you inspect the underlying rows. Other wording "
        "includes synonyms, qualified phrases and adjacent concepts. Read the source text before treating "
        "the distinction as a difference in conceptual precision."))

    phrase_rows = []
    for phrase, count in phrases:
        instances = []
        for key in sorted(by_phrase[phrase]):
            exact = dict.fromkeys(r["term"] for r in by_doc[key] if r["term_key"] == phrase)
            instances.append(f'{document_link(key)} · {escape(" / ".join(exact))}')
        phrase_rows.append([escape(phrase), str(count), "<br>".join(instances)])

    pair_documents = defaultdict(list)
    for key, captured in sorted(by_doc.items()):
        keys = sorted({r["term_key"] for r in captured})
        for pair in combinations(keys, 2):
            pair_documents[pair].append(key)
    pair_rows = [
        [escape(first), escape(second), str(len(keys)), "<br>".join(map(document_link, keys))]
        for (first, second), keys in sorted(pair_documents.items(), key=lambda item: (-len(item[1]), item[0]))
    ]
    multi = [
        [document_link(key), "<br>".join(map(escape, dict.fromkeys(r["term"] for r in captured)))]
        for key, captured in sorted(by_doc.items()) if len({r["term_key"] for r in captured}) > 1
    ]
    figures.append(section(5, "Exact wording and co-occurrence",
        "<h3>All normalized phrases and exact wording by source</h3>"
        + evidence_table(["Normalized phrase", "Documents", "Document and exact wording as recorded"], phrase_rows)
        + "<h3>Phrase pairs found in the same document</h3>"
        + evidence_table(["Phrase A", "Phrase B", "Shared documents", "Sources"], pair_rows)
        + "<h3>All documents with multiple distinct formulations</h3>"
        + evidence_table(["Document", "All formulations as recorded"], multi),
        f"The first table includes all {len(phrases)} normalized phrases. The last table includes the "
        f"{len(multi)} documents with two or more distinct recorded formulations. The pair table links "
        "every observed pair to the documents where it occurs. A source with five formulations contributes "
        "ten pairs. Use the linked evidence to check whether a pair represents an explicit conceptual contrast."))

    # Dimensions are the "X vs Y" columns (the same rule as the notebook), wherever they sit.
    dimensions = [column for column in (terms[0] if terms else {}) if " vs " in column]
    score_rows = []
    for dimension in dimensions:
        scores = Counter(float(r[dimension]) for r in terms if r[dimension].strip() not in ("", "N/A"))
        if any(value not in range(-5, 6) for value in scores):
            raise ValueError(f"Unexpected score for {dimension}")
        cells = [f'<td style="background:rgba(41,109,153,{0.40 * scores[value] / max(1, max(scores.values(), default=0)):.2f})">'
                 f'{scores[value]}</td>' for value in range(-5, 6)]
        blank = [r for r in terms if r[dimension].strip() in ("", "N/A")]
        pending = sum((r["term_id"], dimension) in uncoded for r in blank)
        na = len(blank) - pending
        score_rows.append(f'<tr><th scope="row">{escape(dimension)}</th>' + "".join(cells)
                          + f'<td class="na">{na}</td><td>{pending}</td>'
                          + f'<td>{sum(scores.values())}/{len(terms)}</td></tr>')
    headings = "".join(f'<th scope="col">{value:+d}</th>' if value else '<th scope="col">0</th>'
                       for value in range(-5, 6))
    figures.append(section(6, "Score distributions and coding coverage",
        '<div class="scroll"><table><thead><tr><th scope="col">Dimension</th>'
        + headings + '<th scope="col" class="na">N/A</th><th scope="col">Not coded yet</th>'
        '<th scope="col">Scored</th></tr></thead><tbody>'
        + "".join(score_rows) + "</tbody></table></div>",
        "Each score cell counts term records. Blue intensity compares bins within a row. "
        "Zero means balanced or mixed. N/A means the coder judged the dimension not applicable or not "
        "addressed. Not coded yet counts terms still waiting for the AI coding step (for example, terms "
        "from newly added documents). Check the scored denominator before comparing the shapes of the distributions."))

    evidence = []
    for key, row in docs.items():
        fields = []
        for heading, field in [("Terminology", "terminology"), ("Definition", "definition"),
                               ("Components", "components"), ("Notes", "notes"), ("Source", "source")]:
            value = row[field]
            if value.strip():
                rendered = "\n".join(escape(line.rstrip()) for line in value.split("\n"))
                fields.append(f'<dt>{heading}</dt><dd>{rendered}</dd>')
        term_list = " • ".join(r["term"] for r in by_doc[key])
        evidence.append(f'<article id="evidence-{escape(key)}"><h3>{escape(key)} · {escape(row["title"])}</h3>'
                        f'<p>{escape(" · ".join(filter(None, (row["organisation"], row["date"], row["type"], row["jurisdiction"]))))}</p>'
                        f'<p><strong>Term records</strong> {escape(term_list) if term_list else "None captured"}</p>'
                        f'<dl>{"".join(fields)}</dl></article>')
    figures.append('<section id="evidence"><h2>Document evidence register</h2>'
                   '<p>All final document records are included. Text fields reproduce the local compilation '
                   'as stored. They may contain original quotations, summaries, or translations. '
                   'Blank fields are omitted. Consult the listed source to verify provenance or recover missing passages.</p>'
                   + "".join(evidence) + "</section>")

    fingerprints = " · ".join(f"{name} {hashlib.sha256((DATA / name).read_bytes()).hexdigest()[:12]}"
                             for name in ("documents.csv", "terms.csv"))
    nav = " ".join(f'<a href="#figure-{n}">Figure {n}</a>' for n in range(1, 7)) + ' <a href="#evidence">Document evidence</a>'
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Corpus EDA Report</title><style>
* {{box-sizing:border-box}} body {{font:16px/1.55 system-ui,sans-serif;background:#f3f6f8;color:#182a38;margin:0}}
main {{max-width:1180px;margin:auto;padding:30px 20px}} h1 {{font-size:clamp(2rem,6vw,3.8rem);line-height:1.07;margin-bottom:.3em}}
h2 {{margin-top:0}} h3 {{font-size:1rem;margin-top:1.5em}} nav {{display:flex;flex-wrap:wrap;gap:14px}}
a {{color:#195779}} section {{background:white;padding:clamp(14px,4vw,36px);margin:24px 0;border:1px solid #d5e0e7;border-radius:12px}}
aside {{margin-top:22px;background:#edf5f8;padding:14px 18px;border-left:4px solid #277194}}
aside p {{margin:.3em 0 0}} .scroll {{overflow:auto}} table {{width:100%;border-collapse:collapse;font-size:.9rem}}
th,td {{padding:.55em .7em;border-bottom:1px solid #e0e8ed;text-align:left;vertical-align:top}}
thead {{background:#ebf1f5}} .bar {{display:grid;grid-template-columns:minmax(120px,2fr) minmax(40px,3fr) 2rem;align-items:center;gap:10px;margin:.45em 0}}
.track {{height:12px;background:#eaf0f3;border-radius:3px}} .track div {{height:100%;background:#286d96;border-radius:3px}}
.na {{background:#f2e5d0;border-left:3px solid white}} article {{border-top:1px solid #d5e0e7;margin-top:1.2em}} dt {{font-weight:700;margin-top:.7em}} dd {{white-space:pre-wrap;overflow-wrap:anywhere;margin-left:0}}
.bar.share {{grid-template-columns:minmax(90px,1fr) minmax(50px,3fr) 8rem}} .bar.uk .track div {{background:#147b72}} .bar.unknown .track div {{background:#6b7280}}
.status {{display:inline-block;padding:.12em .45em;border-radius:4px;white-space:nowrap}} .status.present {{background:#dcebed;color:#214b50}} .status.missing {{background:#fae3d6;color:#783c24}} .status.marked {{background:#efebd8;color:#57502b}}
footer {{font-size:.85rem;color:#495d6c}}
</style><main><header><h1>Corpus EDA Report</h1>
<p>Exploratory data analysis of loss-of-control terminology · {len(documents)} documents · {len(terms)} term records</p>
<nav aria-label="Figures">{nav}</nav></header>
{''.join(figures)}
<footer>Sources · final corpus tables · SHA-256 prefixes: {escape(fingerprints)}</footer>
</main></html>"""


DEFAULT_OUTPUT = ROOT / "docs/corpus_eda_report.html"


def write_report(output=DEFAULT_OUTPUT):
    """Build the report from the final tables and write it. Also called by the pipeline's last step."""
    output = Path(output)
    output.write_text(build_report(read_table("documents.csv"), read_table("terms.csv"), uncoded_pairs()),
                      encoding="utf-8")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(write_report(args.output).resolve())


if __name__ == "__main__":
    main()
