"""Keyword search (BM25) over the guideline passages. No download or API needed."""
import json
import math
import re
from collections import Counter
from pathlib import Path

FILE = Path(__file__).parent.parent / "guidelines" / "passages.json"
STOP = set("a an and are as at be by can for from have if in is it may of on or other that the this to with you your".split())


def words(text):
    # Trimming a final "s" is enough to match "symptom" with "symptoms".
    found = re.findall(r"[a-z0-9]+", text.lower())
    return [w[:-1] if len(w) > 3 and w.endswith("s") else w for w in found if w not in STOP]


class Index:
    def __init__(self, passages):
        self.passages = passages
        self.counts = [Counter(words(f"{p['title']} {p['heading']} {p['text']}")) for p in passages]
        self.lengths = [sum(c.values()) for c in self.counts]
        self.average = sum(self.lengths) / len(passages) if passages else 0
        self.seen = Counter(w for c in self.counts for w in c)

    def search(self, query, limit=5, per_page=2, pages=None):
        """pages, if given, limits the search to those page keys (the id without its number)."""
        scored = []
        for passage, counts, length in zip(self.passages, self.counts, self.lengths):
            if pages is not None and passage["id"].rsplit("-", 1)[0] not in pages:
                continue
            score = 0
            for word in set(words(query)):
                tf = counts[word]
                if tf:
                    idf = math.log(1 + (len(self.passages) - self.seen[word] + 0.5) / (self.seen[word] + 0.5))
                    score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * length / self.average))
            if score:
                scored.append((score, passage))
        picked, pages = [], Counter()
        for _, passage in sorted(scored, key=lambda item: -item[0]):
            if pages[passage["url"]] < per_page:  # keep one long page from filling the list
                picked.append(passage)
                pages[passage["url"]] += 1
            if len(picked) == limit:
                break
        return picked


def load(path=FILE):
    return Index(json.loads(path.read_text(encoding="utf-8")) if path.exists() else [])
