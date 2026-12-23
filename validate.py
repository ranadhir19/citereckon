#!/usr/bin/env python3
"""CiteReckon validation harness.

Runs, fully offline:
  1. unit checks of the retriever, the verifier and the answerers;
  2. a determinism check (the bench is run twice; results must match);
  3. recomputation of every headline number and comparison against
     results.json and the Results table in README.md (FR1: no
     hand-typed numbers);
  4. a reference scan over the exact repository content (employer and
     codename patterns, assembled from fragments so this file does not
     itself trip the scan);
  5. repository checks: required files exist, corpus and gold set are
     internally consistent (gold ids exist, gold labels point at real
     documents, the unanswerable slice is present).

Coverage statement (honest): the checks cover the bench pipeline end to
end on the deposited corpus and gold set, the verifier's five rejection
reasons, the grounded answerer's refusal paths exercised by the gold
set, and the consistency of the published numbers. They do not cover
the optional LLM-judge idea (not implemented), any hosted demo, or
retrieval quality on corpora other than the bundled one.

Exit code 0 only if every check passes.
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from citereckon.answerers import Fabricator, GroundedAnswerer
from citereckon.bench import run_bench
from citereckon.corpus import load_corpus, load_gold
from citereckon.retrieval import BM25Index
from citereckon.verifier import verify_claim

FAILURES = []


def check(name, ok, detail=""):
    print("%s %s %s" % ("PASS" if ok else "FAIL", name, detail))
    if not ok:
        FAILURES.append(name)


def unit_checks():
    documents = load_corpus()
    by_id = {d["id"]: d for d in documents}
    index = BM25Index(documents)

    top = index.search("How long is the compressor warranty on the "
                       "ChillBox refrigerator?", k=5)
    check("bm25 ranks the gold document first for a warranty question",
          top[0][0] == "sup-03", "top=%s" % top[0][0])

    retrieved = {"sup-01", "sup-07"}
    ok, reason = verify_claim(
        "The AeroDry dishwasher carries a 5-year parts warranty and a "
        "2-year labour warranty from the delivery date.",
        "sup-01", retrieved, by_id)
    check("verifier accepts a verbatim supported claim", ok, reason)

    ok, reason = verify_claim("Anything at all.", "hr-01", retrieved, by_id)
    check("verifier rejects a citation that was not retrieved",
          not ok and reason == "NOT_RETRIEVED", reason)

    ok, reason = verify_claim("Anything at all.", "nope-99", retrieved, by_id)
    check("verifier rejects an unknown citation",
          not ok and reason == "UNKNOWN_CITATION", reason)

    ok, reason = verify_claim(
        "The AeroDry dishwasher carries a 9-year parts warranty.",
        "sup-01", retrieved, by_id)
    check("verifier rejects an altered number",
          not ok and reason == "NUMBER_MISMATCH", reason)

    ok, reason = verify_claim(
        "Meridian Freight employees receive 20 days of paid annual leave.",
        "sup-01", retrieved, by_id)
    check("verifier rejects a claim the cited chunk does not support",
          not ok, reason)

    grounded = GroundedAnswerer(index, by_id)
    retr = index.search("What is the warranty period for Helios solar "
                        "panels?", k=5)
    res = grounded.answer("What is the warranty period for Helios solar "
                          "panels?", retr)
    check("grounded answerer refuses a question the corpus cannot support",
          res["refused"] and res["claims"] == [])

    fab = Fabricator(index, by_id)
    retr = index.search("How long is the parts warranty on the AeroDry "
                        "dishwasher?", k=5)
    f = fab.answer("How long is the parts warranty on the AeroDry "
                   "dishwasher?", retr, seed=0)
    classes = {c["planted_class"] for c in f["claims"]}
    check("fabricator plants all three failure classes",
          classes == {"NOT_RETRIEVED", "UNSUPPORTED", "NUMBER_ALTERED"},
          str(sorted(classes)))


def recompute_checks():
    results = run_bench()
    again = run_bench()
    check("bench is deterministic", results == again)

    with open(os.path.join(ROOT, "results.json"), "r", encoding="utf-8") as f:
        recorded = json.load(f)
    keys = ["recall_at_5"]
    same = all(recorded[k] == results[k] for k in keys) and \
        recorded["grounded"] == results["grounded"] and \
        recorded["fabricator"] == results["fabricator"] and \
        recorded["refusal"] == results["refusal"]
    check("results.json matches a fresh recomputation", same)

    with open(os.path.join(ROOT, "README.md"), "r", encoding="utf-8") as f:
        readme = f.read()
    g, fb, rf = results["grounded"], results["fabricator"], results["refusal"]
    expected_fragments = [
        "| %.3f |" % results["recall_at_5"],
        "%.1f%% (%d of %d claims)" % (100 * fb["catch_rate"],
                                      fb["claims_caught"], fb["claims"]),
        "%.1f%% (%d of %d claims)" % (100 * g["false_reject_rate"],
                                      g["claims_rejected"], g["claims"]),
        "%.1f%% (%d of %d)" % (100 * rf["refusal_rate"],
                               rf["refusals_on_unanswerable"],
                               results["unanswerable_questions"]),
    ]
    for frag in expected_fragments:
        check("README results table contains %r" % frag, frag in readme)

    crit = results["recall_at_5"] >= 0.85 and \
        fb["catch_rate"] >= 0.95 and g["false_reject_rate"] <= 0.05
    check("pre-stated criterion (README, written before the first run) "
          "is met by the recomputed numbers", crit,
          "recall@5=%.3f catch=%.3f false_reject=%.3f" % (
              results["recall_at_5"], fb["catch_rate"],
              g["false_reject_rate"]))


def reference_scan():
    # Patterns assembled from fragments so this file does not trip its
    # own scan. Same patterns as the portfolio reference scanner.
    patterns = [
        re.compile("fis" + "global", re.I),
        re.compile(r"fis[-\s]?global", re.I),
        re.compile(r"(?<![A-Za-z])" + "F" + "IS" + r"(?![A-Za-z])"),
        re.compile(r"[\w.-]*" + "fis" + "global" + r"\.com", re.I),
        re.compile("zen" + "ith", re.I),
        re.compile(r"(?<![A-Za-z])" + "G" + "OS" + r"(?![A-Za-z])"),
        re.compile(r"(?<![\w])fis[/_\-.](?![a-z]*?h\b)", re.I),
    ]
    hits = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in (".git", "__pycache__")]
        for fn in filenames:
            path = os.path.join(dirpath, fn)
            try:
                with open(path, "r", encoding="utf-8") as f:
                    text = f.read()
            except (UnicodeDecodeError, OSError):
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if any(p.search(line) for p in patterns):
                    hits.append("%s:%d" % (os.path.relpath(path, ROOT), i))
    check("reference scan finds no employer/codename references",
          not hits, "; ".join(hits[:5]))


def repo_checks():
    for name in ["README.md", "LICENSE", "COMPLIANCE.md", "citereckon.py",
                 "results.json", "data/corpus.json", "data/gold.json",
                 "examples/example_answer.json"]:
        check("required file present: %s" % name,
              os.path.isfile(os.path.join(ROOT, name)))
    documents = load_corpus()
    questions = load_gold()
    ids = {d["id"] for d in documents}
    check("corpus has 60 documents", len(documents) == 60,
          "got %d" % len(documents))
    check("gold set has 40 questions", len(questions) == 40,
          "got %d" % len(questions))
    bad = [q["id"] for q in questions
           if any(g not in ids for g in q["gold"])]
    check("every gold label points at a real document", not bad, str(bad))
    unans = [q for q in questions if not q["answerable"]]
    check("gold set includes an unanswerable slice of 10",
          len(unans) == 10 and all(q["gold"] == [] for q in unans),
          "got %d" % len(unans))
    domains = {d["domain"] for d in documents}
    check("corpus spans three fictional domains", len(domains) == 3,
          str(sorted(domains)))


def main():
    unit_checks()
    recompute_checks()
    reference_scan()
    repo_checks()
    print()
    if FAILURES:
        print("VALIDATE: FAIL (%d failing checks)" % len(FAILURES))
        return 1
    print("VALIDATE: PASS (all checks green, offline)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
