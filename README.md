# Loss of Control terminology

How do regulators, AI companies, governments, academics and think tanks talk about **"loss of control" of AI**?
This project collects documents that use the term (or a close variant), breaks each one down into the exact
terms it uses, and places every term on a set of conceptual dimensions, so the conceptualisations can be
compared across **jurisdictions** and **over time**.

---

## 1. What it does

### From a hand-compiled list to plots

The pipeline is built in layers, and each layer stays separate from the others:

1. **A human-compiled sheet.** Researchers collect the documents by hand in a Google Sheet
   ("Manual Loss of Control Compilation"): title, organisation, jurisdiction, date, document type, the exact
   LoC terminology used, the definition, its components, and quotes. This sheet is kept free of any AI
   involvement, and the pipeline only ever *reads* it.
2. **Automatic structuring.** Every document gets a stable ID automatically. A document that uses several
   terms (for example "passive loss of control" and "active loss of control") is split into one row per term,
   because the **term** is the unit of analysis. Dates are parsed together with how precise they are
   (year, month or day).
3. **AI enrichment.** An AI reads each document's source (the first pages of the PDF, or the web page) and
   *suggests* what is missing or imprecise: the exact publication date, the document type (from the sheet's own
   dropdown categories) and the jurisdiction. Every suggestion comes with a supporting quote and a confidence level.
4. **AI coding.** Each term is scored on the dimensions defined by the researchers in their codebook
   (Appendix C of the project's working document), each running from one pole to the other:

   | Dimension | +5 | −5 |
   |---|---|---|
   | Severe vs not severe | severe | not severe |
   | Irreversible vs reversible | irreversible | reversible |
   | Model-centric vs system-centric | losing control *of the AI* | losing control *of the system/domain we protect* |
   | One-off event vs systemic/structural impact | one-off event | systemic/structural |
   | Concrete vs abstract | concrete | abstract |
   | Real-world vs benchmark measurement | real-world | benchmark |
   | Fast vs slow | fast | slow |
   | Done by AIs themselves vs done by humans misusing AIs | AI itself | human misuse |
   | Capabilities vs propensities | capabilities | propensities |

   0 means balanced or mixed. **N/A** means the dimension does not apply or is not addressed; it is kept
   separate from 0. Each score has a written justification and a quote. The coding is done "blind": the
   coder sees only the codebook and the term's material, never the researchers' expectations.
5. **Merge, with the human always winning.** AI suggestions only fill empty cells or make a date more precise.
   When the AI contradicts the sheet, the sheet's value is kept and the disagreement is flagged for a person
   to check. Every value records where it came from (`sheet`, `ai`, `ai (refines sheet)`, `sheet, AI disagrees`,
   `correction`, ...).
6. **Human corrections** can override anything at the very end, without touching the original sheet.
7. **Plots.** The final table (one row per term) feeds an interactive notebook.

Categories and dimensions are not built into the code. The document types come from the sheet's dropdown and
the dimensions come from the codebook document, so adding a category or a dimension there is all it takes;
the next run picks it up. AI answers are stored and reused, so a rerun only redoes what actually changed.

### Corpus overview report

Alongside the plots, the pipeline writes an exploratory overview of the whole collection,
[`docs/corpus_eda_report.html`](docs/corpus_eda_report.html): which document types and jurisdictions are
covered, where extracted evidence is still missing, which wordings recur and co-occur, and how the coding
scores are distributed (with N/A and "not coded yet" shown separately from the scores). Every figure links
back to an evidence register of the underlying documents.

Start with corpus coverage and the document-level missingness map. Each row in the map links to
its evidence entry. A blank extraction field is a place to review the source, and a no-term marker
means the terminology field has a recorded response. Continue with wording frequency, document-type
comparisons, phrase co-occurrence, and the score distributions. Each figure includes interpretation
notes. See the [figure specification](docs/corpus_figure_spec.md) for counting rules and refresh guidance.

### Example plots

The notebook (`app.ipynb`) has interactive 2D and 3D scatter plots. You pick any dimensions as the axes,
**colour the points by time or by jurisdiction**, show all, some or no labels, change the point size, and
hover over any point to see its document, date and jurisdiction.

**2D, coloured by time.** Each point is one term, placed on two dimensions. Dark purple is the oldest
document (1951), yellow the newest. Colours follow the *order* of the dates (most documents are from
2025–2026, so a calendar scale would make almost every point the same colour), and the colour bar shows the
actual dates.

![2D plot: Concrete vs abstract against Model-centric vs system-centric, points coloured by date](docs/images/plot_2d_time.png)

**3D, coloured by jurisdiction.** Three dimensions at once; the plot can be rotated in the notebook.
Clicking a jurisdiction in the legend hides or shows it. Grey points are terms whose jurisdiction is not
recorded yet.

![3D plot: Severe vs not severe, Model-centric vs system-centric and Concrete vs abstract, points coloured by jurisdiction](docs/images/plot_3d_jurisdiction.png)

*In these pictures N/A scores are drawn at 0 (the notebook's `NA_AS_ZERO` setting), and points are slightly
jittered so terms with identical scores don't hide each other. Both pictures are redrawn from the current data
with `.venv/bin/python docs/make_readme_plots.py`.*

The notebook also ranks which three dimensions best separate the terms, and shows how strongly the
dimensions correlate with each other.

---

## 2. How to use it

### Setup (once)

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

### Rebuild everything

```bash
.venv/bin/python -m pipeline
```

- `--no-ai` reuse stored AI answers only (asks the AI nothing new)
- `--limit N` send at most N new AI requests per AI step (for trying things out)

Then open `app.ipynb` (VS Code or Cursor: **Select Kernel → `.venv`**, then **Run All**).
At the top of the notebook, `NA_AS_ZERO` chooses whether N/A scores are left out of plots (`False`) or drawn at 0 (`True`).

### Corpus overview report

Every pipeline run ends by rewriting `docs/corpus_eda_report.html` from the final tables. Open the file in a
browser from your local copy (GitHub shows HTML files as source code). To rebuild only the report, or keep a
copy from a particular snapshot:

```bash
python3 docs/make_corpus_eda.py
```

```bash
python3 docs/make_corpus_eda.py --output /path/to/report.html
```

It uses only Python's standard library and the checked-in `data/7_final/` tables (plus
`data/5_ai_coding/codes_long.csv` to tell N/A from "not coded yet"); no packages, API key or network needed.

### README example pictures

The two pictures above are redrawn from the current data with:

```bash
.venv/bin/python docs/make_readme_plots.py
```

### Sources of truth

- **Documents and Type categories:** the Google Sheet "Manual Loss of Control Compilation" (tab
  `Compilation`, including its dropdowns).
- **Coding dimensions:** Appendix C of the Google Doc "What Counts as Loss of Control?".
- **Human corrections:** `human_corrections.csv`.

Both Google files are read through their "anyone with the link" sharing, so no login is needed. `config.yaml`
only holds their IDs.

### Steps and where their output goes

| Step | Folder in `data/` | What happens |
|---|---|---|
| 1 · Read the manual sheet | `1_manual_snapshots/` | Cell values (CSV export) + dropdown options (Excel export). Dated snapshot whenever the sheet changed. Warns about values that are not dropdown options. |
| 2 · Document IDs | `2_document_ids/` | Stable IDs (`D0001`…) assigned automatically: title → source URL → similar title. |
| 3 · Split into terms | `3_split_terms/` | Plain code: dates + precision, one row per term (Terminology split on `;`). |
| 4 · AI enrichment | `4_ai_enrichment/` | Per document: downloads the source (PDF first pages / web page text + date metadata) and suggests publication date, Type (dropdown options only) and jurisdiction, each with a quote and confidence. |
| 5 · AI coding | `5_ai_coding/` | Per term: scores on every Appendix C dimension (5 … −5, or N/A), with justification and quote. `codes_long.csv` (audit), `codes_wide.csv` (plotting), `codebook.txt` (copy of the codebook used). |
| 6 · Combine | `6_combined/` | Human data + AI suggestions; each final value has a `…_from` column saying where it came from. |
| 7 · Final | `7_final/` | Step 6 + `human_corrections.csv`. **`7_final/terms.csv` is the plotting table.** |

`data/changelog.txt` records what changed in the final terms table on each run.

### Running the AI steps

**With an Anthropic API key** (`ANTHROPIC_API_KEY` set), steps 4 and 5 call Claude (Claude Opus 5.5) directly.

**Without an API key**, the questions are written to task files instead, and a Claude Code session answers
them:

```bash
.venv/bin/python -m pipeline.tasks status
```

```bash
.venv/bin/python -m pipeline.tasks show 4 --n 5
```

```bash
.venv/bin/python -m pipeline.tasks submit 4 answers.json --model claude-code/<model id>
```

Each answer is checked against the required format when it is submitted, and the next pipeline run stores
it permanently. The full procedure, including the rule that coding (step 5) must be done in a fresh session
that has not seen the researchers' expectations, is in `CLAUDE.md`.

### AI answers are reused, not recomputed

Every AI answer is stored (`answers.jsonl` in steps 4 and 5) with who answered, the prompt version and the
date, under a key built from everything that influenced it. A rerun only asks again when that input changed:

- **enrichment:** the sheet row, the source excerpt, the Type options, the model or the prompt
- **coding:** the term's material, the codebook's scale description, **that one dimension's text**, the model
  or the prompt (so rewording one dimension re-codes only that dimension)

### Human corrections (`human_corrections.csv`)

One row per correction: `id,field,value,note`.
`id` is a document ID (`D0012`, applies to all its terms) or a term ID (`D0012:loss-of-control`).
`field` can be any column, e.g. `date`, `type`, `jurisdiction`, or a dimension such as `Severe vs not severe`.
Corrected values are listed in `overridden_fields`, and their `…_from` becomes `correction`.

### Uploading changes to GitHub

```bash
git add -A
```

```bash
git commit -m "Describe what changed"
```

```bash
git push
```
