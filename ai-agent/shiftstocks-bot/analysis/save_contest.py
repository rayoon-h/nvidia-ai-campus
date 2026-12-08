"""1차 대회 로그를 data/contest1.jsonl 로 저장.
인자: 브라우저 저장소에서 복구한 기사(부제·본문) JSON. 없으면 이미 저장한 contest1.jsonl 의 본문을 재사용한다."""
import json
import re
import sys

from common import ROOT, SEC, targets

OUT = ROOT / "data" / "contest1.jsonl"
log = [json.loads(l) for l in (ROOT / "logs" / "20261204-115910.jsonl").read_text(encoding="utf-8").splitlines()]
full = {}
if len(sys.argv) > 1:
    full = json.loads(open(sys.argv[1], encoding="utf-8").read())
elif OUT.exists():
    for line in OUT.read_text(encoding="utf-8").splitlines():
        full.update({a["headline"]: a for a in json.loads(line).get("news", []) if a.get("body")})
# 마지막 분기 뉴스 화면에는 부제가 남아 있다.
screen = (ROOT / "logs" / "20261204-115910-final.txt").read_text(encoding="utf-8")
lines = [x for x in screen.splitlines() if x.strip()]

sectors = {}  # 로그 메시지의 [섹터]
for d in log:
    m = re.match(r"기사\d \[(.+?)\] (.+) → ", d["msg"])
    if m:
        sectors[m[2]] = m[1]

judged = [d for d in log if "judgments" in d]
results = [d for d in log if "changes" in d]
players = next(d["players"] for d in log if "players" in d)
with OUT.open("w", encoding="utf-8") as f:
    f.write(json.dumps({"type": "contest", "code": "1212", "quarters": 8, "roundSeconds": 60, "penaltyRate": 0.25}, ensure_ascii=False) + "\n")
    for q, (j, r) in enumerate(zip(judged, results), 1):
        news = []
        for x in j["judgments"]:
            h = x["headline"]
            a = full.get(h, {})
            sub = a.get("subheadline") or (lines[lines.index(h) + 1] if h in lines else "")
            art = {"headline": h, "sector": sectors[h], "subheadline": sub, "body": a.get("body", "")}
            assert targets(art) == x["targets"]
            news.append(art)
        f.write(json.dumps({"type": "quarter", "quarter": q, "news": news, "changes": r["changes"],
                            "flipped": None if r["flipped"] == "없음" else r["flipped"]}, ensure_ascii=False) + "\n")
    f.write(json.dumps({"type": "leaderboard", "players": players}, ensure_ascii=False) + "\n")
rows = [json.loads(l) for l in OUT.read_text(encoding="utf-8").splitlines()]
arts = [a for r in rows if r["type"] == "quarter" for a in r["news"]]
print(len(arts), "기사 | 부제", sum(bool(a["subheadline"]) for a in arts), "| 본문", sum(bool(a["body"]) for a in arts), "| 참가자", len(players))
