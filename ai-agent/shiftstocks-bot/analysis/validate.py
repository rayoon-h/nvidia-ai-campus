"""연습 데이터로만 설정을 고르고 학습 → 대회 64건으로 시험 → 대회까지 합친 최종본(judge_model.json).
rules.json 은 대회 뒤에 대회 제목이 섞였으므로 쓰지 않는다."""
import itertools
import json
import math
import random
import sys

from common import ROOT, load, targets, template

sys.path.insert(0, str(ROOT))
import judge as J  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


def effects(quarter_news, changes, flipped_index):
    """한 분기 등락에서 기사별 효과를 역산. 뒤집힌 기사는 원래 방향으로 되돌린 값."""
    sign = [-1 if i == flipped_index else 1 for i in range(len(quarter_news))]
    ts = [targets(a) for a in quarter_news]
    est = [0.0] * len(quarter_news)
    for _ in range(200):
        for i in range(len(est)):
            vals = [sign[i] * (changes.get(s, 0) - sum(sign[j] * est[j] for j in range(len(est)) if j != i and s in ts[j]))
                    for s in ts[i]]
            new = max(-90, min(90, sum(vals) / len(vals)))
            est[i] += 0.5 * (new - est[i])
    return est


practice = load()
seen = {}
for r in practice:
    fi = next((i for i, a in enumerate(r["news"]) if a["id"] == r["flippedArticleId"]), None)
    for a, e in zip(r["news"], effects(r["news"], r["changes"], fi)):
        seen.setdefault(template(a["headline"]), [a, []])[1].append(e)
keys = sorted(seen)
random.Random(0).shuffle(keys)
SAMPLES = [(seen[k][0], sum(seen[k][1]) / len(seen[k][1])) for k in keys]

rows = [json.loads(l) for l in (ROOT / "data" / "contest1.jsonl").read_text(encoding="utf-8").splitlines()]
quarters = [r for r in rows if r["type"] == "quarter"]
contest = []  # (분기, 기사, 역산 효과, 뒤집힘, 식별 불가)
for r in quarters:
    fi = next((i for i, a in enumerate(r["news"]) if a["headline"] == r["flipped"]), None)
    for i, (a, e) in enumerate(zip(r["news"], effects(r["news"], r["changes"], fi))):
        twin = sum(targets(b) == targets(a) for b in r["news"]) > 1
        contest.append((r["quarter"], a, e, i == fi, twin))


def accuracy(pairs, floor=5):
    use = [(p, t) for p, t in pairs if abs(t) >= floor]
    return sum((p > 0) == (t > 0) for p, t in use), len(use)


def simulate(preds, k):
    """preds: {id(기사): 예상}. 분기마다 점수 양수 상위 k종목에 균등 투자."""
    cash, path = 10_000_000.0, []
    for r in quarters:
        score = {}
        for a in r["news"]:
            for s in targets(a):
                score[s] = score.get(s, 0) + preds[id(a)]
        buys = [s for s, v in sorted(score.items(), key=lambda x: -x[1])[:k] if v > 0]
        if buys:
            cash *= 1 + sum(r["changes"].get(s, 0) for s in buys) / len(buys) / 100
        path.append((r["quarter"], buys, cash))
    return path


def practice_growth(preds, k):
    """연습 분기 평균 로그 성장률 (예측은 그 틀을 빼고 학습한 것)."""
    total = 0.0
    for r in practice:
        score = {}
        for a in r["news"]:
            for s in targets(a):
                score[s] = score.get(s, 0) + preds[template(a["headline"])]
        buys = [s for s, v in sorted(score.items(), key=lambda x: -x[1])[:k] if v > 0]
        if buys:
            total += math.log(max(0.05, 1 + sum(r["changes"].get(s, 0) for s in buys) / len(buys) / 100))
    return total / len(practice)


def cross_validate(cfg, cache, folds=10):
    preds = [0.0] * len(SAMPLES)
    for f in range(folds):
        model = J.train([s for i, s in enumerate(SAMPLES) if i % folds != f], cfg, cache)
        for i in range(f, len(SAMPLES), folds):
            preds[i] = J.judge(SAMPLES[i][0], model)["effect"]
    return preds


# 1) 연습 안에서만 설정 선택
table, caches = [], {}
for fields, turn, lex, lam in itertools.product((1, 2, 3), ((1.0, 1.0), (0.4, 1.4)), (0, 4, 8), (0.3, 1.0, 3.0)):
    cfg = {"fields": fields, "turn": turn, "lex": lex, "lam": lam}
    preds = cross_validate(cfg, caches.setdefault((fields, turn), {}))
    hit, n = accuracy([(p, y) for p, (_, y) in zip(preds, SAMPLES)])
    err = sum(abs(p - y) for p, (_, y) in zip(preds, SAMPLES)) / len(preds)
    table.append((hit / n, -err, cfg, preds))
table.sort(key=lambda x: (x[0], x[1]), reverse=True)
acc, err, cfg, preds = table[0]
by_key = dict(zip(keys, preds))
growth = {k: practice_growth(by_key, k) for k in (1, 2, 3)}
K = max(growth, key=growth.get)
print(f"[연습 교차검증] 틀 {len(SAMPLES)}개 | 선택 {cfg} | 방향 적중 {acc:.0%} | 평균 오차 {-err:.1f}%p")
for name, cond in (("제목만", lambda c: c["fields"] == 1), ("부제까지", lambda c: c["fields"] == 2),
                   ("본문까지", lambda c: c["fields"] == 3), ("뒤집힘 처리 없음", lambda c: c["turn"] == (1.0, 1.0)),
                   ("뒤집힘 처리", lambda c: c["turn"] != (1.0, 1.0)), ("사전 없음", lambda c: c["lex"] == 0),
                   ("사전 있음", lambda c: c["lex"] > 0)):
    print(f"   {name}: 최고 {max(x[0] for x in table if cond(x[2])):.0%}")
print("   분산 종목 수별 분기 평균 로그성장:", {k: round(v, 3) for k, v in growth.items()}, "→", K)


# 2) 연습만으로 학습 → 대회 시험
def report(label, config, strip=False, show=False):
    model = J.train(SAMPLES, config)
    arts = {id(a): ({"headline": a["headline"], "sector": a["sector"]} if strip else a) for _, a, *_ in contest}
    out = {i: J.judge(a, model) for i, a in arts.items()}
    p = {i: o["effect"] for i, o in out.items()}
    clean = accuracy([(p[id(a)], t) for _, a, t, f, tw in contest if not f])
    real = accuracy([(p[id(a)], -t if f else t) for _, a, t, f, tw in contest])
    body = accuracy([(p[id(a)], t) for _, a, t, f, tw in contest if not f and a["body"]])
    nobody = accuracy([(p[id(a)], t) for _, a, t, f, tw in contest if not f and not a["body"]])
    print(f"\n[{label}] 뒤집힘 제외 {clean[0]}/{clean[1]} = {clean[0] / clean[1]:.0%} | 실제 등락 기준(뒤집힘 포함) "
          f"{real[0]}/{real[1]} = {real[0] / real[1]:.0%} | 본문 있음 {body[0]}/{body[1]} | 본문 없음 {nobody[0]}/{nobody[1]}")
    for k in (1, 2, 3):
        path = simulate(p, k)
        print(f"   상위 {k}종목{' (연습에서 선택)' if k == K else ''}: 최종 {path[-1][2]:,.0f}원 | "
              + " ".join(f"Q{q}:{'+'.join(b) or '현금'}={c / 1e4:,.0f}만" for q, b, c in path))
    if show:
        print("\n[틀린 판단: 연습만으로 학습한 선택 설정, |역산 효과|>=5]")
        for q, a, t, f, tw in contest:
            pred = out[id(a)]
            truth = -t if f else t
            if abs(truth) >= 5 and (pred["effect"] > 0) != (truth > 0):
                print(f" Q{q} {a['headline']} | {''.join(targets(a)[:1])}{'(섹터)' if len(targets(a)) > 1 else ''} | "
                      f"판단 {pred['effect']:+.0f}({pred['strength']}) | 실제 {truth:+.0f}{' [뒤집힘]' if f else ''}"
                      f"{' [분리불가]' if tw else ''}{'' if a['body'] else ' [본문없음]'}")
        print("\n[방향은 맞았으나 강도 차이 25%p 이상]")
        for q, a, t, f, tw in contest:
            e = out[id(a)]["effect"]
            if not f and abs(t) >= 5 and (e > 0) == (t > 0) and abs(abs(e) - abs(t)) >= 25:
                print(f" Q{q} {a['headline']} | 판단 {e:+.0f} | 실제 {t:+.0f}")
        print("\n[영향 거의 없던 기사(|실제|<5)]")
        for q, a, t, f, tw in contest:
            if abs(t) < 5:
                print(f" Q{q} {a['headline']} | 판단 {out[id(a)]['effect']:+.0f} | 실제 {t:+.0f}")
    return model


report("대회 시험: 선택 설정, 제목+가진 부제·본문", cfg, show=True)
report("대회 시험: 선택 설정, 64건 모두 제목만", cfg, strip=True)
report("대회 시험: 사전 없이 학습만 (오염 없는 비교값)", next(c for _, _, c, _ in table if c["lex"] == 0))
oracle = {id(a): (-t if f else t) for _, a, t, f, _ in contest}
print("\n참고(정답을 알 때):", {k: f"{simulate(oracle, k)[-1][2]:,.0f}" for k in (1, 3)})

# 3) 최종본: 연습 + 대회
final = J.train(SAMPLES + [(a, t) for _, a, t, _, _ in contest], cfg)
final["top_k"] = K
(ROOT / "judge_model.json").write_text(json.dumps(final, ensure_ascii=False), encoding="utf-8")
p = {id(a): J.judge(a, final)["effect"] for _, a, *_ in contest}
hit, n = accuracy([(p[id(a)], t) for _, a, t, f, _ in contest if not f])
print(f"\n[최종본] 학습 {len(SAMPLES)}+{len(contest)}건 저장 | 대회 기사 재판정 {hit}/{n} (학습에 쓴 자료라 성능 지표 아님)")
