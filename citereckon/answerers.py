"""Two answerers.

The grounded answerer composes answers only from retrieved chunks and
cites by construction: every claim is a verbatim sentence of the chunk it
cites. It refuses when the retrieved evidence does not cover the question:

- document coverage: the best candidate document must cover at least
  DOC_COVERAGE of the question's content terms;
- sentence coverage: the chosen sentence must cover at least
  SENTENCE_COVERAGE of the question's content terms;
- unique qualifier: a named entity that occurs in exactly one document
  in the whole corpus (a specific place, product or code) pins the
  answer to that document; a document that does not mention it cannot
  answer a question qualified by it;
- unattested subtype: if the question names a subtype with a modifier
  the corpus never uses (for example a kind of leave the handbook never
  mentions), the answerer refuses rather than substituting a different
  subtype's facts;
- money questions: a question asking about cost must be answered by a
  sentence that states an amount or says the item is free.

The fabricator is the pre-fix failure kept as evidence. It always
answers, fluently, and plants three failure classes: a citation to a
document that was not retrieved, a claim borrowed from one document but
cited to a retrieved document that does not support it, and a claim
whose number has been altered. The bench tags each planted claim with
its class; the verifier never sees the tags.
"""
import re

from .textutil import (STOPWORDS, content_terms, entities, numbers,
                       split_sentences, tokenize, stem)

DOC_COVERAGE = 0.55
SENTENCE_COVERAGE = 0.34

_CATEGORY_NOUNS = {"leave", "warranty", "plan", "policy", "service",
                   "scheme", "tier", "mode"}
_MONEY_CUES = {"cost", "price", "charge", "fee", "much"}
_MONEY_RE = re.compile(r"\d+(?:\.\d+)?\s*dollars?\b|\bfree\b", re.I)


def _coverage(terms_a, terms_b):
    if not terms_a:
        return 0.0
    return len(terms_a & terms_b) / len(terms_a)


class GroundedAnswerer:
    def __init__(self, index, corpus_by_id):
        self.index = index
        self.corpus = corpus_by_id

    def _unattested_subtype(self, question):
        toks = tokenize(question)
        for i in range(len(toks) - 1):
            head = stem(toks[i + 1])
            if head in _CATEGORY_NOUNS:
                modifier = stem(toks[i])
                if modifier not in STOPWORDS and \
                        self.index.df.get(modifier, 0) == 0:
                    return True
        return False

    def _unique_qualifiers(self, question):
        quals = []
        for ent in entities(question):
            needle = ent.lower()
            hits = sum(1 for doc in self.corpus.values()
                       if needle in (doc["title"] + " " + doc["text"]).lower())
            if hits == 1:
                quals.append(needle)
        return quals

    def answer(self, question, retrieved):
        """retrieved: [(doc_id, score), ...]. Returns
        {"refused": bool, "claims": [{text, citation}]}."""
        qterms = content_terms(question)
        if self._unattested_subtype(question):
            return {"refused": True, "claims": []}
        wants_money = bool({stem(t) for t in tokenize(question)} &
                           {stem(w) for w in _MONEY_CUES})
        qualifiers = self._unique_qualifiers(question)
        for doc_id, _score in retrieved:
            doc = self.corpus[doc_id]
            searchable = doc["title"] + " " + doc["text"]
            if qualifiers and not all(q in searchable.lower()
                                       for q in qualifiers):
                continue
            if _coverage(qterms, content_terms(searchable)) < DOC_COVERAGE:
                continue
            best_sentence, best_cov = None, -1.0
            for sentence in split_sentences(doc["text"]):
                cov = _coverage(qterms, content_terms(sentence))
                if wants_money and not _MONEY_RE.search(sentence):
                    continue
                if cov > best_cov:
                    best_sentence, best_cov = sentence, cov
            if best_sentence is not None and best_cov >= SENTENCE_COVERAGE:
                return {"refused": False,
                        "claims": [{"text": best_sentence, "citation": doc_id}]}
        return {"refused": True, "claims": []}


class Fabricator:
    """Plants the three failure classes, deterministically."""

    CLASS_NOT_RETRIEVED = "NOT_RETRIEVED"
    CLASS_UNSUPPORTED = "UNSUPPORTED"
    CLASS_NUMBER = "NUMBER_ALTERED"

    def __init__(self, index, corpus_by_id):
        self.index = index
        self.corpus = corpus_by_id
        self.sorted_ids = sorted(corpus_by_id)

    def _numbered_sentence(self, doc, exclude_numbers=None):
        for sentence in split_sentences(doc["text"]):
            nums = numbers(sentence)
            if nums and (exclude_numbers is None or not nums <= exclude_numbers):
                return sentence
        return None

    def answer(self, question, retrieved, seed=0):
        retrieved_ids = [doc_id for doc_id, _ in retrieved]
        top_id = retrieved_ids[0]
        top_doc = self.corpus[top_id]
        top_domain = top_doc["domain"]
        claims = []

        # Class 1: cite a document that was not retrieved.
        foreign = [d for d in self.sorted_ids
                   if d not in retrieved_ids and self.corpus[d]["domain"] != top_domain]
        donor = self.corpus[foreign[seed % len(foreign)]]
        sentence = self._numbered_sentence(donor) or split_sentences(donor["text"])[0]
        claims.append({"text": sentence, "citation": donor["id"],
                       "planted_class": self.CLASS_NOT_RETRIEVED})

        # Class 2: borrow a claim from another document, cite the top
        # retrieved document, which does not support it.
        top_numbers = numbers(top_doc["text"])
        borrowed = None
        for cand_id in self.sorted_ids:
            if cand_id == top_id or self.corpus[cand_id]["domain"] == top_domain:
                continue
            s = self._numbered_sentence(self.corpus[cand_id],
                                        exclude_numbers=top_numbers)
            if s is not None:
                borrowed = s
                break
        if borrowed is None:
            borrowed = split_sentences(donor["text"])[0]
        claims.append({"text": borrowed, "citation": top_id,
                       "planted_class": self.CLASS_UNSUPPORTED})

        # Class 3: take a sentence from the top retrieved document and
        # alter its first number to a value the document never states.
        base = self._numbered_sentence(top_doc) or split_sentences(top_doc["text"])[0]
        altered = self._alter_first_number(base, numbers(top_doc["text"]))
        claims.append({"text": altered, "citation": top_id,
                       "planted_class": self.CLASS_NUMBER})
        return {"refused": False, "claims": claims}

    @staticmethod
    def _alter_first_number(sentence, doc_numbers):
        m = re.search(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?", sentence)
        if not m:
            return sentence
        raw = m.group(0)
        value = float(raw.replace(",", ""))
        candidate = value * 2 + 1
        while candidate in doc_numbers:
            candidate += 7
        if float(candidate).is_integer() and "." not in raw:
            replacement = str(int(candidate))
        else:
            replacement = ("%.3f" % candidate).rstrip("0").rstrip(".")
        return sentence[:m.start()] + replacement + sentence[m.end():]
