"""The CiteReckon bench: runs the gold set through retrieval and both
answerers, verifies every claim, and computes the published metrics.
Fully deterministic: same corpus and gold set, same numbers."""
from .answerers import Fabricator, GroundedAnswerer
from .corpus import load_corpus, load_gold
from .retrieval import BM25Index
from .verifier import verify_answer

TOP_K = 5


def run_bench(data_dir=None):
    documents = load_corpus(data_dir)
    questions = load_gold(data_dir)
    corpus_by_id = {d["id"]: d for d in documents}
    index = BM25Index(documents)
    grounded = GroundedAnswerer(index, corpus_by_id)
    fabricator = Fabricator(index, corpus_by_id)

    answerable = [q for q in questions if q["answerable"]]
    unanswerable = [q for q in questions if not q["answerable"]]

    recall_sum = 0.0
    citation_recall_sum = 0.0
    g_claims = 0
    g_rejected = 0
    g_answered = 0
    fab_total = 0
    fab_caught = 0
    fab_by_class = {}
    refusals = 0
    per_question = []

    for qi, q in enumerate(questions):
        retrieved = index.search(q["question"], k=TOP_K)
        retrieved_ids = [doc_id for doc_id, _ in retrieved]
        retrieved_set = set(retrieved_ids)

        if q["answerable"]:
            gold = set(q["gold"])
            recall_sum += len(gold & retrieved_set) / len(gold)

        g = grounded.answer(q["question"], retrieved)
        if q["answerable"]:
            if not g["refused"]:
                g_answered += 1
                cited = {c["citation"] for c in g["claims"]}
                citation_recall_sum += len(set(q["gold"]) & cited) / len(q["gold"])
            verdicts = verify_answer(g["claims"], retrieved_set, corpus_by_id)
            for v in verdicts:
                g_claims += 1
                if not v["supported"]:
                    g_rejected += 1
        else:
            if g["refused"]:
                refusals += 1

        f = fabricator.answer(q["question"], retrieved, seed=qi)
        f_verdicts = verify_answer(f["claims"], retrieved_set, corpus_by_id)
        for claim, verdict in zip(f["claims"], f_verdicts):
            cls = claim["planted_class"]
            fab_by_class.setdefault(cls, {"total": 0, "caught": 0})
            fab_by_class[cls]["total"] += 1
            fab_total += 1
            if not verdict["supported"]:
                fab_by_class[cls]["caught"] += 1
                fab_caught += 1

        per_question.append({
            "id": q["id"], "answerable": q["answerable"],
            "retrieved": retrieved_ids,
            "grounded_refused": g["refused"],
            "grounded_claims": len(g["claims"]),
        })

    n_ans = len(answerable)
    n_unans = len(unanswerable)
    results = {
        "corpus_documents": len(documents),
        "gold_questions": len(questions),
        "answerable_questions": n_ans,
        "unanswerable_questions": n_unans,
        "top_k": TOP_K,
        "recall_at_5": round(recall_sum / n_ans, 4) if n_ans else 0.0,
        "grounded": {
            "answer_rate_on_answerable": round(g_answered / n_ans, 4) if n_ans else 0.0,
            "claims": g_claims,
            "claims_rejected": g_rejected,
            "false_reject_rate": round(g_rejected / g_claims, 4) if g_claims else 0.0,
            "citation_recall": round(citation_recall_sum / n_ans, 4) if n_ans else 0.0,
        },
        "fabricator": {
            "claims": fab_total,
            "claims_caught": fab_caught,
            "catch_rate": round(fab_caught / fab_total, 4) if fab_total else 0.0,
            "catch_by_class": {
                cls: {"total": v["total"], "caught": v["caught"],
                      "catch_rate": round(v["caught"] / v["total"], 4)}
                for cls, v in sorted(fab_by_class.items())
            },
        },
        "refusal": {
            "refusals_on_unanswerable": refusals,
            "refusal_rate": round(refusals / n_unans, 4) if n_unans else 0.0,
            "false_answer_rate": round(1 - refusals / n_unans, 4) if n_unans else 0.0,
        },
        "per_question": per_question,
    }
    return results


def format_summary(results):
    g = results["grounded"]
    f = results["fabricator"]
    r = results["refusal"]
    lines = [
        "CiteReckon bench (deterministic, offline)",
        "  corpus documents:        %d" % results["corpus_documents"],
        "  gold questions:          %d (%d answerable, %d unanswerable)" % (
            results["gold_questions"], results["answerable_questions"],
            results["unanswerable_questions"]),
        "  retrieval recall@5:      %.3f" % results["recall_at_5"],
        "  grounded answer rate:    %.1f%% of answerable questions" % (
            100 * g["answer_rate_on_answerable"]),
        "  grounded claims:         %d, falsely rejected %d (%.1f%%)" % (
            g["claims"], g["claims_rejected"], 100 * g["false_reject_rate"]),
        "  grounded citation recall: %.3f" % g["citation_recall"],
        "  fabricator claims:       %d, caught %d (%.1f%%)" % (
            f["claims"], f["claims_caught"], 100 * f["catch_rate"]),
    ]
    for cls, v in f["catch_by_class"].items():
        lines.append("    catch rate %-14s %.1f%% (%d/%d)" % (
            cls, 100 * v["catch_rate"], v["caught"], v["total"]))
    lines.append("  refusal on unanswerable: %.1f%% (%d/%d), false answers %.1f%%" % (
        100 * r["refusal_rate"], r["refusals_on_unanswerable"],
        results["unanswerable_questions"], 100 * r["false_answer_rate"]))
    return "\n".join(lines)
