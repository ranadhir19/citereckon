"""BM25 retrieval over the bundled corpus. Pure stdlib, deterministic:
ties are broken by document id so repeated runs are byte-identical."""
import math
from collections import Counter

from .textutil import tokenize, stem


class BM25Index:
    def __init__(self, documents):
        # documents: list of dicts with id, title, text.
        self.docs = {}
        self.doc_tokens = {}
        self.doc_len = {}
        df = Counter()
        for doc in documents:
            searchable = doc["title"] + " " + doc["text"]
            toks = [stem(t) for t in tokenize(searchable)]
            self.docs[doc["id"]] = doc
            self.doc_tokens[doc["id"]] = toks
            self.doc_len[doc["id"]] = len(toks)
            for t in set(toks):
                df[t] += 1
        self.n = len(documents)
        self.avgdl = sum(self.doc_len.values()) / max(1, self.n)
        self.idf = {}
        for term, d in df.items():
            self.idf[term] = math.log(1.0 + (self.n - d + 0.5) / (d + 0.5))
        self.df = df
        self.tf = {doc_id: Counter(toks) for doc_id, toks in self.doc_tokens.items()}

    def search(self, query, k=5):
        """Return [(doc_id, score), ...] sorted by score desc, id asc."""
        qterms = [stem(t) for t in tokenize(query)]
        scores = {}
        for doc_id, counts in self.tf.items():
            dl = self.doc_len[doc_id]
            score = 0.0
            for t in qterms:
                f = counts.get(t, 0)
                if f == 0:
                    continue
                idf = self.idf.get(t, 0.0)
                denom = f + 1.5 * (1.0 - 0.75 + 0.75 * dl / self.avgdl)
                score += idf * (f * 2.5) / denom
            scores[doc_id] = score
        ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
        return ranked[:k]
