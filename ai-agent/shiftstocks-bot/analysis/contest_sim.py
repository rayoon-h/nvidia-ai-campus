"""대회 모의: 참가자 10명/30명에서 방식별 1등 확률. 저장된 데이터만 쓴다.

python analysis/contest_sim.py [시장 수] [--replay]
--replay: 만든 시장 대신 실제 연습 32판을 쓰고, 내 규칙표는 그 판을 빼고 학습한다.
"""

import collections
import json
import math
import random
import statistics as st
import sys
from concurrent.futures import ProcessPoolExecutor

from common import ROOT, SEC, load, stock_cells, targets, template

STOCKS = [s for ss in SEC.values() for s in ss]
PRICE0 = {"MINC": 18900, "DKCD": 10300, "CRZU": 8900, "DRBN": 115700, "SSSN": 127600, "NNBK": 29600,
          "SSEI": 288900, "CHOC": 42400, "SKYH": 2369000, "NEXT": 22000, "MKSF": 297000, "OBSD": 43200,
          "CPNG": 19600, "NVRL": 25700, "CHMK": 210000}
CASH0 = 10_000_000
rows = load()
TRUTH = {t: v[0] for t, v in json.loads((ROOT / "rules.json").read_text(encoding="utf-8")).items()}
P_FLIP = sum(bool(r["flippedArticleId"]) for r in rows) / len(rows)
clip = lambda x: -90.0 if x < -90 else 90.0 if x > 90 else x


def noise_pools():
    """단독 기사 칸의 나머지를 기사 공통 흔들림과 종목별 흔들림으로 나눈다."""
    cells = collections.defaultdict(list)
    for r, s, arts, y in stock_cells(rows):
        if len(arts) == 1 and abs(y) < 90:
            a = arts[0]
            sign = -1 if r["flippedArticleId"] == a["id"] else 1
            cells[(r["game"], r["quarter"], a["headline"])].append(y * sign - TRUTH[template(a["headline"])])
    common, idio = [], []
    for v in cells.values():
        if len(v) == 3:
            m = st.mean(v)
            common.append(m)
            idio += [(x - m) * math.sqrt(1.5) for x in v]  # 평균을 뺀 만큼 줄어든 분산 보정
    return common, idio


COMMON, IDIO = noise_pools()
SIGMA = math.sqrt(st.pvariance(COMMON) + st.pvariance(IDIO))
Z = [st.NormalDist().inv_cdf((i + 0.5) / 15) for i in range(15)]


def next_price(price, change):
    return max(100, int(price * (1 + change / 100) / 100 + 0.5) * 100)


def parse(news):
    return [(template(a["headline"]), targets(a)) for a in news]


def make_changes(arts, rng):
    flip = rng.randrange(len(arts)) if rng.random() < P_FLIP else -1
    total = {}
    for i, (t, ts) in enumerate(arts):
        shared = rng.choice(COMMON)
        base = (TRUTH[t] + shared) * (-1 if i == flip else 1)
        for s in ts:
            total[s] = total.get(s, 0) + base + rng.choice(IDIO)
    return {s: clip(v) for s, v in total.items()}


def scores(arts, table, err=None):
    """종목별 효과 합과 근거 기사."""
    out, why = {}, {}
    for i, (t, ts) in enumerate(arts):
        if t not in table:
            continue
        e = table[t] + (err.get(t, 0) if err else 0)
        for s in ts:
            out[s] = out.get(s, 0) + e
            why.setdefault(s, []).append((i, e))
    return out, why


def realized_ev(why, price, n_news):
    """뒤집힘과 흔들림, 100원 반올림, 최저 100원을 반영한 기대 수익률(%)."""
    out = {}
    each = P_FLIP / n_news
    for s, items in why.items():
        base = sum(e for _, e in items)
        sd = SIGMA * math.sqrt(len(items))
        scenarios = [(1 - each * len(items), base)] + [(each, base - 2 * e) for _, e in items]
        ev = 0.0
        for w, mean in scenarios:
            ev += w * sum(next_price(price[s], clip(mean + sd * z)) for z in Z) / len(Z)
        out[s] = (ev / price[s] - 1) * 100
    return out


def rebalance(cash, hold, price, first, rest, spread=1):
    """전부 팔고 first를 spread 등분해 산 뒤, rest 순서로 남은 현금을 쓴다."""
    cash += sum(n * price[s] for s, n in hold.items())
    hold = {}
    for k, s in enumerate(first[:spread]):
        n = cash // price[s] if spread == 1 else (cash // (len(first[:spread]) - k)) // price[s]
        if n:
            hold[s] = n
            cash -= n * price[s]
    for s in rest:
        n = cash // price[s]
        if n:
            hold[s] = hold.get(s, 0) + n
            cash -= n * price[s]
    return cash, hold


MINE = ["(a) 현재 방식", "(a1) 현재+잔여현금만", "(a+) 현재+잔여현금+반올림", "(b) 오차 0.5%p", "(b) 오차 5%p", "(b) 오차 11%p",
        "(c) 뒤지면 전환", "(d) b(0.5)+c", "(d) b(5)+c"]


def my_pick(name, ev, why, leading):
    ranked = sorted((s for s in ev if ev[s] > 0), key=lambda s: -ev[s])
    if not ranked:
        return None, []
    top = ranked[0]
    pick = top
    tau = {"(b) 오차 0.5%p": 0.5, "(b) 오차 5%p": 5, "(b) 오차 11%p": 11, "(d) b(0.5)+c": 0.5, "(d) b(5)+c": 5}.get(name)
    switch = name.startswith(("(c)", "(d)")) and not leading
    if switch:
        used = {i for i, e in why[top] if e > 0}
        pick = next((s for s in ranked[1:] if not used & {i for i, e in why[s] if e > 0}), top)
    elif tau is not None and len(ranked) > 1 and ev[top] - ev[ranked[1]] <= tau:
        pick = ranked[1]
    return pick, [s for s in ranked if s != pick]


def play_market(quarters, my_table, cfg, rng):
    """quarters: [(arts, changes)]. 돌려주는 값: 상대 수익률 목록, {내 방식: 수익률}."""
    n_rule, n_div, n_rand = cfg["mix"]
    opponents = []
    for kind, count in (("rule", n_rule), ("div", n_div), ("rand", n_rand)):
        for k in range(count):
            err = {t: rng.gauss(0, cfg["sigma"]) for arts, _ in quarters for t, _ in arts} if kind != "rand" else None
            order = STOCKS[:]
            if cfg["tie"] == "random":
                rng.shuffle(order)
            opponents.append({"kind": kind, "err": err, "order": {s: i for i, s in enumerate(order)},
                              "reuse": rng.random() < cfg["reuse"], "chase": kind == "rule" and rng.random() < cfg.get("chase", 0), "cash": CASH0, "hold": {}})
    my_err = {t: rng.gauss(0, cfg["my_sigma"]) for arts, _ in quarters for t, _ in arts}
    mine = {name: {"cash": CASH0, "hold": {}} for name in MINE}
    price = dict(PRICE0)
    for arts, changes in quarters:
        worth = lambda p: p["cash"] + sum(n * price[s] for s, n in p["hold"].items())
        best_other = max(worth(p) for p in opponents)
        totals = [worth(p) for p in opponents]
        mine_a = worth(mine["(a+) 현재+잔여현금+반올림"])  # 상대가 보는 선두 판단용 (내 대표 값)
        leader = max(totals + [mine_a])
        for p, total in zip(opponents, totals):
            if p["kind"] == "rand":
                pick = rng.choice(STOCKS)
                p["cash"], p["hold"] = rebalance(p["cash"], p["hold"], price, [pick], [])
                continue
            sc, why_o = scores(arts, TRUTH, p["err"])
            ranked = sorted((s for s in sc if sc[s] > 0), key=lambda s: (-round(sc[s], 6), p["order"][s]))
            spread = 3 if p["kind"] == "div" else 1
            if p["chase"] and total < leader and ranked:  # 뒤지면 다른 기사에 근거한 종목으로
                used = {i for i, e in why_o[ranked[0]] if e > 0}
                alt = next((s for s in ranked[1:] if not used & {i for i, e in why_o[s] if e > 0}), None)
                if alt:
                    ranked = [alt] + [s for s in ranked if s != alt]
            rest = ranked[spread:] if p["reuse"] else []
            p["cash"], p["hold"] = rebalance(p["cash"], p["hold"], price, ranked, rest, spread)
        sc, why = scores(arts, my_table, my_err)
        ev = realized_ev(why, price, len(arts))
        for name, p in mine.items():
            if name == "(a) 현재 방식":
                ranked = sorted(sc, key=lambda s: -sc[s])
                first = ranked[:1] if ranked and sc[ranked[0]] > 0 else []
                p["cash"], p["hold"] = rebalance(p["cash"], p["hold"], price, first, [])
            elif name == "(a1) 현재+잔여현금만":
                ranked = sorted((s for s in sc if sc[s] > 0), key=lambda s: -sc[s])
                p["cash"], p["hold"] = rebalance(p["cash"], p["hold"], price, ranked[:1], ranked[1:])
            else:
                pick, rest = my_pick(name, ev, why, worth(p) >= best_other)
                p["cash"], p["hold"] = rebalance(p["cash"], p["hold"], price, [pick] if pick else [], rest)
        price = {s: next_price(v, changes.get(s, 0)) for s, v in price.items()}
    pct = lambda p: round((p["cash"] + sum(n * price[s] for s, n in p["hold"].items())) / CASH0 * 100 - 100, 2)
    return [pct(p) for p in opponents], {name: pct(p) for name, p in mine.items()}


def run(args):
    label, cfg, markets, replay, seed = args
    rng = random.Random(seed)
    share = collections.defaultdict(list)
    solo, joint, finals = collections.Counter(), collections.Counter(), collections.defaultdict(list)
    if replay:
        from backtest_tables import folds
        folds_count = folds
    for m in range(markets):
        if replay:
            game, table = folds[m % len(folds)]
            quarters = [(parse(r["news"]), r["changes"]) for r in game]
        else:
            table = TRUTH
            quarters = []
            for r in rng.sample(rows, 4):
                arts = parse(r["news"])
                quarters.append((arts, make_changes(arts, rng)))
        others, mine = play_market(quarters, table, cfg, rng)
        best = max(others)
        for name, v in mine.items():
            k = others.count(best) + 1 if v == best else 1
            share[name].append(1 / k if v >= best else 0)
            solo[name] += v > best
            joint[name] += v >= best
            finals[name].append(v)
    base = share["(a+) 현재+잔여현금+반올림"]
    lines = [f"\n## {label} (시장 {markets:,}개)",
             "| 방식 | 1등 확률 | a+ 대비(±95%) | 단독 1등 | 공동 포함 | 중앙값(만원) | 5,000만 이상 |", "|---|---|---|---|---|---|---|"]
    for name in MINE:
        diff = [x - y for x, y in zip(share[name], base)]
        if replay:  # 같은 판을 여러 번 쓰므로 판 단위로 묶어 오차를 낸다
            diff = [st.mean(diff[i::len(folds_count)]) for i in range(len(folds_count))]
        ci = 1.96 * st.pstdev(diff) / math.sqrt(len(diff))
        f = finals[name]
        lines.append(f"| {name} | {100 * st.mean(share[name]):.1f}% | {100 * st.mean(diff):+.1f} (±{100 * ci:.1f}) | "
                     f"{100 * solo[name] / markets:.1f}% | {100 * joint[name] / markets:.1f}% | "
                     f"{(st.median(f) + 100) * 10:,.0f} | {100 * sum(v >= 400 for v in f) / len(f):.0f}% |")
    return "\n".join(lines)


def configs():
    base = {"sigma": 5, "my_sigma": 2, "reuse": 0.5, "tie": "random"}
    mixes = {10: (6, 2, 1), 30: (22, 5, 2)}
    variants = [("기본", {}), ("상대의 동점 선택이 목록 첫 종목", {"tie": "list"}), ("상대가 잔여 현금을 안 씀", {"reuse": 0.0}),
                ("상대 전원이 잔여 현금 사용", {"reuse": 1.0}), ("상대 규칙표 오차 큼(10%p)", {"sigma": 10}),
                ("상대 규칙표 오차 작음(2%p)", {"sigma": 2}),
                ("상대 규칙봇의 30%도 (c) 사용", {"chase": 0.3}), ("상대 규칙봇 전원이 (c) 사용", {"chase": 1.0})]
    for size, mix in mixes.items():
        for name, change in variants:
            yield f"{size}명 · {name}", {**base, **change, "mix": mix}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    markets = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 20000
    replay = "--replay" in sys.argv
    jobs = [(label, cfg, markets, replay, 1000 + i) for i, (label, cfg) in enumerate(configs())
            if (not replay or label.endswith("기본")) and ("--chase" not in sys.argv or "(c)" in label)]
    print(f"흔들림 표준편차 {SIGMA:.1f}%p (공통 {st.pstdev(COMMON):.1f}, 종목 {st.pstdev(IDIO):.1f}), 뒤집힘 {P_FLIP:.0%}")
    with ProcessPoolExecutor() as pool:
        for text in pool.map(run, jobs):
            print(text, flush=True)


if __name__ == "__main__":
    main()
