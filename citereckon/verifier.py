"""The CiteReckon verifier: deterministic, lexical, and blind to how an
answer was produced. A claim is SUPPORTED only when all checks pass:

1. the citation names a document that exists in the corpus;
2. that document was actually retrieved for this question;
3. every number in the claim appears in the cited document;
4. every named entity in the claim appears in the cited document;
5. at least SUPPORT_THRESHOLD of the claim's content terms appear in
   the cited document.

Anything else is rejected with a reason. "No citation, no answer" is the
whole rule: an answer whose claims do not survive verification is not an
answer, whatever produced it.
"""
from .textutil import content_terms, entities, numbers

SUPPORT_THRESHOLD = 0.75

REASON_SUPPORTED = "SUPPORTED"
REASON_UNKNOWN_CITATION = "UNKNOWN_CITATION"
REASON_NOT_RETRIEVED = "NOT_RETRIEVED"
REASON_NUMBER_MISMATCH = "NUMBER_MISMATCH"
REASON_ENTITY_MISMATCH = "ENTITY_MISMATCH"
REASON_UNSUPPORTED_TERMS = "UNSUPPORTED_TERMS"


def verify_claim(claim_text, citation_id, retrieved_ids, corpus_by_id):
    """Return (supported: bool, reason: str)."""
    if citation_id not in corpus_by_id:
        return False, REASON_UNKNOWN_CITATION
    if citation_id not in retrieved_ids:
        return False, REASON_NOT_RETRIEVED
    chunk_text = corpus_by_id[citation_id]["text"]
    chunk_lower = chunk_text.lower()

    chunk_numbers = numbers(chunk_text)
    for value in numbers(claim_text):
        if value not in chunk_numbers:
            return False, REASON_NUMBER_MISMATCH

    for ent in entities(claim_text):
        if ent.lower() not in chunk_lower:
            return False, REASON_ENTITY_MISMATCH

    claim_terms = content_terms(claim_text)
    if claim_terms:
        chunk_terms = content_terms(chunk_text)
        covered = len(claim_terms & chunk_terms) / len(claim_terms)
        if covered < SUPPORT_THRESHOLD:
            return False, REASON_UNSUPPORTED_TERMS
    return True, REASON_SUPPORTED


def verify_answer(claims, retrieved_ids, corpus_by_id):
    """Verify a list of {text, citation} claims. Returns a list of verdict
    dicts in the same order."""
    verdicts = []
    for claim in claims:
        ok, reason = verify_claim(claim["text"], claim["citation"],
                                  retrieved_ids, corpus_by_id)
        verdicts.append({"text": claim["text"], "citation": claim["citation"],
                         "supported": ok, "reason": reason})
    return verdicts
