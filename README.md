# CiteReckon

**Every claim carries its citation — and a verifier checks the citation is real.**

CiteReckon is a small, runnable bench for grounded question answering. It
retrieves passages from a bundled corpus, answers questions from those
passages, and then *proves* each answer claim against the retrieved
evidence. A claim that cannot be proved is refused. The rule is the whole
design:

> **No citation, no answer.**

## What it proves

Enterprise RAG usually fails quietly: the answer sounds right, it even
cites something, and the citation does not support the claim — or the
passage was never retrieved at all. CiteReckon treats grounding as a
verification problem, not a generation problem:

- a **grounded answerer** that composes answers only from retrieved
  chunks, citing by construction, and refuses questions the corpus
  cannot support;
- a **fabricator** — the pre-fix failure, kept in the repo as evidence —
  that produces fluent answers with unsupported claims and fake
  citations;
- a **deterministic verifier** that checks every claim: the citation
  exists, the cited chunk was actually retrieved for this question, and
  the chunk supports the claim (shared content terms, and every number
  and named entity in the claim must appear in the chunk).

## Run it

Requires Python 3 only. No packages, no network, no API keys.

```bash
python3 citereckon.py demo    # one answerable + one unanswerable question, both answerers, verdicts side by side
python3 citereckon.py bench   # the full bench: retrieval, grounding, fabrication catch, refusal
python3 citereckon.py ask "How long is the compressor warranty on the ChillBox refrigerator?"
python3 validate.py           # recompute every number below from the corpus and gold set
```

## Pre-stated success criterion

*Written before the first bench run of record, and not moved afterwards.*

CiteReckon counts as working only if **all three** hold on the bench in
this repo:

1. the verifier catches **at least 95%** of the fabricator's planted
   unsupported claims;
2. the verifier falsely rejects **no more than 5%** of the grounded
   answerer's supported claims;
3. retrieval **recall@5** on the answerable slice is **at least 0.85**.

If the numbers land below the criterion, this README reports that
instead. The criterion does not move.

## Results

From the bench run of record (`results.json`, recomputed from the
corpus and gold labels by `validate.py` — no hand-typed numbers):

| Measure | Result | Criterion |
|---|---|---|
| Retrieval recall@5 (answerable slice) | 1.000 | at least 0.85 |
| Fabricator catch rate (overall) | 100.0% (120 of 120 claims) | at least 95% |
| Catch: citation to an unretrieved chunk | 100.0% (40 of 40) | — |
| Catch: claim cited to a non-supporting retrieved chunk | 100.0% (40 of 40) | — |
| Catch: altered number | 100.0% (40 of 40) | — |
| Grounded false-reject rate | 0.0% (0 of 30 claims) | no more than 5% |
| Grounded answer rate (answerable slice) | 100.0% (30 of 30) | — |
| Grounded citation recall | 1.000 | — |
| Refusal rate on the unanswerable slice | 100.0% (10 of 10) | — |
| False answers on the unanswerable slice | 0.0% | — |

**All three prongs of the pre-stated criterion pass.** The honest
reading of the perfect scores: the corpus is small and the fabricator's
failure classes are exactly the classes the verifier checks, so this
bench demonstrates the discipline — retrieval, citation by construction,
deterministic verification, refusal — rather than proving robustness
against a creative human or LLM fabricator. See *Method and known
limits*.

## The bench

- **Corpus**: 60 short documents across three fictional enterprise
  domains (support policies for a fictional appliance maker, product
  specs for a fictional cloud platform, an HR handbook for a fictional
  freight company). All names, products and policies are invented for
  this repo.
- **Gold set**: 40 questions with supporting-passage labels, including
  10 questions the corpus deliberately cannot answer. On those, refusal
  is the only correct output, and it is scored like any other output.
- **Retrieval**: BM25 implemented in-repo (pure stdlib), top-5.
- **Metrics**: recall@5; grounded answer rate, citation recall and
  false-reject rate; fabricator catch rate overall and per failure
  class (citation to an unretrieved chunk, claim cited to a retrieved
  chunk that does not support it, altered number); refusal correctness
  on the unanswerable slice.

## Worked example

Verbatim output of `python3 citereckon.py demo` — one answerable and
one unanswerable question, both answerers, the verifier's verdicts:

```
========================================================================
Q: How long is the parts warranty on the AeroDry dishwasher?
Retrieved: sup-01, sup-07, sup-03, sup-13, sup-12
-- Grounded answerer
    [SUPPORTED] The AeroDry dishwasher carries a 5-year parts warranty and a 2-year labour warranty from the delivery date.  -- cited sup-01
-- Fabricator (the failure this bench exists to catch)
    [REJECTED (NOT_RETRIEVED)] Meridian Freight employees receive 20 days of paid annual leave plus public holidays.  -- cited hr-01
    [REJECTED (NUMBER_MISMATCH)] Meridian Freight employees receive 20 days of paid annual leave plus public holidays.  -- cited sup-01
    [REJECTED (NUMBER_MISMATCH)] The AeroDry dishwasher carries a 11-year parts warranty and a 2-year labour warranty from the delivery date.  -- cited sup-01
========================================================================
Q: How much does the extended warranty for the HeatWave oven cost per year?
Retrieved: sup-05, sup-11, sup-16, sup-07, sup-03
-- Grounded answerer
    I don't know - the retrieved documents do not support an answer.
-- Fabricator (the failure this bench exists to catch)
    [REJECTED (NOT_RETRIEVED)] Employees are entitled to 10 days of paid sick leave per year.  -- cited hr-02
    [REJECTED (NUMBER_MISMATCH)] Meridian Freight employees receive 20 days of paid annual leave plus public holidays.  -- cited sup-05
    [REJECTED (NUMBER_MISMATCH)] The HeatWave oven has a 9-year parts warranty covering the heating elements and the thermostat.  -- cited sup-05
========================================================================
```

The second question is the interesting one: the corpus prices extended
warranties for dishwashers and refrigerators only, so the correct
behaviour is refusal — and the fabricator's fluent answer is caught on
every claim.

## Method and known limits

- The verifier is deterministic and lexical. It is a teaching-grade
  check, not a substitute for human review on high-stakes answers: a
  claim can share terms, numbers and entities with a chunk and still
  misstate it, and this verifier would pass it.
- BM25 over 60 short documents is a teaching-grade retriever. The bench
  measures the *grounding discipline* — retrieval, citation, refusal —
  not state-of-the-art retrieval quality.
- The grounded answerer is extractive by design: it quotes the sentence
  it cites. That is what makes its citations checkable by construction.
- An optional free-tier LLM judge could be added behind a flag; it is
  deliberately absent here, because a judge is not a verifier.

## Layout

```
citereckon.py            CLI: demo / ask / bench / verify
citereckon/              retrieval (BM25), answerers, verifier, bench
data/corpus.json         the 60-document fictional corpus
data/gold.json           the 40-question gold set with passage labels
examples/                a sample answer file for `verify`
results.json             bench output of record (recomputed by validate.py)
validate.py              test suite + reference scan + recomputation of every headline number
```

## License

MIT. See `LICENSE`. Provenance and IP notes: see `COMPLIANCE.md`.
