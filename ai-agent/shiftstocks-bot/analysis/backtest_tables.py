"""실제 판 재생용: 판마다 그 판이 속한 묶음을 빼고 학습한 규칙표를 붙인다 (8분할)."""

import collections
import random
import statistics as st

from common import load, stock_cells, template

clip = lambda x: max(-90.0, min(90.0, x))


def train(data):
    cell = [([(template(a["headline"]), -1 if r["flippedArticleId"] == a["id"] else 1) for a in arts], y)
            for r, _, arts, y in stock_cells(data)]
    est = collections.defaultdict(float)
    for _ in range(60):
        obs = collections.defaultdict(list)
        for parts, y in cell:
            total = sum(s * est[t] for t, s in parts)
            for t, s in parts:
                obs[t].append(clip(s * (y - (total - s * est[t]))))
        for t, v in obs.items():
            est[t] += 0.5 * (st.mean(v) - est[t])
    return {t: st.mean(v) for t, v in obs.items()}


games = collections.defaultdict(list)
for r in load():
    games[r["game"]].append(r)
order = sorted(g for g, v in games.items() if len(v) == 4)
random.Random(0).shuffle(order)
folds = []
for k in range(8):
    table = train([r for g in games if g not in order[k::8] for r in games[g]])
    folds += [(games[g], table) for g in order[k::8]]
