"""Small local nearest-example text classifier; no network or generation."""
from collections import Counter
from hashlib import sha256
import json
from math import log, sqrt
from pathlib import Path
import re

TRAIN = Path(__file__).resolve().parents[1] / "data" / "training.json"
LABELS = frozenset(("missing", "conflict", "received"))
STOP = frozenset("a an the is to of for we was were has have does through there is and by from but on with in our today".split())

def features(text):
    words = re.findall(r"[a-z]+", text.casefold())
    # Keep negation. Unigrams supply paraphrase coverage; adjacent terms keep context.
    return Counter([w for w in words if w not in STOP] +
                   [a + " " + b for a, b in zip(words, words[1:]) if a not in STOP or b not in STOP])

class NoteModel:
    def __init__(self, path=TRAIN):
        raw = Path(path).read_bytes()
        groups = json.loads(raw)
        if set(groups) != LABELS or not all(groups.values()):
            raise ValueError("Training catalog must contain all three labels.")
        self.version = "tfidf-v1/" + sha256(raw).hexdigest()[:12]
        examples = [(label, features(t)) for label, notes in sorted(groups.items()) for t in notes]
        df = Counter(token for _, vector in examples for token in vector)
        self.weights = {term: 1 + log((1 + len(examples)) / (1 + count)) for term, count in df.items()}
        self.examples = [(label, self._unit(terms)) for label, terms in examples]

    def _unit(self, terms):
        v = {term: count * self.weights[term] for term, count in terms.items() if term in self.weights}
        norm = sqrt(sum(n*n for n in v.values())) or 1
        return {term: n / norm for term, n in v.items()}

    def suggest(self, note):
        raw = features(note)
        v = self._unit(raw)
        scores = dict.fromkeys(sorted(LABELS), 0.0)
        for label, ex in self.examples:
            scores[label] = max(scores[label], sum(weight*ex.get(term, 0) for term, weight in v.items()))
        rank = sorted(scores, key=scores.get, reverse=True)
        best = scores[rank[0]]
        margin = best - scores[rank[1]]
        overlap = len([t for t in v if " " not in t])
        decision = rank[0] if best >= .40 and margin >= .12 and overlap >= 2 else "uncertain"
        return decision, f"nearest={best:.2f}; margin={margin:.2f}; shared words={overlap}"
