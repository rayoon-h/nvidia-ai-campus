"""처음 보는 기사용 판단 모델. 연습 데이터로 학습해 1부 대회 기사(학습에 안 쓴 것)로 검증한 뒤 model.json 저장."""

import glob
import json
import re
import sys

import numpy as np

from common import ROOT, SEC, NAMES, load, targets, template

sys.stdout.reconfigure(encoding="utf-8")
RULES = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))


def feats(text):
    for n in ["크레이지 유니버스", "SKY 하이", "MK소프트", *NAMES.values()]:
        text = text.replace(n, " ")
    text = re.sub(r"[0-9][0-9,.]*", "0", text)
    out = set()
    for w in re.findall(r"[가-힣A-Za-z0%]+", text):
        w = f" {w} "
        for k in (2, 3, 4):
            out.update(w[i:i + k] for i in range(len(w) - k + 1))
    return out


# 연습: 틀별 효과
seen = {}
for r in load():
    for a in r["news"]:
        seen[template(a["headline"])] = a
practice = [(a, RULES[t][0]) for t, a in seen.items()]

# 1부 대회: 제목과 실제 등락 (뒤집힌 기사는 부호를 되돌린다)
J = [json.loads(l) for f in glob.glob(str(ROOT / "logs" / "20261204-115910.jsonl")) for l in open(f, encoding="utf-8")]
qs = [d for d in J if "judgments" in d]
res = [d for d in J if "changes" in d and "flipped" in d]
contest = []
for q, r in zip(qs, res):
    arts = q["judgments"]
    sign = [-1 if a["headline"] == r["flipped"] else 1 for a in arts]
    est = np.zeros(len(arts))
    for _ in range(100):
        new = np.zeros(len(arts))
        for i, a in enumerate(arts):
            vals = []
            for s in a["targets"]:
                other = sum(sign[j] * est[j] for j, b in enumerate(arts) if j != i and s in b["targets"])
                vals.append(sign[i] * (r["changes"].get(s, 0) - other))
            new[i] = np.clip(np.mean(vals), -90, 90)
        est += 0.3 * (new - est)
    contest.append((arts, r, [(a["headline"], float(e)) for a, e in zip(arts, est)]))
flat = [x for _, _, v in contest for x in v]


def fit(samples, lam):
    docs = [feats(t) for t, _ in samples]
    vocab = {g: i for i, g in enumerate(sorted(set().union(*docs)))}
    X = np.zeros((len(docs), len(vocab)))
    for i, d in enumerate(docs):
        X[i, [vocab[g] for g in d]] = 1 / np.sqrt(len(d))
    y = np.array([v for _, v in samples])
    alpha = np.linalg.solve(X @ X.T + lam * np.eye(len(y)), y - y.mean())
    w = X.T @ alpha
    return {g: float(w[i]) for g, i in vocab.items()}, float(y.mean())


def predict(model, text):
    w, b = model
    d = feats(text)
    return b + sum(w.get(g, 0) for g in d) / np.sqrt(max(len(d), 1))


def money(model):
    """1부를 이 모델 상위 1종목으로 다시 했다면."""
    cash = 10_000_000
    for arts, r, _ in contest:
        score = {}
        for a in arts:
            e = predict(model, a["headline"])
            for s in a["targets"]:
                score[s] = score.get(s, 0) + e
        s = max(score, key=score.get)
        if score[s] > 0:
            cash *= 1 + r["changes"].get(s, 0) / 100
    return cash


variants = {"제목": lambda a: a["headline"], "제목+부제": lambda a: a["headline"] + " " + a["subheadline"],
            "제목+부제+본문": lambda a: a["headline"] + " " + a["subheadline"] + " " + a["body"]}
best = None
for name, f in variants.items():
    for lam in (0.3, 1.0):
        m = fit([(f(a), e) for a, e in practice], lam)
        strong = [(h, e) for h, e in flat if abs(e) >= 10]
        acc = np.mean([(predict(m, h) > 0) == (e > 0) for h, e in strong])
        won = money(m)
        print(f"{name} λ={lam}: 새 기사 방향 적중 {acc:.0%} ({len(strong)}건), 1부 재현 {won:,.0f}원")
        if best is None or acc > best[0]:
            best = (acc, name, lam)
_, name, lam = best
# 최종 모델: 연습 + 1부 대회 전부
final = fit([(variants[name](a), e) for a, e in practice] + flat, lam)
(ROOT / "model.json").write_text(json.dumps({"fields": name, "bias": final[1], "weights": final[0]}, ensure_ascii=False), encoding="utf-8")
# 1부에서 본 기사는 규칙표에도 넣는다
for h, e in flat:
    RULES.setdefault(template(h), [round(e, 2), 1.0 if e > 0 else 0.0, 1])
(ROOT / "rules.json").write_text(json.dumps(RULES, ensure_ascii=False, indent=0), encoding="utf-8")
print("선택:", name, lam, "| 규칙", len(RULES))
