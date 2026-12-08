"""연습 기사(대회 본문을 보기 전에 모은 자료)로 '본문 반전 문단' 신호를 확인한다."""
import json, re, sys
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
import bot as B
sys.stdout.reconfigure(encoding="utf-8")
rules = json.loads((B.ROOT / "rules.json").read_text(encoding="utf-8"))
arts = {}
for l in (B.ROOT / "data/practice.jsonl").read_text(encoding="utf-8").splitlines():
    for a in json.loads(l)["news"]:
        arts.setdefault(B.template(a["headline"]), a)
PIV = r"^(그러나|다만|하지만|문제는|그럼에도|반면|그런데)"
rows = []
for t, a in arts.items():
    if t not in rules: continue
    eff = rules[t][0]
    paras = [p for p in a["body"].split("\n\n") if p.strip()]
    piv = [(i, p) for i, p in enumerate(paras) if i and re.match(PIV, p)]
    rows.append((t, eff, B.title_effect(a), a, paras, piv))
print("틀", len(rows))
mode = sys.argv[1] if len(sys.argv) > 1 else "list"
if mode == "list":
    for t, eff, te, a, paras, piv in rows:
        if abs(eff) < 15: continue
        trap = (te > 0) != (eff > 0) and te != 0
        print(f"{'함정' if trap else '정직'} 실제{eff:+4.0f} 제목{te:+3.0f} | {t[:50]} || {(a['subheadline'] or '')[-22:]}")
        for i, p in piv: print(f"      [{i}/{len(paras)}] {p[:75]}")


def lex(text):
    s = 0
    for sign, table in ((1, B.GOOD), (-1, B.BAD)):
        for w, words in table.items():
            s += sign * w * len(re.findall(words, text))
    return s


def reversal(a):
    paras = [p for p in (a.get("body") or "").split("\n\n") if p.strip()]
    if len(paras) >= 8 and re.match(PIV, paras[3]):
        return paras
    return None


def signals(a):
    paras = reversal(a)
    pre = a["headline"] + " " + " ".join(paras[:3])
    post = " ".join(paras[3:7])
    sub = a.get("subheadline") or ""
    return {"post-pre": lex(post) - lex(pre), "post": lex(post), "-pre": -lex(pre), "-title": -B.title_effect(a),
            "sub그러나": -1 if re.search("그러나|그런데", sub) else 0,
            "누리다온": ("누리" in post) - ("다온" in post),
            "평가": len(re.findall("평가했다", post)) - len(re.findall("지적했다|경고했다", post))}


if mode == "test":
    sets = {"연습": [(a, eff) for t, eff, te, a, paras, piv in rows]}
    con = []
    sys.path.insert(0, str(B.ROOT / "analysis"))
    import statistics as st
    for f in ("contest1.jsonl", "contest2.jsonl"):
        for l in (B.ROOT / "data" / f).read_text(encoding="utf-8").splitlines():
            d = json.loads(l)
            if d["type"] != "quarter": continue
            ch = d["changes"]
            named = {B.targets(a)[0] for a in d["news"] if len(B.targets(a)) == 1}
            for a in d["news"]:
                if not a.get("body") or d["flipped"] == a["headline"]: continue
                ts = B.targets(a); sec = B.SEC[a["sector"]]
                has_sec = any(len(B.targets(x)) == 3 and x["sector"] == a["sector"] for x in d["news"])
                free = [s for s in sec if s not in named]
                if has_sec and not free: continue
                se = st.mean(ch[s] for s in free) if has_sec else 0
                con.append((a, se if len(ts) == 3 else ch[ts[0]] - se))
    sets["대회(본문 있는 것, 뒤집힘 제외)"] = con
    for name, data in sets.items():
        rev = [(a, e) for a, e in data if reversal(a)]
        non = [(a, e) for a, e in data if not reversal(a)]
        print(f"\n== {name}: 전체 {len(data)} | 반전형 {len(rev)} | 그 외 {len(non)}")
        print("  반전형 |효과| 평균", round(sum(abs(e) for _, e in rev) / max(1, len(rev))), "| 그 외", round(sum(abs(e) for _, e in non) / max(1, len(non))))
        keys = list(signals(rev[0][0]))
        for k in keys:
            ok = sum((signals(a)[k] > 0) == (e > 0) for a, e in rev if signals(a)[k] != 0)
            n = sum(signals(a)[k] != 0 for a, e in rev)
            print(f"  반전형 신호 {k:8}: {ok}/{n} (판정 못함 {len(rev) - n})")
        for label, fn in (("제목", B.title_effect), ("본문(기존)", B.text_effect)):
            for grp, g in (("반전형", rev), ("그 외", non)):
                big = [(a, e) for a, e in g if abs(e) >= 15]
                ok = sum((fn(a) > 0) == (e > 0) for a, e in big)
                print(f"  {label} {grp} |효과|>=15: {ok}/{len(big)}")
        if "v" in sys.argv:
            for a, e in rev:
                print("   ", round(e), signals(a), a["headline"][:40])
