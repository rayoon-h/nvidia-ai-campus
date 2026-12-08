"""두 대회 참가자 전원의 분기 수익률을 종목 등락과 대조해 보유를 역산한다."""
import itertools
import json
import statistics as st
import sys

from common import ROOT, SEC, NAMES, targets

sys.stdout.reconfigure(encoding="utf-8")


def load(name):
    rows = [json.loads(l) for l in (ROOT / "data" / name).read_text(encoding="utf-8").splitlines()]
    return [r for r in rows if r["type"] == "quarter"], rows[-1]["players"]


def qrets(p):
    prev, out = 0, []
    for c in p["quarter_returns"]:
        if c is None:
            out.append(None)
            continue
        out.append(((1 + c / 100) / (1 + prev / 100) - 1) * 100)
        prev = c
    return out


def single(r, ch):
    """전액 1종목(잔돈 5% 이내)으로 설명되는 종목들."""
    return [s for s, c in ch.items() if abs(c) >= 3 and (abs(r - c) <= 0.35 or (0.95 <= r / c <= 1.0))]


def classify(r, ch):
    if r is None:
        return "기록없음", []
    if abs(r) < 0.05:
        return "현금", []
    one = single(r, ch)
    if one:
        return "1종목", one
    if abs(r + 25) < 0.05:
        return "페널티(현금)", []
    r2 = ((1 + r / 100) / 0.75 - 1) * 100
    one = single(r2, ch)
    if one:
        return "페널티+1종목", one
    secs = [k for k, v in SEC.items() if abs(st.mean(ch[s] for s in v) - r) <= 0.5]
    if secs:
        return "섹터균등", secs
    eq = [c for k in (2, 3) for c in itertools.combinations(ch, k) if abs(sum(ch[s] for s in c) / k - r) <= 0.25]
    return "분산", eq


for fname, title in (("contest1.jsonl", "1차 대회 (8분기·60초)"), ("contest2.jsonl", "2차 대회 (4분기·30초)")):
    qs, players = load(fname)
    players = sorted(players, key=lambda p: -(p["return_pct"] or 0))
    print(f"\n######## {title} | 참가자 {len(players)}명")
    print("\n[분기별 등락] 최고 종목 / 섹터 평균")
    for r in qs:
        ch = r["changes"]
        top = sorted(ch, key=lambda s: -ch[s])[:3]
        secavg = {k: st.mean(ch[s] for s in v) for k, v in SEC.items()}
        print(f" Q{r['quarter']} 최고 " + ", ".join(f"{NAMES[s]} {ch[s]:+.0f}" for s in top)
              + " | 섹터 " + ", ".join(f"{k} {v:+.0f}" for k, v in secavg.items()))
    oracle = 1
    for r in qs:
        oracle *= 1 + max(r["changes"].values()) / 100
    print(f" 매 분기 최고 종목 전액(사후 상한): {oracle * 100 - 100:+.0f}%")

    print("\n[참가자별 분기 수익률과 추정 보유]")
    tally = [dict() for _ in qs]
    kind_count = {}
    stats = []
    for p in players:
        rs = qrets(p)
        cells, n1, nmix, ncash, npen, hit, cap = [], 0, 0, 0, 0, 0, []
        for i, (r, q) in enumerate(zip(rs, qs)):
            kind, who = classify(r, q["changes"])
            best = max(q["changes"].values())
            if kind == "1종목":
                n1 += 1
                lab = "/".join(NAMES[s] for s in who)
                for s in who:
                    tally[i][s] = tally[i].get(s, 0) + 1 / len(who)
            elif kind == "페널티+1종목":
                npen += 1
                lab = "페널티+" + "/".join(NAMES[s] for s in who)
            elif kind == "현금":
                ncash += 1
                lab = "현금"
            elif kind == "페널티(현금)":
                npen += 1
                lab = "페널티"
            elif kind == "섹터균등":
                nmix += 1
                lab = "섹터:" + "/".join(who)
            elif kind == "분산":
                nmix += 1
                lab = "분산"
            else:
                lab = "-"
            if r is not None:
                hit += r > 0
                cap.append(r / best if best > 0 else 0)
            cells.append(f"{r:+6.1f} {lab}" if r is not None else "   -")
        n = sum(r is not None for r in rs)
        stats.append((p["nickname"], p["return_pct"], n1, nmix, ncash, npen, hit, n))
        print(f" {p['nickname']:<8} {p['return_pct'] if p['return_pct'] is not None else 0:+8.1f}% | " + " | ".join(cells))

    print("\n[분기별 1종목 전액으로 확인된 선택 수]")
    for i, q in enumerate(qs):
        ch = q["changes"]
        print(f" Q{q['quarter']} " + ", ".join(f"{NAMES[s]}({ch[s]:+.0f}) {n:.1f}명" for s, n in sorted(tally[i].items(), key=lambda x: -x[1])))

    print("\n[유형별 성과] 집중 = 1종목 전액 분기가 절반 이상")
    groups = {"집중": [], "분산·혼합": [], "거의 현금": []}
    for nick, ret, n1, nmix, ncash, npen, hit, n in stats:
        if ret is None or n == 0:
            continue
        g = "집중" if n1 >= n / 2 else ("거의 현금" if ncash + npen >= n * 0.75 else "분산·혼합")
        groups[g].append(ret)
    for g, v in groups.items():
        if v:
            print(f" {g}: {len(v)}명 | 중앙값 {st.median(v):+.0f}% | 최고 {max(v):+.0f}% | 최저 {min(v):+.0f}% | 원금 초과 {sum(x > 0 for x in v)}명")
