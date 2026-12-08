"""판단기 비교: 예전 read_article(scratchpad 사본) 대 지금 것. 규칙표(rules.json)는 쓰지 않고 모든 기사를 처음 본 것으로 읽는다.
모델은 연습만 학습한 것(rehearsal/judge_model_practice.json)을 쓴다 → 대회 결과가 깨끗한 시험, 연습 결과는 두 판단기에 똑같이 유리."""
import importlib.util, json, statistics as st, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
import bot as NEW
spec = importlib.util.spec_from_file_location("bot_before", sys.argv[1])
OLD = importlib.util.module_from_spec(spec); spec.loader.exec_module(OLD)
model = NEW.J.load_model(ROOT / "rehearsal/judge_model_practice.json")


def games():
    g = {}
    for l in (ROOT / "data/practice.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(l); g.setdefault(("연습", r["game"]), []).append(r)
    for f in ("contest1.jsonl", "contest2.jsonl"):
        qs = [json.loads(l) for l in (ROOT / "data" / f).read_text(encoding="utf-8").splitlines()]
        g[("대회", f[:8])] = [q for q in qs if q["type"] == "quarter" and q["news"]]
    return g


def play(rows, mod, k=1):
    cash, hits, n = 1.0, 0, 0
    for r in rows:
        score = {}
        for a in r["news"]:
            e = mod.read_article(a, model)["effect"]
            for s in mod.targets(a):
                score[s] = score.get(s, 0) + e
        top = [s for s, v in sorted(score.items(), key=lambda x: -x[1])[:k] if v > 0]
        if top:
            ret = st.mean(r["changes"].get(s, 0) for s in top)
            cash *= 1 + ret / 100
            hits += ret > 0; n += 1
    return cash, hits, n


G = games()
for k in (1, 2, 3):
    print(f"\n상위 {k}종목")
    for name, mod in (("예전", OLD), ("지금", NEW)):
        res = [play(rows, mod, k) for (kind, _), rows in G.items() if kind == "연습"]
        fin = [c for c, _, _ in res]
        print(f"  {name} 연습 {len(fin)}판: 중앙값 {st.median(fin) * 100 - 100:+.0f}% | 평균 {st.mean(fin) * 100 - 100:+.0f}% | 원금 손실 {sum(c < 1 for c in fin)}판 | 5배 이상 {sum(c >= 5 for c in fin)}판"
              f" | 고른 분기 중 오른 비율 {sum(h for _, h, _ in res)}/{sum(n for _, _, n in res)}")
        for (kind, gid), rows in G.items():
            if kind == "대회":
                c, h, n = play(rows, mod, k)
                print(f"  {name} {gid} ({len(rows)}분기): {c * 100 - 100:+.0f}% | 오른 분기 {h}/{n}")
