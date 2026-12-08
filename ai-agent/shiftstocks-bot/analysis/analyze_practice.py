"""data/practice.jsonl 요약: 기사 풀, 반복, 등락 일관성."""

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(__file__).resolve().parent.parent
rows = [json.loads(l) for l in (ROOT / "data" / "practice.jsonl").read_text(encoding="utf-8").splitlines()]

seen = defaultdict(list)  # headline -> [(row, article)]
ids, bodies = defaultdict(set), defaultdict(set)
for r in rows:
    for a in r["news"]:
        seen[a["headline"]].append((r, a))
        ids[a["headline"]].add(a["id"])
        bodies[a["headline"]].add(a["body"])

total = sum(len(v) for v in seen.values())
print("분기 수", len(rows), "기사 노출", total, "고유 제목", len(seen))
print("제목당 id가 여러 개", sum(len(v) > 1 for v in ids.values()), "본문이 여러 개", sum(len(v) > 1 for v in bodies.values()))
print("노출 횟수 분포", sorted(Counter(len(v) for v in seen.values()).items()))

known, new_by_game = set(), []
for g in sorted({r["game"] for r in rows}):
    cur = {a["headline"] for r in rows if r["game"] == g for a in r["news"]}
    new_by_game.append((g, len(cur), len(cur - known)))
    known |= cur
print("(판, 기사, 처음 본 기사)", new_by_game)

by_q = defaultdict(set)
for r in rows:
    for a in r["news"]:
        by_q[r["quarter"]].add(a["headline"])
print("분기별 고유", {q: len(v) for q, v in sorted(by_q.items())},
      "두 분기 이상 등장", sum(sum(h in v for v in by_q.values()) > 1 for h in seen))
print("섹터별 고유", Counter(v[0][1]["sector"] for v in seen.values()))
print("뒤집힘 분기", sum(r["flippedArticleId"] is not None for r in rows), "/", len(rows))

print("\n[같은 분기 구성: 섹터 기사 수 → 해당 섹터 종목 등락]")
stocks = list(rows[0]["changes"])
sectors = {"교육": "MINC DKCD CRZU".split(), "금융": "DRBN SSSN NNBK".split(), "기술": "SSEI CHOC SKYH".split(), "게임": "NEXT MKSF OBSD".split(), "물류": "CPNG NVRL CHMK".split()}
print("종목 순서", stocks)

# 같은 기사 집합(섹터 단위)이 다시 나왔을 때 등락이 같은가
combo = defaultdict(list)
for r in rows:
    for sec, ss in sectors.items():
        arts = tuple(sorted(a["headline"] for a in r["news"] if a["sector"] == sec))
        flipped = any(a["id"] == r["flippedArticleId"] and a["sector"] == sec for a in r["news"])
        combo[(sec, arts)].append((r["game"], r["quarter"], flipped, [r["changes"].get(s) for s in ss]))
rep = {k: v for k, v in combo.items() if k[1] and len(v) > 1}
print("반복된 섹터 기사 조합", len(rep))
for (sec, arts), v in list(rep.items())[:14]:
    print(sec, [h[:18] for h in arts])
    for g, q, f, c in v:
        print(f"    g{g} q{q} {'뒤집힘' if f else '      '} {c}")

mags = sorted(abs(x) for r in rows for x in r["changes"].values())
print("\n|등락| 중앙값", mags[len(mags) // 2], "90%", mags[int(len(mags) * 0.9)], "최대", mags[-1])
print("분기별 최고 상승 종목 등락", sorted(max(r["changes"].values()) for r in rows))
