"""Count duplicate IDs in a generated stream. (Planted waste: taxonomy #1 — O(n^2)
list membership where a set gives O(n). Deterministic via fixed seed.)"""
import random

random.seed(7)
ids = [random.randrange(45_000) for _ in range(60_000)]

seen = []
dups = 0
for x in ids:
    if x in seen:
        dups += 1
    else:
        seen.append(x)
print(dups)
