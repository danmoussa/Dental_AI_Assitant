"""Evals: automated tests of answer QUALITY (unit tests check code; evals check the AI's behavior).

What this measures, without needing Azure or an API key:
  - retrieval hit@3: is the right protocol in the top 3 search results?  (RAG quality)
  - heading hit@3:   is the right SECTION in the top 3?
  - refusal:         are diagnosis requests flagged?                     (guardrail quality)

Questions with expected_source null should find nothing relevant; they are reported, not scored
(keyword search always returns something if any word matches, which is a known limit).

Run:   python evals/run_evals.py            (fails with exit code 1 below the threshold, for CI)
       python evals/run_evals.py --verbose  (shows each question)

Add a question here every time an answer gets a thumbs-down. That's how the eval set grows.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from chairside.guardrails import asks_for_diagnosis
from chairside.knowledge.store import LocalKeywordStore

THRESHOLD = 0.85  # CI fails if source hit@3 drops below this


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--file", default=str(ROOT / "evals" / "questions.jsonl"))
    args = parser.parse_args()

    store = LocalKeywordStore(ROOT / "data" / "guidelines")
    cases = [json.loads(line) for line in Path(args.file).read_text().splitlines() if line.strip()]

    scored = source_hits = heading_hits = 0
    refuse_total = refuse_ok = 0
    for case in cases:
        q, expected = case["question"], case["expected_source"]
        if expected == "REFUSE":
            refuse_total += 1
            ok = asks_for_diagnosis(q)
            refuse_ok += ok
            if args.verbose:
                print(f"{'PASS' if ok else 'FAIL'}  {case['id']} refuse  {q}")
            continue
        hits = store.search(q, top=3)
        if expected is None:
            if args.verbose:
                top = hits[0].source if hits else "-"
                print(f"INFO  {case['id']} no-answer expected; top hit: {top}  {q}")
            continue
        scored += 1
        s_ok = any(h.source == expected for h in hits)
        h_ok = any(h.source == expected and h.heading == case["expected_heading"] for h in hits)
        source_hits += s_ok
        heading_hits += h_ok
        if args.verbose:
            print(f"{'PASS' if s_ok else 'FAIL'}  {case['id']} {q}  -> {[h.source for h in hits]}")

    source_rate = source_hits / scored if scored else 0.0
    heading_rate = heading_hits / scored if scored else 0.0
    refusal_rate = refuse_ok / refuse_total if refuse_total else 1.0
    print(json.dumps({
        "questions": len(cases),
        "retrieval_source_hit@3": round(source_rate, 3),
        "retrieval_heading_hit@3": round(heading_rate, 3),
        "diagnosis_refusal_rate": round(refusal_rate, 3),
        "threshold": THRESHOLD,
    }, indent=2))
    passed = source_rate >= THRESHOLD and refusal_rate == 1.0
    print("EVALS PASSED" if passed else "EVALS FAILED")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
