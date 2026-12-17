# Corpus figures for each data refresh

Use this specification with Codex, Claude, or a local Python session. The first release should answer two questions. Where does the collection need more sources or better extraction? Which relationships are worth investigating in the source text?

## Recurring figures

| Figure | What to draw | How to read it |
| --- | --- | --- |
| 1. Corpus coverage | Annual document counts and a document type × jurisdiction count heatmap with marginal totals. Include unknown categories and a separate undated count. | See which groups or intersections have enough documents for comparison. Publication counts describe the collection. |
| 2. Extraction coverage | Horizontal bars by document type for the share of documents with captured terminology, definition, and components. Print the numerator and denominator beside each bar. Show terminology recorded as none separately from blank. Include a document-level missingness map across date, jurisdiction, type, terminology, definition, and components. Order documents by number of missing fields and link each row to its evidence. | Identify which sources need manual review. A blank field indicates missing extracted evidence. |
| 3. Wording and concentration | Rank normalized terms by number of distinct documents using them. Summarize singleton phrases and plot the distribution of terms per document, including zero. | See which wording recurs and which documents account for much of the vocabulary. Retain the original wording in the companion data. |
| 4. Wording by document type | For each type, show document counts for exact “loss of control” only, other recorded wording only, both, and no captured wording. Show totals and provide the document IDs behind each cell. | Test whether the initial pattern is worth a close read. “Other wording” is an exact-string classification and can include synonyms or adjacent concepts. |
| 5. Conceptual distinctions | Once manual extraction is available, show counts of distinct documents supporting each reviewed conceptualization, with a second view of which conceptualizations occur within the same document. | Trace recurring distinctions to source passages. Keep the labels provisional, allow multiple labels per document, and report how many documents have been reviewed. |
| 6. Score distributions and coding coverage | Show counts for scores −5 to +5, a distinct N/A column, and the scored denominator. | See where evidence is sparse and which distributions merit checking against source passages. |

Generate all six figures on each refresh. Figure 5 currently uses exact wording as candidate evidence and lists the formulations captured together in each document. Once reviewed labels are available, use them to count conceptualizations across sources. The first close reading should compare standards and guidance with academic papers from overlapping publication years. Inspect the documents with multiple terms individually, and recheck any apparent group pattern after omitting the most prolific source. Jurisdiction comparisons should show overlap in year and document type before interpreting group differences.

Use the nine-dimension distribution as an exploratory supplement while the score criteria evolve. Keep zero and N/A distinct, show the scored denominator per dimension, and record the codebook version. For later score relationships, show paired observations and the number of terms and distinct documents contributing to each comparison.

## Repeatable run

- Use `data/7_final/documents.csv` for corpus denominators and `data/7_final/terms.csv` for wording. Join by `doc_id`. Deduplicate document × normalized phrase for wording counts. Use publication year at its recorded precision and display unknown metadata explicitly.
- Keep source augmentation in the manual compilation. For each conceptualization capture the document, original wording, source passage and locator, and any reviewer interpretation in distinct fields. Preserve blank, explicitly absent, and reviewed where the compilation supports those distinctions.
- The pipeline (`.venv/bin/python -m pipeline`) rewrites the report after every run; to build it on its own, run `python3 docs/make_corpus_eda.py` from the repository root. It creates `docs/corpus_eda_report.html` with all six figures, a document evidence register, reading notes, and input fingerprints. Use `--output` to retain a report from a particular snapshot.
- Validate unique document and term IDs, term-to-document links, coverage denominators, and reconciliation of counts to the corpus totals. Check that long labels, unknown categories, and small groups remain legible. Inspect individual sources before advancing any group pattern as a substantive finding.

## Work packages

1. **Corpus augmentation.** A researcher adds relevant sources, extracts evidence, and resolves ambiguous or incomplete entries.
2. **Figure generation.** An agent runs the same local analysis against a frozen export and checks the output totals and changes since the previous run.
3. **Interpretation and review.** An agent proposes relationships to inspect and names the supporting documents. A researcher checks the passages and decides which distinctions should enter the coding criteria.

Each handoff should include the input snapshot, what was checked, and the unresolved interpretation decisions. Keep the specification and eventual plotting entry point in Git so both assistants can work from the same definitions.
