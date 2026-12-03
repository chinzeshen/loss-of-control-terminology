"""One-click rebuild:  .venv/bin/python -m pipeline

Options:
  --no-ai     do not send anything new to Claude; reuse stored AI answers only
  --limit N   send at most N new Claude requests per AI step (for trying things out)
"""
import argparse

from . import (step1_read_sheet, step2_document_ids, step3_split_terms,
               step4_ai_enrichment, step5_ai_coding, step6_combine_and_correct)


def main():
    p = argparse.ArgumentParser(prog="python -m pipeline")
    p.add_argument("--no-ai", action="store_true", help="reuse stored AI answers only")
    p.add_argument("--limit", type=int, default=None, help="max new Claude requests per AI step")
    args = p.parse_args()
    limit = 0 if args.no_ai else args.limit

    sheet = step1_read_sheet.run()
    with_ids = step2_document_ids.assign(sheet)
    docs, terms = step3_split_terms.run(with_ids)
    enrich = step4_ai_enrichment.run(docs, limit=limit)
    coding, _ = step5_ai_coding.run(terms, docs, limit=limit)
    step6_combine_and_correct.run(docs, terms, enrich, coding)
    print("\nDone. Use data/7_final/terms.csv for plots.")


if __name__ == "__main__":
    main()
