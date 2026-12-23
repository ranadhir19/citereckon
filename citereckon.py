#!/usr/bin/env python3
"""CiteReckon CLI.

Usage:
  python3 citereckon.py demo
  python3 citereckon.py ask "How long is the AeroDry parts warranty?"
  python3 citereckon.py bench [--write-results]
  python3 citereckon.py verify path/to/answer.json

An answer file for `verify` is JSON of the form:
  {"question": "...", "retrieved": ["sup-01", ...],
   "claims": [{"text": "...", "citation": "sup-01"}, ...]}
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from citereckon.answerers import Fabricator, GroundedAnswerer
from citereckon.bench import format_summary, run_bench
from citereckon.corpus import load_corpus, load_gold
from citereckon.retrieval import BM25Index
from citereckon.verifier import verify_answer

REFUSAL_TEXT = "I don't know - the retrieved documents do not support an answer."


def _setup():
    documents = load_corpus()
    corpus_by_id = {d["id"]: d for d in documents}
    return BM25Index(documents), corpus_by_id


def _print_verdicts(verdicts):
    for v in verdicts:
        mark = "SUPPORTED" if v["supported"] else "REJECTED (%s)" % v["reason"]
        print("    [%s] %s  -- cited %s" % (mark, v["text"], v["citation"]))


def cmd_ask(question):
    index, corpus_by_id = _setup()
    retrieved = index.search(question, k=5)
    retrieved_ids = [d for d, _ in retrieved]
    print("Retrieved: %s" % ", ".join(retrieved_ids))
    grounded = GroundedAnswerer(index, corpus_by_id)
    result = grounded.answer(question, retrieved)
    if result["refused"]:
        print("Grounded answerer: %s" % REFUSAL_TEXT)
    else:
        print("Grounded answerer:")
        _print_verdicts(verify_answer(result["claims"], set(retrieved_ids),
                                      corpus_by_id))
    return 0


def cmd_bench(write_results=False):
    results = run_bench()
    print(format_summary(results))
    if write_results:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "results.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=1, sort_keys=True)
        print("Wrote %s" % path)
    return 0


def cmd_verify(path):
    index, corpus_by_id = _setup()
    with open(path, "r", encoding="utf-8") as f:
        payload = json.load(f)
    retrieved_ids = payload["retrieved"]
    verdicts = verify_answer(payload["claims"], set(retrieved_ids), corpus_by_id)
    print("Question: %s" % payload.get("question", ""))
    print("Retrieved: %s" % ", ".join(retrieved_ids))
    _print_verdicts(verdicts)
    bad = sum(1 for v in verdicts if not v["supported"])
    print("%d of %d claims supported." % (len(verdicts) - bad, len(verdicts)))
    return 0 if bad == 0 else 1


def cmd_demo():
    index, corpus_by_id = _setup()
    gold = load_gold()
    grounded = GroundedAnswerer(index, corpus_by_id)
    fabricator = Fabricator(index, corpus_by_id)
    picks = [next(q for q in gold if q["id"] == "q01"),
             next(q for q in gold if q["id"] == "u03")]
    for qi, q in enumerate(picks):
        retrieved = index.search(q["question"], k=5)
        retrieved_ids = [d for d, _ in retrieved]
        print("=" * 72)
        print("Q: %s" % q["question"])
        print("Retrieved: %s" % ", ".join(retrieved_ids))
        g = grounded.answer(q["question"], retrieved)
        print("-- Grounded answerer")
        if g["refused"]:
            print("    %s" % REFUSAL_TEXT)
        else:
            _print_verdicts(verify_answer(g["claims"], set(retrieved_ids),
                                          corpus_by_id))
        f = fabricator.answer(q["question"], retrieved, seed=qi)
        print("-- Fabricator (the failure this bench exists to catch)")
        _print_verdicts(verify_answer(f["claims"], set(retrieved_ids),
                                      corpus_by_id))
    print("=" * 72)
    return 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd = argv[1]
    if cmd == "demo":
        return cmd_demo()
    if cmd == "ask" and len(argv) >= 3:
        return cmd_ask(" ".join(argv[2:]))
    if cmd == "bench":
        return cmd_bench(write_results="--write-results" in argv)
    if cmd == "verify" and len(argv) >= 3:
        return cmd_verify(argv[2])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
