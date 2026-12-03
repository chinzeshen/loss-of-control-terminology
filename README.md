# Loss of Control terminology pipeline

One-click rebuild:

```bash
.venv/bin/python -m pipeline
```

- `--no-ai` reuse stored AI answers only (sends nothing to Claude, costs nothing)
- `--limit N` send at most N new Claude requests per AI step (for trying things out)

First-time setup: `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.
The AI steps need `ANTHROPIC_API_KEY` set; without it they reuse stored answers and say so.

## Sources of truth

- **Documents, Type options:** Google Sheet "Manual Loss of Control Compilation" (tab Compilation, incl. its dropdowns).
- **Coding dimensions:** Appendix C of the Google Doc "What Counts as Loss of Control?".
- **Human corrections:** `human_corrections.csv`.

Nothing about categories or dimensions lives in code or config.

## Steps and where their output goes

| Step | Folder in `data/` | What happens |
|---|---|---|
| 1 · Read the manual sheet | `1_manual_snapshots/` | Cell values (CSV export) + dropdown options (Excel export). Dated snapshot whenever the sheet changed. Warns about values that are not dropdown options. |
| 2 · Document IDs | `2_document_ids/` | Stable IDs (`D0001`…) assigned automatically: title → source URL → similar title. |
| 3 · Split into terms | `3_split_terms/` | Plain code: dates + precision, one row per term (Terminology split on `;`). |
| 4 · AI enrichment | `4_ai_enrichment/` | Per document: downloads the source (PDF first 10 pages / web page text + date metadata) and asks Claude for publication date, Type (dropdown options only) and jurisdiction, each with a quote and confidence. Suggestions only. |
| 5 · AI coding | `5_ai_coding/` | Per term: scores on every Appendix C dimension (5 … −5, or N/A), with justification and quote. `codes_long.csv` (audit), `codes_wide.csv` (plotting), `codebook.txt` (copy of Appendix C used). |
| 6 · Combine | `6_combined/` | Human data + AI suggestions. The sheet wins; AI fills gaps or refines dates. Each final value has a `…_from` column (`sheet`, `ai`, `ai (refines sheet)`, `sheet, AI disagrees`, …). |
| 7 · Final | `7_final/` | Step 6 + `human_corrections.csv`. **Use `7_final/terms.csv` for plots.** |

`data/changelog.txt` records what changed in the final terms table on each run.

## AI answers are reused, not recomputed

Every AI answer is stored (`answers.jsonl` in steps 4 and 5) with its model, prompt version and date, under a key built from everything that influenced it. A rerun only asks Claude again when that input changed:
- enrichment: the sheet row, the source excerpt, the Type options, model or prompt;
- coding: the term's material (term, title, organisation, date, definition, components, notes), the Appendix C preamble, **that one dimension's text**, model or prompt.
Model: Claude Opus 5.5, with server-side refusal fallback enabled.

## Human corrections (`human_corrections.csv`)

One row per correction: `id,field,value,note`.
`id` is a document ID (`D0012`, applies to all its terms) or a term ID (`D0012:loss-of-control`).
`field` can be any column, e.g. `date`, `type`, `jurisdiction`, or a dimension such as `Severe vs not severe`.
Corrected values are listed in `overridden_fields` and their `…_from` becomes `correction`.
