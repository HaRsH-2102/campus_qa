"""Finds the passages most likely to hold the answer.

keyword: BM25, scores passages that share rare words with the question.
meaning: compares embeddings, so "phone that understands speech" can match "Speech Processing".
hybrid : ranks with both, then merges the two rankings (reciprocal rank fusion).
"""
import math
import re
from collections import Counter

import numpy as np

COMMON = set("a an and are as at be by do does for from how in is it its many much of on or "
             "that the their there this to was were what when which who will with".split())


def words(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in COMMON]


class KeywordSearch:
    def __init__(self, texts, k1=1.5, b=0.75):
        self.k1, self.b = k1, b
        self.counts = [Counter(words(t)) for t in texts]
        self.lengths = [sum(c.values()) for c in self.counts]
        self.average = sum(self.lengths) / len(texts)
        containing = Counter(w for c in self.counts for w in c)
        self.rarity = {w: math.log(1 + (len(texts) - n + 0.5) / (n + 0.5)) for w, n in containing.items()}

    def rank(self, question):
        scores = np.zeros(len(self.counts))
        for i, count in enumerate(self.counts):
            for w in words(question):
                if w in count:
                    length = 1 - self.b + self.b * self.lengths[i] / self.average
                    scores[i] += self.rarity[w] * count[w] * (self.k1 + 1) / (count[w] + self.k1 * length)
        return np.argsort(-scores, kind="stable")


class MeaningSearch:
    HINT = "Represent this sentence for searching relevant passages: "  # recommended by the bge authors

    def __init__(self, vectors, embed):
        self.vectors, self.embed = vectors, embed

    def rank(self, question):
        return np.argsort(-(self.vectors @ self.embed([self.HINT + question])[0]), kind="stable")


def merge(rankings, constant=60):
    """A passage near the top of either list scores high; near the top of both scores highest."""
    scores = Counter()
    for ranking in rankings:
        for place, index in enumerate(ranking):
            scores[int(index)] += 1 / (constant + place + 1)
    return [index for index, _ in scores.most_common()]
