"""Text utilities for CiteReckon: tokenisation, light stemming, number and
named-entity extraction. Pure stdlib, fully deterministic."""
import re

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "do", "does", "did", "have", "has", "had", "how", "what", "when",
    "where", "which", "who", "whom", "why", "can", "could", "will",
    "would", "shall", "should", "may", "might", "must", "of", "in",
    "on", "at", "to", "for", "from", "by", "with", "without", "per",
    "up", "about", "into", "over", "after", "before", "between",
    "and", "or", "not", "no", "yes", "if", "it", "its", "this",
    "that", "these", "those", "any", "all", "each", "every", "than",
    "then", "so", "as", "much", "many", "i", "you", "he", "she", "we", "they", "my",
    "your", "his", "her", "our", "their", "me", "him", "us", "them",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:\.[0-9]+)?")
_NUMBER_RE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")
_ENTITY_TOKEN_RE = re.compile(r"[A-Z][a-zA-Z0-9]*(?:-[A-Z0-9]+)?")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")

# Words that commonly start a sentence (or a question) without being
# named entities: question words, determiners, prepositions and generic
# nouns used as sentence openers in the corpus.
_SENTENCE_START_NON_ENTITIES = {
    "The", "A", "An", "If", "Error", "Grade", "Live", "Data",
    "Unused", "New", "Only", "Business", "Custom", "Spare",
    "Refurbished", "Employees", "Office", "Depot", "Company",
    "Standard", "Burst", "Provisioned", "Service", "Access",
    "Deleting", "With", "To", "In", "On", "For", "When",
    "How", "What", "Which", "When", "Where", "Who", "Why",
    "Does", "Do", "Did", "Is", "Are", "Was", "Were", "Can",
    "Could", "Will", "Would", "Up", "Every", "Installation",
    "Temperature", "Damage", "Price", "Referrals", "Conflicts",
    "Garden", "Vehicle", "Alarm", "Transfer", "Retrieval",
    "Multipart", "Courses", "Notice", "Hotel", "Meals",
}


def tokenize(text):
    """Lowercase word/number tokens; decimals stay together (1.8, 0.023)."""
    return _TOKEN_RE.findall(text.lower())


def stem(token):
    """Very light suffix stemming: plurals and simple verb endings."""
    if token.endswith("'s"):
        token = token[:-2]
    if len(token) > 4 and token.endswith("ies"):
        token = token[:-3] + "y"
    elif len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        token = token[:-1]
    return token


def content_terms(text):
    """Stemmed, stopword-free term set used for overlap checks."""
    terms = set()
    for tok in tokenize(text):
        if tok in STOPWORDS:
            continue
        s = stem(tok)
        if len(s) >= 2 or any(ch.isdigit() for ch in s):
            terms.add(s)
    return terms


def numbers(text):
    """All numeric values in the text, as floats (commas removed)."""
    out = set()
    for m in _NUMBER_RE.findall(text):
        try:
            out.add(float(m.replace(",", "")))
        except ValueError:
            pass
    return out


def entities(text):
    """Named entities: capitalised name sequences (Helios Home, AeroDry)
    plus standalone alphanumeric codes (E24, AES-256, HTTP). Sentence-
    initial common words are excluded."""
    found = []
    for sentence in split_sentences(text):
        tokens = sentence.split()
        run = []

        def flush():
            if run:
                found.append(" ".join(run))
                run.clear()

        for i, raw in enumerate(tokens):
            word = raw.strip(".,;:!?()\"'")
            is_code = bool(re.fullmatch(r"[A-Z]+[0-9]+(?:-[0-9]+)?", word)) or \
                bool(re.fullmatch(r"[A-Z]{2,}-[0-9]+", word)) or \
                bool(re.fullmatch(r"[A-Z]{2,}", word))
            is_name = bool(re.fullmatch(r"[A-Z][a-z]+(?:-[A-Z][a-z]+)?", word)) or \
                bool(re.fullmatch(r"[A-Z][a-z]+[A-Z][a-zA-Z]*", word))
            if i == 0 and word in _SENTENCE_START_NON_ENTITIES and not is_code:
                continue
            if is_code:
                flush()
                found.append(word)
            elif is_name:
                run.append(word)
                if raw.rstrip("\"'").endswith((",", ";", ":")):
                    flush()
            else:
                flush()
        flush()
    # De-duplicate, keep order.
    seen = set()
    out = []
    for e in found:
        if e.lower() not in seen:
            seen.add(e.lower())
            out.append(e)
    return out


def split_sentences(text):
    parts = [p.strip() for p in _SENTENCE_SPLIT_RE.split(text.strip())]
    return [p for p in parts if p]
