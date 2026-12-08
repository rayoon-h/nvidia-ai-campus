"""뒤집힘 예측 가능성, 기사 틀별 규칙표, 판 분리 백테스트. 저장된 데이터만 사용한다."""

import collections
import math
import random
import re
import statistics as st
import sys

from common import NAMES, ROOT, SEC, load, stock_cells, targets, template

sys.stdout.reconfigure(encoding="utf-8")
rows = load()
CASH0 = 10_000_000
PRICE0 = {
    "MINC": 18900, "DKCD": 10300, "CRZU": 8900, "DRBN": 115700, "SSSN": 127600, "NNBK": 29600,
    "SSEI": 288900, "CHOC": 42400, "SKYH": 2369000, "NEXT": 22000, "MKSF": 297000, "OBSD": 43200,
    "CPNG": 19600, "NVRL": 25700, "CHMK": 210000,
}
clip = lambda x: max(-90.0, min(90.0, x))


def train(data, iterations=60):
    """틀별 효과를 합산 모델(등락 = 겨냥 기사 효과의 합, 뒤집힌 기사는 부호 반대)로 분해한다.

    돌려주는 값은 틀별 '분리된 관측값' 목록이다. 겹친 칸은 다른 기사 효과를 뺀 나머지다.
    """
    cell = []
    for r, _, arts, y in stock_cells(data):
        cell.append(([(template(a["headline"]), -1 if r["flippedArticleId"] == a["id"] else 1) for a in arts], y))
    est = collections.defaultdict(float)
    for _ in range(iterations):
        obs = collections.defaultdict(list)
        for parts, y in cell:
            total = sum(sign * est[t] for t, sign in parts)
            for t, sign in parts:
                obs[t].append(clip(sign * (y - (total - sign * est[t]))))
        for t, v in obs.items():
            est[t] += 0.5 * (st.mean(v) - est[t])
    return obs


full = train(rows)
eff = {t: st.mean(v) for t, v in full.items()}

# ---------------- 뒤집힘 ----------------
print("## flip")
fq = [r for r in rows if r["flippedArticleId"]]
print("quarters", len(rows), "with flip", len(fq))
for q in sorted({r["quarter"] for r in rows}):
    n = [r for r in rows if r["quarter"] == q]
    print("  quarter", q, sum(bool(r["flippedArticleId"]) for r in n), "/", len(n))

CONTRAST = r"그러나|하지만|다만|그런데|반면|그럼에도|지만|으나|에도"
POS = r"증가|늘|확정|최고|돌파|흑자|개선|선정|체결|확대|지원|호황|상승|해제|완화|급증|성공|통과|확보"
NEG = r"감소|줄|적발|정지|사고|연체|지연|강화|부담|하락|파업|적자|급락|금지|악화|유출|중단"


def headline_sign(h):
    return len(re.findall(POS, h)) - len(re.findall(NEG, h))


def features(i, a):
    t = template(a["headline"])
    f = {
        "배치 순서": i + 1,
        "섹터": a["sector"],
        "대상": "회사" if len(targets(a)) < 3 else "섹터",
        "제목 반전 표현": bool(re.search(CONTRAST, a["headline"])),
        "부제 반전 표현": bool(re.search(CONTRAST, a["subheadline"])),
        "본문 반전 표현 수": min(len(re.findall(r"그러나|하지만|다만|그런데|반면|그럼에도", a["body"])), 3),
    }
    if t in eff:
        hs = headline_sign(a["headline"])
        f["제목 방향(단어)과 실제 규칙"] = "중립" if hs == 0 else ("일치" if hs * eff[t] > 0 else "불일치")
        f["규칙 효과 크기"] = "40% 이상" if abs(eff[t]) >= 40 else "40% 미만"
        f["규칙 방향"] = "상승" if eff[t] > 0 else "하락"
    return f


table = collections.defaultdict(lambda: [0, 0])
for r in fq:
    for i, a in enumerate(r["news"]):
        for k, v in features(i, a).items():
            table[(k, v)][0] += a["id"] == r["flippedArticleId"]
            table[(k, v)][1] += 1
for (k, v), (hit, n) in sorted(table.items(), key=lambda x: (x[0][0], str(x[0][1]))):
    z = (hit - n / 8) / math.sqrt(n * (1 / 8) * (7 / 8))
    print(f"  | {k} | {v} | {hit} | {n} | {100 * hit / n:.1f}% | {z:+.1f} |")

groups = {False: [], True: []}
rev = {False: [0, 0], True: [0, 0]}
for r, _, arts, y in stock_cells(rows):
    if len(arts) == 1:
        t = template(arts[0]["headline"])
        if t in eff:
            f = r["flippedArticleId"] == arts[0]["id"]
            aligned = y * (1 if eff[t] > 0 else -1)
            groups[f].append(aligned)
            rev[f][0] += aligned < 0
            rev[f][1] += 1
for f, v in groups.items():
    print("  flipped" if f else "  normal", "n", len(v), "aligned mean", round(st.mean(v), 1), "median", round(st.median(v), 1),
          "median abs", round(st.median(map(abs, v)), 1), "min", round(min(v), 1), "max", round(max(v), 1), "opposite", rev[f])

# ---------------- 규칙표 ----------------
meta = {}
for r in rows:
    for a in r["news"]:
        m = meta.setdefault(template(a["headline"]), {"sector": set(), "company": len(targets(a)) < 3, "shown": 0, "flips": 0})
        m["sector"].add(a["sector"])
        m["shown"] += 1
        m["flips"] += a["id"] == r["flippedArticleId"]
lines = ["| 섹터 | 대상 | 기사 틀(제목) | 노출 | 뒤집힘 | 관측 | 상승 확률 | 중앙값 | 최소 | 최대 | 표시 |", "|---|---|---|---|---|---|---|---|---|---|---|"]
for t, m in sorted(meta.items(), key=lambda x: (sorted(x[1]["sector"]), -eff.get(x[0], -999))):
    v = full.get(t)
    stat = (f"{len(v)} | {100 * sum(y > 0 for y in v) / len(v):.0f}% | {st.median(v):+.0f} | {min(v):+.0f} | {max(v):+.0f}"
            if v else "0 | - | - | - | -")
    up = sum(y > 0 for y in v) / len(v)
    mark = "약함" if abs(st.median(v)) < 15 or 0.2 < up < 0.8 else ("관측 적음" if len(v) < 3 else "")
    lines.append(f"| {'/'.join(sorted(m['sector']))} | {'회사' if m['company'] else '섹터 3종목'} | {t.replace('|', '/')} | {m['shown']} | {m['flips']} | {stat} | {mark} |")
(ROOT / "data" / "rule_table.md").write_text("\n".join(lines), encoding="utf-8")
print("smallest |median|", sorted(round(abs(st.median(v)), 1) for v in full.values())[:8])
print("marked weak", sum("| 약함 |" in l for l in lines), "few", sum("| 관측 적음 |" in l for l in lines))
print("## rules")
print("templates", len(meta), "observed", len(full), "n>=3", sum(len(v) >= 3 for v in full.values()),
      "weak(|median|<15)", sum(abs(st.median(v)) < 15 for v in full.values()),
      "mixed(0.2<p<0.8, n>=4)", sum(len(v) >= 4 and 0.2 < sum(y > 0 for y in v) / len(v) < 0.8 for v in full.values()))
company = collections.defaultdict(int)
for m in meta.values():
    company[m["company"]] += 1
print("company/sector templates", company[True], company[False])


# ---------------- 백테스트 ----------------
def predict(news, obs):
    parts = collections.defaultdict(list)
    for a in news:
        v = obs.get(template(a["headline"]))
        for s in targets(a):
            parts[s].append((st.mean(v), sum(y > 0 for y in v) / len(v)) if v else None)
    out = {}
    for s, p in parts.items():
        known = [x for x in p if x]
        if known:
            exp = clip(sum(x[0] for x in known))
            sure = len(known) == len(p) and all(x[1] >= 0.8 for x in known if x[0] > 0)
            out[s] = (exp, sure)
    return out


def simulate(game, obs, top, min_exp, need_sure, oracle=False):
    price, cash, hold = dict(PRICE0), CASH0, {}
    for r in game:
        cash += sum(n * price[s] for s, n in hold.items())
        hold = {}
        if oracle:
            pred = {s: (v, True) for s, v in r["changes"].items()}
        else:
            pred = predict(r["news"], obs)
        ranked = sorted((s for s, (e, sure) in pred.items() if e > min_exp and (sure or not need_sure)),
                        key=lambda s: -pred[s][0])[:top]
        budget = cash / len(ranked) if ranked else 0
        for s in ranked:
            n = int(budget // price[s])
            hold[s] = n
            cash -= n * price[s]
        for s in ranked:  # 남은 현금은 순위대로 추가 매수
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

STRATEGIES = [
    ("상위 1종목 집중", 1, 0, False),
    ("상위 3종목 분산", 3, 0, False),
    ("상위 1 + 확신 기준(예상>=20%, 상승확률>=80%)", 1, 20, True),
    ("상위 3 + 확신 기준", 3, 20, True),
]


def report(title, results):
    print(f"## {title}")
    for name, vals in results.items():
        s = sorted(vals)
        p10 = st.quantiles(s, n=10, method="inclusive")[0]
        print(f"  | {name} | {len(s)} | {st.median(s) / 1e4:,.0f}만 | {p10 / 1e4:,.0f}만 | {s[0] / 1e4:,.0f}만 | "
              f"{100 * sum(v >= 5e7 for v in s) / len(s):.0f}% | {sum(v < CASH0 for v in s)} |")


def evaluate(folds):
    res = collections.defaultdict(list)
    for train_ids, test_ids in folds:
        obs = train([r for g in train_ids for r in games[g]])
        for g in test_ids:
            for name, top, m, sure in STRATEGIES:
                res[name].append(simulate(games[g], obs, top, m, sure))
            res["(참고) 사후 상한 1종목"].append(simulate(games[g], obs, 1, 0, False, oracle=True))
    return res


cut = complete[int(len(complete) * 2 / 3)]
tr = [g for g in games if g < cut]
te = [g for g in complete if g >= cut]
report(f"chronological split train games<{cut} ({len(tr)}), test {len(te)}", evaluate([(tr, te)]))

order = complete[:]
random.Random(0).shuffle(order)
folds = [([g for g in games if g not in order[k::8]], order[k::8]) for k in range(8)]
report("8-fold by game", evaluate(folds))

obs_all = train(rows)
report("in-sample (all data, optimistic)", {n: [simulate(games[g], obs_all, t, m, s_) for g in complete] for n, t, m, s_ in STRATEGIES})

cover = []
for tr_ids, te_ids in folds:
    obs = train([r for g in tr_ids for r in games[g]])
    cover += [template(a["headline"]) in obs for g in te_ids for r in games[g] for a in r["news"]]
print("test article coverage", round(100 * sum(cover) / len(cover), 1))
print("games", len(games), "complete", len(complete))
