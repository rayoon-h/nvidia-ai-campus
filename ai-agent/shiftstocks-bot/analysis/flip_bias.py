"""뒤집힌 기사가 기자, 게재일, 대상 구분, 효과 크기, 기사 틀에 치우치는지 검정. 저장된 데이터만 쓴다.

귀무가설: 뒤집힘이 있는 분기에서 8건 중 하나가 같은 확률로 뽑힌다. 이 가설로 뽑기를 반복해 p값을 구한다.
"""

import collections
import json
import random
import sys

from common import ROOT, load, targets, template

sys.stdout.reconfigure(encoding="utf-8")
rows = load()
RULES = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))
fq = [r for r in rows if r["flippedArticleId"]]
flipped = [next(i for i, a in enumerate(r["news"]) if a["id"] == r["flippedArticleId"]) for r in fq]
print("게재일 예시", [a["publishedAt"] for a in rows[0]["news"][:4]])


def size(a):
    e = abs(RULES[template(a["headline"])][0])
    return "<15%" if e < 15 else "15~30%" if e < 30 else "30~50%" if e < 50 else "50% 이상"


def order_in_quarter(r, a):
    return sorted(x["publishedAt"] for x in r["news"]).index(a["publishedAt"]) + 1


FEATURES = {
    "기자": lambda r, a: a["author"],
    "게재 월": lambda r, a: a["publishedAt"].split(".")[1],
    "게재 일(10일 단위)": lambda r, a: min((int(a["publishedAt"].split(".")[2][:2]) - 1) // 10, 2),
    "게재 시각(시)": lambda r, a: a["publishedAt"].split()[-1].split(":")[0] if ":" in a["publishedAt"] else "없음",
    "분기 내 게재 순서": order_in_quarter,
    "회사/섹터 기사": lambda r, a: "회사" if len(targets(a)) < 3 else "섹터",
    "효과 크기": lambda r, a: size(a),
    "효과 방향": lambda r, a: "상승" if RULES[template(a["headline"])][0] > 0 else "하락",
    "기사 틀": lambda r, a: template(a["headline"]),
}
keys = {name: [[f(r, a) for a in r["news"]] for r in fq] for name, f in FEATURES.items()}


def stat(table, picks):
    hit = collections.Counter(table[i][p] for i, p in enumerate(picks))
    total = collections.Counter(v for row in table for v in row)
    return sum((hit[v] - n / 8) ** 2 / (n / 8) for v, n in total.items()), hit, total


random.seed(0)
sims = [[random.randrange(8) for _ in fq] for _ in range(4000)]
print("뒤집힘 분기", len(fq))
for name, table in keys.items():
    obs, hit, total = stat(table, flipped)
    null = [stat(table, s)[0] for s in sims]
    p = sum(x >= obs for x in null) / len(null)
    print(f"\n## {name}: 값 {len(total)}개, 통계량 {obs:.1f}, p = {p:.3f}")
    if len(total) <= 12:
        for v, n in sorted(total.items(), key=lambda x: str(x[0])):
            print(f"   {v}: {hit[v]}/{n} = {100 * hit[v] / n:.1f}%")
    else:
        # 값이 많으면 가장 높은 비율과, 우연히 나올 수 있는 최대 뒤집힘 횟수를 비교한다.
        big = [v for v, n in total.items() if n >= 8]
        for v in sorted(big, key=lambda v: -hit[v] / total[v])[:5]:
            print(f"   {hit[v]}/{total[v]} = {100 * hit[v] / total[v]:.0f}%  {str(v)[:60]}")
        zero = sum(hit[v] == 0 for v in big)
        print(f"   8회 이상 노출 {len(big)}개 중 한 번도 안 뒤집힌 값 {zero}개")
        top = lambda picks: max((c / total[v] for v, c in collections.Counter(table[i][x] for i, x in enumerate(picks)).items() if total[v] >= 8), default=0)
        print(f"   최고 비율이 우연으로 나올 확률 p = {sum(top(s) >= top(flipped) for s in sims) / len(sims):.3f}")
