"""추가 백테스트(뒤집힘 시나리오 기대값, 서로 다른 기사 2종목)와 봇용 규칙 파일 생성."""

import collections
import json
import random
import statistics as st
import sys

from common import ROOT, load, stock_cells, targets, template

sys.stdout.reconfigure(encoding="utf-8")
rows = load()
clip = lambda x: max(-90.0, min(90.0, x))
PRICE0 = {"MINC": 18900, "DKCD": 10300, "CRZU": 8900, "DRBN": 115700, "SSSN": 127600, "NNBK": 29600,
          "SSEI": 288900, "CHOC": 42400, "SKYH": 2369000, "NEXT": 22000, "MKSF": 297000, "OBSD": 43200,
          "CPNG": 19600, "NVRL": 25700, "CHMK": 210000}


def train_obs(data):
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
    return obs


def train(data):
    return {t: st.mean(v) for t, v in train_obs(data).items()}


def predict(news, eff, p_flip):
    """p_flip: 뒤집힘이 있는 분기의 비율. 기사 8건에 고르게 나눈다."""
    hit = collections.defaultdict(list)
    for i, a in enumerate(news):
        for s in targets(a):
            hit[s].append(i)
    out = {}
    for s, idx in hit.items():
        vals = {i: eff.get(template(news[i]["headline"]), 0) for i in idx}
        base = clip(sum(vals.values()))
        if p_flip:
            each = p_flip / len(news)
            exp = (1 - p_flip) * base
            for i in range(len(news)):
                exp += each * (clip(sum(vals.values()) - 2 * vals[i]) if i in vals else base)
        else:
            exp = base
        out[s] = (exp, set(i for i in idx if vals[i] > 0))
    return out


def simulate(game, eff, p_flip, top):
    price, cash, hold = dict(PRICE0), 10_000_000, {}
    for r in game:
        cash += sum(n * price[s] for s, n in hold.items())
        hold, used, picks = {}, set(), []
        pred = predict(r["news"], eff, p_flip)
        for s in sorted(pred, key=lambda s: -pred[s][0]):
            if len(picks) < top and pred[s][0] > 0 and not (pred[s][1] & used):
                picks.append(s)
                used |= pred[s][1]
        for k, s in enumerate(picks):
            n = int(cash / (len(picks) - k) // price[s])
            hold[s] = n
            cash -= n * price[s]
        for s in picks:
            n = int(cash // price[s])
            hold[s] += n
            cash -= n * price[s]
        for s in price:
            price[s] = max(100, int(price[s] * (1 + r["changes"].get(s, 0) / 100) / 100 + 0.5) * 100)
    return cash + sum(n * price[s] for s, n in hold.items())


games = collections.defaultdict(list)
for r in rows:
    games[r["game"]].append(r)
complete = sorted(g for g, v in games.items() if len(v) == 4)
order = complete[:]
random.Random(0).shuffle(order)
res = collections.defaultdict(list)
for k in range(8):
    tr = [r for g in games if g not in order[k::8] for r in games[g]]
    eff = train(tr)
    pf = sum(bool(r["flippedArticleId"]) for r in tr) / len(tr)
    for g in order[k::8]:
        res["상위 1종목"].append(simulate(games[g], eff, 0, 1))
        res["뒤집힘 시나리오 기대값 1종목"].append(simulate(games[g], eff, pf, 1))
        res["서로 다른 기사 2종목"].append(simulate(games[g], eff, 0, 2))
for name, v in res.items():
    print(f"{name}: 중앙값 {st.median(v)/1e4:,.0f}만 / 하위10% {st.quantiles(v, n=10, method='inclusive')[0]/1e4:,.0f}만 / "
          f"최저 {min(v)/1e4:,.0f}만 / 5000만 이상 {100*sum(x >= 5e7 for x in v)/len(v):.0f}%")
# 틀별 [효과, 상승 확률, 관측 수]
rules = {t: [round(st.mean(v), 2), round(sum(y > 0 for y in v) / len(v), 3), len(v)] for t, v in train_obs(rows).items()}
(ROOT / "rules.json").write_text(json.dumps(rules, ensure_ascii=False, indent=0), encoding="utf-8")
