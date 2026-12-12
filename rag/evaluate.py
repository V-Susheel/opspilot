"""Day 5: answer-quality check. Runs real questions through retrieve() and answer() and scores them.

Run from the repo root:  python rag/evaluate.py
Needs cloud access: on Azure your .env keys or az login; on AWS (OPSPILOT_CLOUD=aws) your aws login.
In GitHub Actions both pipelines sign in with OIDC.
Exits with code 1 if quality is below the thresholds, which fails the pipeline job.
"""
import json
import os
import pathlib
import re
import sys

import config
from ask import FALLBACK, answer, retrieve

CASES = pathlib.Path(__file__).resolve().parent.parent / "eval" / "cases.json"

# Quality bars. Raise them as the bot improves; never lower them to make a failing change pass.
MIN_RETRIEVAL_HIT_RATE = 0.80   # expected runbook among the 3 retrieved chunks
MIN_CITATION_RATE = 0.80        # in-scope answers that cite a source like [1]
MIN_FALLBACK_RATE = 1.00        # out-of-scope questions must get the fallback sentence, every time

CITATION = re.compile(r"\[\d+\]")


def is_fallback(text: str) -> bool:
    """True if the answer is the fallback sentence (curly apostrophes are normalised first)."""
    return FALLBACK[:20] in text.replace("’", "'")


def main() -> int:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    client = config.openai_client()

    rows, hits, cited, in_scope, fallbacks_ok, out_of_scope, total_tokens = [], 0, 0, 0, 0, 0, 0
    for case in cases:
        question, expect = case["question"], case["expect"]
        chunks = retrieve(question, client)
        text, tokens = answer(question, chunks, client)
        total_tokens += tokens
        sources = [c["source"] for c in chunks]
        top = sources[0] if sources else "none"

        if expect == "fallback":
            out_of_scope += 1
            ok = is_fallback(text)
            fallbacks_ok += ok
            result = "pass" if ok else "FAIL: answered instead of falling back"
        else:
            in_scope += 1
            hit = expect in sources
            has_citation = bool(CITATION.search(text))
            hits += hit
            cited += has_citation
            ok = hit and has_citation
            result = "pass" if ok else ("FAIL: wrong runbook" if not hit else "FAIL: no citation")
        rows.append(f"| {question} | {expect} | {top} | {result} |")
        print(f"{'PASS' if ok else 'FAIL'}  {question}")

    hit_rate = hits / in_scope if in_scope else 1.0
    citation_rate = cited / in_scope if in_scope else 1.0
    fallback_rate = fallbacks_ok / out_of_scope if out_of_scope else 1.0
    passed = (hit_rate >= MIN_RETRIEVAL_HIT_RATE and citation_rate >= MIN_CITATION_RATE
              and fallback_rate >= MIN_FALLBACK_RATE)

    report = "\n".join([
        f"## Answer quality: {'PASSED' if passed else 'FAILED'}",
        "",
        "| Metric | Result | Minimum |",
        "| --- | --- | --- |",
        f"| Retrieval hit rate | {hit_rate:.0%} ({hits}/{in_scope}) | {MIN_RETRIEVAL_HIT_RATE:.0%} |",
        f"| Citation rate | {citation_rate:.0%} ({cited}/{in_scope}) | {MIN_CITATION_RATE:.0%} |",
        f"| Fallback rate | {fallback_rate:.0%} ({fallbacks_ok}/{out_of_scope}) | {MIN_FALLBACK_RATE:.0%} |",
        f"| Tokens used | {total_tokens} | |",
        "",
        "| Question | Expected | Top retrieved | Result |",
        "| --- | --- | --- | --- |",
        *rows,
    ])
    print("\n" + report)

    summary_file = os.getenv("GITHUB_STEP_SUMMARY")  # GitHub Actions shows this file on the run page
    if summary_file:
        with open(summary_file, "a", encoding="utf-8") as f:
            f.write(report + "\n")

    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
