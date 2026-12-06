"""기사 판단 분류기 (파이썬 표준 라이브러리만). 아직 bot.py 에 연결하지 않았다.

judge(article, model) -> {"effect": 예상 등락 %, "direction": "상승"|"하락", "strength": "강"|"중"|"약"}
어떤 기사에도 반드시 방향을 낸다.
"""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAMES = ["크레이지 유니버스", "SKY 하이", "MK소프트", "aishift", "득코딩", "크레이지", "두리은행", "사성증권", "너네은행",
         "사성전자", "초콜릿", "SKY", "넥스트", "옵시디안", "콘팡", "네버라인", "체리마켓"]
# 앞을 뒤집는 표현: 뒤쪽 절에 더 큰 비중
TURN = r"지만|였으나|했으나|으나 |는데 |에도 |그러나|하지만|다만|반면"
OVERCOME = r"딛고|씻고|넘어|해소하"
TAIL = r"변수|부담|우려|과제|제한적|미지수|불가피"  # 문장 끝에 붙어 뒤집는 말
STRONG = r"사상 최대|사상 최고|역대|전면|폭락|폭등|폭증|급증|급감|급등|급락|붕괴|완판|\d배|두 배|비상|확정|폭발"
WEAK = r"소폭|검토|예고|방안|재논의|보합|완만|할 수|전망|추진|가능성|\b[1-3](\.\d)?%"
# 일반 경제 용어 사전 (+3 ~ -3)
LEX = {
    3: "사상 최대|사상 최고|완판|흑자 전환|개발 성공|최종 승소|전면 폐지|선주문|폭주|2배|3배",
    2: "급증|돌파|수주|공급 계약|계약 연장|유치|세액공제|지원 확대|편성|상향|호평|신설|휩쓸|의무 전환|따냈",
    1: "증가|늘|확대|상승|개선|확보|유입|출시|순항|올라",
    -3: "폭락|전면 금지|영업정지|해지 통보|탈취|횡령|붕괴|총파업|전면 중단|서비스 중단|서비스 종료",
    -2: "급감|부실|침해|사고|제재|과징금|인상 통보|인하 요구|도산|부도|연체|적발|통폐합|중단|비상",
    -1: "감소|줄|하락|둔화|우려|부담|압박|이탈|지연|논란|제한|위축|약세",
}


def clean(text):
    for n in NAMES:
        text = text.replace(n, " ")
    return re.sub(r"[0-9][0-9,.]*", "0", text)


def clauses(text, turn):
    """(절, 비중). turn=(앞 비중, 뒤 비중)."""
    before, after = turn
    for sent in re.split(r"(?<=[.다]) |\n+|…", text):
        if not sent.strip():
            continue
        over = re.split(OVERCOME, sent)
        if len(over) > 1:
            yield over[0], before * 0.5
            yield over[-1], after
            continue
        parts = re.split(TURN, sent)
        if len(parts) > 1:
            yield " ".join(parts[:-1]), before
            yield parts[-1], after
        else:
            yield sent, 1.0


def fields_of(a, fields):
    """(글, 비중). 본문이 길어도 제목·부제가 묻히지 않게 나눠 둔다."""
    out = [(a.get("headline", ""), 1.0)]
    if fields >= 2 and a.get("subheadline"):
        out.append((a["subheadline"], 0.7))
    if fields >= 3 and a.get("body"):
        out.append((a["body"], 0.5))
    return out


def feats(a, cfg):
    total = {}
    for text, fw in fields_of(a, cfg["fields"]):
        f = {}
        for clause, w in clauses(text, cfg["turn"]):
            words = re.findall(r"[가-힣A-Za-z0%]+", clean(clause))
            grams = set()
            for word in words:
                s = f" {word} "
                grams.update(s[i:i + k] for k in (2, 3, 4) for i in range(len(s) - k + 1))
            grams.update(x + "_" + y for x, y in zip(words, words[1:]))
            for g in grams:
                f[g] = max(f.get(g, 0), w)
        norm = math.sqrt(sum(v * v for v in f.values())) or 1
        for g, v in f.items():
            total[g] = total.get(g, 0) + fw * v / norm
    # 마지막 문단(결론)의 단어는 한 번 더 센다
    return total


def lex_score(a, cfg):
    total = 0.0
    for text, fw in fields_of(a, cfg["fields"]):
        s = n = 0.0
        for clause, w in clauses(text, cfg["turn"]):
            for score, words in LEX.items():
                hit = len(re.findall(words, clause))
                s += w * score * hit
                n += hit
        if re.search(TAIL, text[-25:]) and cfg["turn"][1] > 1:
            s -= 1.5
        total += fw * s / math.sqrt(n + 1)
    return total


def solve(A, y):
    n = len(y)
    M = [row[:] + [v] for row, v in zip(A, y)]
    for i in range(n):  # 대칭 양의 정부호라 피벗 교환이 필요 없다
        piv = M[i][i]
        for r in range(i + 1, n):
            k = M[r][i] / piv
            if k:
                M[r] = [x - k * z for x, z in zip(M[r], M[i])]
    x = [0.0] * n
    for i in range(n - 1, -1, -1):
        x[i] = (M[i][n] - sum(M[i][j] * x[j] for j in range(i + 1, n))) / M[i][i]
    return x


def dot(a, b):
    if len(b) < len(a):
        a, b = b, a
    return sum(v * b.get(g, 0) for g, v in a.items())


def train(samples, cfg, cache=None):
    """samples: [(article, 효과%)]. 릿지 회귀(쌍대형) + 사전 점수."""
    docs = [feats(a, cfg) for a, _ in samples]
    base = [cfg["lex"] * lex_score(a, cfg) for a, _ in samples]
    resid = [y - b for (_, y), b in zip(samples, base)]
    bias = sum(resid) / len(resid)
    K = [[0.0] * len(docs) for _ in docs]
    for i in range(len(docs)):
        for j in range(i + 1):
            key = None if cache is None else (id(samples[i][0]), id(samples[j][0]))
            v = cache.get(key) if key else None
            if v is None:
                v = dot(docs[i], docs[j])
                if key:
                    cache[key] = v
            K[i][j] = K[j][i] = v
        K[i][i] += cfg["lam"]
    alpha = solve(K, [r - bias for r in resid])
    w = {}
    for a, d in zip(alpha, docs):
        for g, v in d.items():
            w[g] = w.get(g, 0) + a * v
    return {"cfg": cfg, "bias": bias, "weights": w}


def judge(article, model):
    cfg = model["cfg"]
    d = feats(article, cfg)
    # 편향(학습 자료의 평균)은 방향에 쓰지 않는다: 처음 보는 기사는 단어만으로 판단.
    eff = dot(d, model["weights"]) + cfg["lex"] * lex_score(article, cfg)
    head = article.get("headline", "") + " " + article.get("subheadline", "")
    if re.search(STRONG, head):
        eff *= 1.3
    if re.search(WEAK, head):
        eff *= 0.6
    if eff == 0:
        eff = model["bias"] or -0.1
    eff = max(-90.0, min(90.0, eff))
    size = abs(eff)
    return {"effect": eff, "direction": "상승" if eff > 0 else "하락",
            "strength": "강" if size >= 30 else "중" if size >= 12 else "약"}


def load_model(path=ROOT / "judge_model.json"):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def pick(news, model, targets, k):
    """종목별 합산 점수와 매수 종목(점수가 양수인 상위 k개)."""
    score = {}
    for a in news:
        e = judge(a, model)["effect"]
        for s in targets(a):
            score[s] = score.get(s, 0) + e
    ranked = sorted(score.items(), key=lambda x: -x[1])
    return ranked, [s for s, v in ranked[:k] if v > 0]
