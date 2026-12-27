"""Scores private universities on fit for an AI enabled campus: python universities/score.py

Every feature is scaled 0 to 100 inside the list, multiplied by its weight and added up.
The last step changes the weights at random 5,000 times to see how stable the ranking is.
"""
import csv
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
WEIGHTS = {"open_slot": 30, "outcome_room": 20, "resources": 20, "engineering": 20, "visibility_gap": 10}
OPEN_SLOT = {"none": 100, "partial": 60, "campus": 0}


def scale(values):
    values = np.array(values, dtype=float)
    return 100 * (values - values.min()) / (values.max() - values.min())


def load():
    with open(HERE / "universities.csv", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    number = lambda key: np.array([float(r[key]) for r in rows])
    features = {
        "open_slot": np.array([OPEN_SLOT[r["ai_deal_level"]] for r in rows], dtype=float),
        "outcome_room": scale(100 - number("go")),
        "resources": scale(number("tlr")),
        # rank 1 gives 100, rank 100 gives 1, not in the engineering top 100 gives 0
        "engineering": np.array([101 - float(r["nirf_engg_rank"]) if r["nirf_engg_rank"] else 0 for r in rows]),
        "visibility_gap": scale(number("tlr") - number("pr")),
    }
    return rows, features


def total(features, weights):
    return sum(features[k] * weights[k] for k in WEIGHTS) / sum(weights.values())


def stability(features, runs=5000, seed=7):
    """Each run multiplies every weight by a random number between 0.5 and 1.5."""
    random = np.random.default_rng(seed)
    count = len(features["open_slot"])
    top5, top25 = np.zeros(count), np.zeros(count)
    for _ in range(runs):
        weights = {k: w * random.uniform(0.5, 1.5) for k, w in WEIGHTS.items()}
        order = np.argsort(-total(features, weights))
        top5[order[:5]] += 1
        top25[order[:25]] += 1
    return 100 * top5 / runs, 100 * top25 / runs


if __name__ == "__main__":
    rows, features = load()
    scores = total(features, WEIGHTS)
    top5, top25 = stability(features)
    print("rank  fit   top5%  top25%  university (features: " + ", ".join(WEIGHTS) + ")")
    for place, i in enumerate(np.argsort(-scores), 1):
        parts = " ".join(f"{features[k][i]:4.0f}" for k in WEIGHTS)
        print(f"{place:3}  {scores[i]:5.1f}  {top5[i]:4.0f}   {top25[i]:4.0f}   {rows[i]['name'][:46]:46} {parts}  NIRF {rows[i]['nirf_univ_rank']}")
