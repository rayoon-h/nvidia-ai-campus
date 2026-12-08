"""2차 대회에서 처음 본 기사의 실제 결과를 rules.json 에 넣는다 (이미 있는 틀은 그대로 둔다, 뒤집힌 기사는 제외)."""
import json, statistics as st, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
import bot as B
rules = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))
added = 0
for l in (ROOT / "data/contest2.jsonl").read_text(encoding="utf-8").splitlines():
    d = json.loads(l)
    if d["type"] != "quarter":
        continue
    ch = d["changes"]
    named = {B.targets(a)[0] for a in d["news"] if len(B.targets(a)) == 1}
    for a in d["news"]:
        key = B.template(a["headline"])
        if key in rules or d["flipped"] == a["headline"]:
            continue
        ts, sec = B.targets(a), B.SEC[a["sector"]]
        sec_arts = [x for x in d["news"] if x["sector"] == a["sector"] and len(B.targets(x)) == 3]
        free = [s for s in sec if s not in named]
        if sec_arts and not free or len(sec_arts) > 1 and len(ts) == 3:
            continue  # 섹터 몫을 가를 수 없다
        base = st.mean(ch[s] for s in free) if sec_arts else 0
        eff = round(base if len(ts) == 3 else ch[ts[0]] - base, 2)
        rules[key] = [eff, 1.0 if eff > 0 else 0.0, 1]
        added += 1
        print(f"Q{d['quarter']} {eff:+6.1f} | {key}")
(ROOT / "rules.json").write_text(json.dumps(rules, ensure_ascii=False, indent=0), encoding="utf-8")
print("추가", added, "| 전체", len(rules))
