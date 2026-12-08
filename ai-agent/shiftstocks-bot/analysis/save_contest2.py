"""2차 대회(코드 1111, 4분기·30초)를 data/contest2.jsonl 로 저장.
가격: 대회 브라우저 프로필의 localStorage(shiftstocks-market) 기록에서 복구.
기사: Q2·Q3 는 봇 로그(제목만), Q4 는 localStorage(본문 포함). Q1 기사는 남아 있지 않다."""
import json
import re
import struct
import sys

from common import ROOT

sys.stdout.reconfigure(encoding="utf-8")
b = (ROOT / "profile/Default/Local Storage/leveldb/000020.log").read_bytes()
recs, cur, pos = [], b"", 0
while pos + 7 <= len(b):
    left = 32768 - pos % 32768
    if left < 7:
        pos += left
        continue
    _, ln, ty = struct.unpack("<IHB", b[pos:pos + 7])
    data = b[pos + 7:pos + 7 + ln]
    pos += 7 + ln
    if ty == 1:
        recs.append(data)
    elif ty == 2:
        cur = data
    elif ty == 3:
        cur += data
    elif ty == 4:
        recs.append(cur + data)
market = None
key = '{"state":{"stocks"'.encode("utf-16le")
for r in recs:
    i = r.find(key)
    if i >= 0:
        obj, _ = json.JSONDecoder().raw_decode(r[i:].decode("utf-16le", errors="replace"))
        if any(p.get("quarterLabel") == "Y1Q4" for p in obj["state"]["stocks"][0]["priceHistory"]):
            market = obj["state"]
assert market, "대회 가격 기록을 찾지 못함"
prices = {s["id"]: [p["price"] for p in s["priceHistory"] if p.get("quarterLabel")] for s in market["stocks"]}

log = [json.loads(l) for l in (ROOT / "logs/20261204-123300.jsonl").read_text(encoding="utf-8").splitlines()]
news = {1: [], 2: [], 3: [], 4: [{k: a[k] for k in ("headline", "sector", "subheadline", "body")} for a in market["currentNews"]]}
q = None
for d in log:
    if "quarter" in d:
        q = d["quarter"]
    m = re.match(r"기사\d \[(.+?)\] (.+) → ", d["msg"])
    if m:
        news[q].append({"headline": m[2], "sector": m[1], "subheadline": "", "body": ""})
flipped = {2: None, 3: None, 4: market["lastFlippedArticle"]["headline"] if market.get("lastFlipped") else None}
players = next(d["players"] for d in log if "players" in d)
out = ROOT / "data" / "contest2.jsonl"
with out.open("w", encoding="utf-8") as f:
    f.write(json.dumps({"type": "contest", "code": "1111", "quarters": 4, "roundSeconds": 30, "penaltyRate": 0.25}, ensure_ascii=False) + "\n")
    for qi in range(1, 5):
        ch = {s: round((p[qi] / p[qi - 1] - 1) * 100, 1) for s, p in prices.items()}
        f.write(json.dumps({"type": "quarter", "quarter": qi, "news": news[qi], "changes": ch,
                            "start_prices": {s: p[qi - 1] for s, p in prices.items()},
                            "flipped": flipped.get(qi, "모름")}, ensure_ascii=False) + "\n")
    f.write(json.dumps({"type": "leaderboard", "players": players}, ensure_ascii=False) + "\n")
print("저장", out, "| 기사 수", {k: len(v) for k, v in news.items()}, "| 참가자", len(players))
