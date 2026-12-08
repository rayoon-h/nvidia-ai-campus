"""상위 5명의 분기 수익률을 종목 등락과 대조해 보유를 추정한다."""
import itertools
import json
import sys

from common import ROOT, SEC, NAMES

sys.stdout.reconfigure(encoding="utf-8")
rows = [json.loads(l) for l in (ROOT / "data" / "contest1.jsonl").read_text(encoding="utf-8").splitlines()]
qs = [r for r in rows if r["type"] == "quarter"]
players = sorted(rows[-1]["players"], key=lambda p: -p["return_pct"])[:5]
sector = {s: k for k, v in SEC.items() for s in v}


def label(c):
    return "+".join(NAMES[s] for s in c)


for p in players:
    print(f"\n{p['nickname']} 최종 {p['return_pct']:+.1f}%")
    prev = 0
    for r, cum in zip(qs, p["quarter_returns"]):
        ret = ((1 + cum / 100) / (1 + prev / 100) - 1) * 100
        prev = cum
        ch = r["changes"]
        one = [s for s in ch if abs(ch[s] - ret) <= 0.3]
        eq = sorted((abs(sum(ch[s] for s in c) / k - ret), k, c) for k in (2, 3) for c in itertools.combinations(ch, k))
        eq = [(e, k, c) for e, k, c in eq if e <= 0.15]
        # 임의 비중 2종목
        two = []
        for a, b in itertools.combinations(ch, 2):
            if abs(ch[a] - ch[b]) > 1:
                w = (ret - ch[b]) / (ch[a] - ch[b])
                if 0.05 < w < 0.95:
                    two.append((a, b, w))
        top = sorted(ch, key=lambda s: -ch[s])[:3]
        if one:
            guess = "1종목 일치: " + ", ".join(NAMES[s] for s in one)
        else:
            guess = f"1종목으로 설명 안 됨 | 균등 2~3종목 후보 {len(eq)}개" + (
                ": " + ", ".join(label(c) for _, _, c in eq[:4]) if eq else "")
        print(f" Q{r['quarter']} {ret:+7.1f}% | {guess} | 최고 상승 {', '.join(f'{NAMES[s]} {ch[s]:+.0f}' for s in top)}")
