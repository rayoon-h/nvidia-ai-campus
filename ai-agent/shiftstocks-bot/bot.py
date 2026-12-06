"""ShiftStocks 투자 봇. 같은 폴더에 judge.py, judge_model.json, rules.json 이 필요하다.

기사는 모두 처음 보는 것이라고 전제한다. 매 분기 기사 8건의 제목·부제·본문 전체를 읽어 판단한다 (read_article).
과거 대회·연습에서 본 기사와 제목 틀이 같을 때만 그때의 실제 결과(rules.json)를 대신 쓴다.

python bot.py                 # 대회 (코드를 물어본다)
python bot.py 대회코드          # 대회
python bot.py --practice      # 연습 (대회와 다른 브라우저 프로필 사용)

분기 마감은 사용자가 직접 누른다. 봇은 주문만 하고 기다린다.
남은 시간이 SAFE_SEC 초가 되면 페널티를 막기 위해 봇이 대신 마감한다 (끄려면 --no-force-close).
주문 뒤 봇이 바로 마감하게 하려면 --auto-close
비상 정지: 이 창에서 q 키 (또는 STOP 파일 생성). 주문만 멈추고 최후 마감은 유지된다.
"""

import ctypes
import json
import math
import msvcrt
import re
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

import judge as J

ROOT = Path(__file__).resolve().parent
URL = "https://aishift-stock-market.vercel.app"
USER = "AX2_형나윤"
SAFE_SEC = 5  # 사용자가 마감하지 않은 채 남은 시간이 이만큼이면 봇이 대신 마감 (최후 안전장치)
ORDER_MARGIN = 3  # 최후 마감 직전에는 새 주문을 시작하지 않는다 (주문 1건 약 1초)


def timing(limit):
    """분기 제한시간에 맞춘 (최후 마감 시점, 주문 여유). 20초 미만의 짧은 분기에서는 줄인다.
    10초 분기: 3초 남으면 봇이 마감, 4.5초 남을 때까지 주문을 시작한다."""
    if limit is None or limit >= 20:
        return SAFE_SEC, ORDER_MARGIN
    return max(2.5, limit * 0.3), 1.5

SEC = {
    "교육": "MINC DKCD CRZU".split(), "금융": "DRBN SSSN NNBK".split(), "기술": "SSEI CHOC SKYH".split(),
    "게임": "NEXT MKSF OBSD".split(), "물류": "CPNG NVRL CHMK".split(),
}
NAMES = {
    "MINC": "aishift", "DKCD": "득코딩", "CRZU": "크레이지", "DRBN": "두리은행", "SSSN": "사성증권",
    "NNBK": "너네은행", "SSEI": "사성전자", "CHOC": "초콜릿", "SKYH": "SKY", "NEXT": "넥스트",
    "MKSF": "MK소프트", "OBSD": "옵시디안", "CPNG": "콘팡", "NVRL": "네버라인", "CHMK": "체리마켓",
}


def targets(article):
    """제목에 회사명이 있으면 그 종목, 없으면 섹터 전체."""
    stocks = SEC.get(article["sector"], [])
    return [s for s in stocks if NAMES[s] in article["headline"]] or stocks


def template(headline):
    for name in ["크레이지 유니버스", "SKY 하이", "MK소프트", *NAMES.values()]:
        headline = headline.replace(name, "{회사}")
    return headline


GOOD = {3: "급증|사상 최대|사상 최고|완판|돌파|껑충|흑자 전환|개발 성공|폭발|역대|2배|3배|대폭 완화|폐지|선주문",
        2: "확정|선정|체결|수주|계약 연장|호평|상향|해제|완화|지원|편성|세제|세액공제|유치|흑자|승인|통과|확보|투자|신설|예산",
        1: "증가|늘|확대|상승|개선|회복|성장|절감|출시|가동|인기"}
BAD = {3: "급감|금지|정지|패소|탈취|유출|침해|총파업|붕괴|횡령|해지|중단|폐쇄|폭락|급락|압수|영업정지|비상|도산|인상 통보|인하 요구",
       2: "적자|부실|연체|적발|의혹|조사|제재|과징금|리콜|화재|사고|통폐합|철회|취소|규제 강화|전면 강화|손실|파업|해킹|오류|장애",
       1: "감소|줄|하락|둔화|우려|부담|지연|연기|압박|논란|강화|비용|이탈|약세|마진"}
OVERCOME = "딛고|씻고|접고|넘어|해소"  # 앞의 나쁜 말을 뒤집는 표현


def clause_score(text):
    parts = re.split(OVERCOME, text)
    if len(parts) > 1:  # "우려 딛고 …": 뒤쪽만 본다
        text = parts[-1]
    score = 0
    for sign, table in ((1, GOOD), (-1, BAD)):
        for weight, words in table.items():
            score += sign * weight * len(re.findall(words, text))
    return score


def text_effect(article):
    """처음 보는 기사: 제목·부제·본문의 키워드 점수. 반전 표현 뒤쪽에 더 큰 비중을 둔다."""
    total = 0.0
    body = article.get("body", "")
    paragraphs = [x for x in body.splitlines() if x.strip()]
    # 제목이 아니라 부제·본문 기준. 결론이 담기는 마지막 문단에 더 큰 비중을 둔다.
    for text, weight in ((article.get("subheadline", ""), 1.0), (body, 0.5),
                         (paragraphs[-1] if paragraphs else article.get("headline", ""), 1.0)):
        pieces = re.split("그러나|하지만|그런데|다만|지만|에도", text)
        if len(pieces) > 1:
            total += weight * (0.4 * clause_score(pieces[0]) + 1.2 * clause_score(" ".join(pieces[1:])))
        else:
            total += weight * clause_score(text)
    return max(-60.0, min(60.0, total * 8))


POS = ["사상 최대", "급증", "돌파", "완판", "호평", "승소", "수주", "계약", "확대", "상향", "흑자", "성공", "늘었", "늘어", "증가",
       "상승", "확보", "유입", "순항", "개선", "수혜", "따냈", "1위", "휩쓸", "지원", "세액공제", "활황", "폭주", "딛고",
       "확정", "완화", "수요", "폐지", "출시", "신설", "올라", "반등", "호조", "최대"]
NEG = ["감소", "급감", "하락", "폭락", "이탈", "탈취", "해지", "중단", "사고", "추락", "부실", "부담", "압박", "붕괴", "비상",
       "제한", "규제", "금지", "인상", "논란", "분쟁", "위기", "보류", "둔화", "줄어", "줄고", "줄며", "도산", "경고", "훼손",
       "불가피", "종료", "통폐합", "미달", "재검토", "우려", "절벽", "적자", "지연", "변수", "위축", "급등", "인하 요구",
       "불만", "공실", "더뎌", "엇갈려", "약세", "침해로", "부도"]
STRONG = ["사상 최대", "급증", "폭락", "전면", "폭주", "완판", "탈취", "해지 통보", "종료", "2배", "붕괴", "최종 승소", "돌파",
          "폭발", "확정", "서비스 중단", "전면 중단", "의무"]


def title_effect(article):
    """제목·부제의 단어로 방향과 세기. 뒤집는 표현(…지만, 그러나) 뒤쪽을 더 믿는다."""
    def val(text):
        return sum(w in text for w in POS) - sum(w in text for w in NEG)
    head = article.get("headline", "")
    sub = article.get("subheadline") or ""
    parts = re.split(r"지만|으나|에도 |그러나|그런데", head)
    v = val(parts[-1]) * 2 + (val(parts[0]) * -0.5 if len(parts) > 1 else 0)
    v += val(sub) * 0.5
    if re.search(r"그러나\s*$|그런데\s*$", sub.strip()):  # 부제가 "…, 그러나"로 끝나면 제목과 반대
        v = -v
    if v == 0:
        return 0
    size = 45 if any(w in head for w in STRONG) else 25
    return size if v > 0 else -size


PIVOT = r"^(그러나|다만|하지만|문제는|그럼에도|반면|그런데)"
REVERSAL_SIZE = 50  # 반전형 기사의 평균 등락 크기 (연습 48틀 평균 50%, 대회 10건 평균 56%)


def lex(text):
    score = 0
    for sign, table in ((1, GOOD), (-1, BAD)):
        for weight, words in table.items():
            score += sign * weight * len(re.findall(words, text))
    return score


def reversal_effect(article):
    """반전형 기사: 본문이 8문단 이상이고 4번째 문단이 '그러나/다만 …'으로 시작한다.
    앞 세 문단(=제목의 인상)은 미끼이고, 반전 문단부터가 실제 방향이다. 반전형이 아니면 None.

    근거 (analysis/pivot_probe.py): 연습 149틀 중 48틀이 이 유형이고 제목 단어 판단은 10/48 만 맞았다.
    '반전 뒤 − 반전 앞' 단어 점수는 연습 44/47, 대회 9/10. 부제의 '그러나'는 하락 24/25, '평가했다'는 상승 22/22.
    """
    paras = [p for p in (article.get("body") or "").split("\n\n") if p.strip()]
    if len(paras) < 8 or not re.match(PIVOT, paras[3]):
        return None
    pre = article.get("headline", "") + " " + " ".join(paras[:3])
    post = " ".join(paras[3:7])
    sub = article.get("subheadline") or ""
    diff = lex(post) - lex(pre)
    votes = 2 * ((diff > 0) - (diff < 0))
    if re.search("그러나|그런데", sub):  # 부제가 뒤집힘을 예고하면 호재 제목 → 실제 하락
        votes -= 3
    praise = len(re.findall("평가했다", post)) - len(re.findall("지적했다|경고했다", post))
    votes += 2 * ((praise > 0) - (praise < 0))
    if votes == 0:
        votes = -title_effect(article) or diff or -1
    sign = 1 if votes > 0 else -1
    return sign * REVERSAL_SIZE, {"diff": diff, "sub": bool(re.search("그러나|그런데", sub)), "praise": praise}


def read_article(article, model):
    """기사 한 건을 제목·부제·본문까지 전부 읽고 판단한다. 처음 보는 기사에도 반드시 방향을 낸다.

    먼저 반전형인지 본다 (reversal_effect). 반전형이면 반전 문단 뒤의 결론만으로 방향을 정한다.
    그 외에는 세 가지 읽기를 같은 눈금으로 맞춰 더한다 (나눗수는 1차 대회 64건에서 잰 각 점수의 표준편차):
      body  부제·본문 문장의 호재·악재 단어, 반전 표현 뒤와 마지막 문단에 큰 비중
      title 제목·부제의 단어와 강도 표현
      model 제목·부제·본문 전체의 표현을 학습한 모델 (judge.py)
    """
    chars = sum(len(article.get(k) or "") for k in ("headline", "subheadline", "body"))
    rev = reversal_effect(article)
    if rev:
        effect, detail = rev
        return {"effect": float(effect), "direction": "상승" if effect > 0 else "하락", "strength": "강",
                "kind": "반전형", "parts": {"body": 0.0, "title": 0.0, "model": 0.0}, "reversal": detail,
                "chars": chars, "has_body": True}
    body = text_effect(article) / 36
    title = title_effect(article) / 33
    model_part = J.judge(article, model)["effect"] / 20
    z = body + title + model_part
    if z == 0:
        z = model_part or -0.01
    effect = max(-90.0, min(90.0, 6 * z))
    return {"effect": effect, "direction": "상승" if z > 0 else "하락",
            "strength": "강" if abs(z) >= 3 else "중" if abs(z) >= 1.2 else "약", "kind": "일반",
            "parts": {"body": round(body, 2), "title": round(title, 2), "model": round(model_part, 2)},
            "chars": chars, "has_body": bool(article.get("body"))}


class Bot:
    def __init__(self, code="", practice=False, no_force=False, root=ROOT, auto_close=False):
        self.code, self.practice, self.no_force = code.strip(), practice, no_force
        self.auto_close = auto_close  # True 면 주문 뒤 봇이 바로 마감한다
        self.told = set()  # "직접 마감하세요" 안내를 한 분기
        self.root = Path(root)
        self.rules = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))
        self.model = J.load_model(ROOT / "judge_model.json")
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        (self.root / "logs").mkdir(parents=True, exist_ok=True)
        self.md = self.root / "logs" / f"{stamp}.md"
        self.jl = self.root / "logs" / f"{stamp}.jsonl"
        # 판 전체 기록: 분기마다 기사 전문·판단·주문·종목 등락·내 수익률·참가자 전원의 수익률과 등수
        (self.root / "data" / "games").mkdir(parents=True, exist_ok=True)
        tag = "practice" if practice else re.sub(r"[^A-Za-z0-9_-]", "_", self.code) or "contest"
        self.game_file = self.root / "data" / "games" / f"{stamp}-{tag}.jsonl"
        self.last_why = []
        self.stopfile = ROOT / "STOP"
        self.stopfile.unlink(missing_ok=True)
        self.stopped = False
        self.history = []
        self.pending = None  # 결과를 기다리는 분기
        self.players = []
        self.rank_counts = {}  # 분기별로 순위표에 집계된 인원
        self.last_notice = 0
        self.split = 1  # 목표 종목에 넣을 현금 비율의 분모 (1 = 전액)
        self.safe, self.margin = SAFE_SEC, ORDER_MARGIN  # 대회 제한시간을 알면 timing() 으로 다시 정한다
        self.extras = []  # 잔여 현금을 넣을 다음 순위 종목

    # ---------- 기록 ----------
    def log(self, text, **data):
        """화면에 찍고 .md 와 .jsonl 에 바로 쓴다."""
        now = f"{datetime.now():%H:%M:%S}"
        try:
            print(now, text, flush=True)
        except (UnicodeError, OSError):
            pass
        with self.md.open("a", encoding="utf-8") as f:
            f.write(f"{now} {text}  \n")
        with self.jl.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"time": now, "msg": text, **data}, ensure_ascii=False) + "\n")

    def save_game(self, **record):
        try:
            with self.game_file.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        except Exception as e:  # 기록 실패가 매매를 막으면 안 된다
            self.log(f"판 기록 저장 실패: {e}")

    def standings(self, q):
        """q분기까지의 순위표: 참가자별 누적 수익률, 그 분기만의 수익률, 등수."""
        rows = []
        for p in self.players:
            r = p.get("quarter_returns") or []
            if len(r) >= q and r[q - 1] is not None:
                total = float(r[q - 1])
                prev = float(r[q - 2]) if q >= 2 and r[q - 2] is not None else 0.0
                alone = round(((100 + total) / (100 + prev) - 1) * 100, 2) if prev > -100 else None
                rows.append({"nickname": p.get("nickname"), "total": total, "quarter": alone})
        rows.sort(key=lambda x: -x["total"])
        for row in rows:
            row["rank"] = 1 + sum(o["total"] > row["total"] for o in rows)
        return rows

    def save_progress(self):
        """재실행해도 요약이 이어지도록 진행 상황을 남긴다."""
        if not self.practice:
            data = {"history": self.history, "pending": self.pending}
            self.progress_file().write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def progress_file(self):
        return self.root / "logs" / f"progress-{re.sub(r'[^A-Za-z0-9_-]', '_', self.code.upper())}.json"

    # ---------- 비상 정지 ----------
    def check_stop(self):
        while msvcrt.kbhit():
            if msvcrt.getwch().lower() in ("q", "ㅂ"):
                self.stopped = True
                self.log("비상 정지: 주문을 멈춥니다. 강제 마감은 " + ("꺼짐 — 직접 마감하세요" if self.no_force else "유지"))
        if not self.stopped and self.stopfile.exists():
            self.stopped = True
            self.log("비상 정지(STOP 파일)")
        return self.stopped

    # ---------- 화면 상태 ----------
    def state(self, pg):
        raw = pg.evaluate("""() => Object.fromEntries(['game','market','portfolio'].map(k =>
            [k, (JSON.parse(localStorage.getItem('shiftstocks-'+k) || 'null') || {}).state || {}]))""")
        return raw["game"], raw["market"], raw["portfolio"]

    @staticmethod
    def remaining(game):
        contest, start = game.get("contest"), game.get("quarterStartedAt")
        if not contest or not start:
            return None
        return contest["roundSeconds"] - (time.time() * 1000 + (game.get("clockOffsetMs") or 0) - start) / 1000

    def dismiss(self, pg):
        for name in (re.compile("거래 시작 →"), "계속 진행", "확인", "닫기"):
            b = pg.get_by_role("button", name=name, exact=isinstance(name, str))
            try:
                if b.count() and b.first.is_visible():
                    b.first.click(timeout=1000)
            except Exception:
                pass

    # ---------- 판단 ----------
    def decide(self, news):
        score, why, known = {}, [], {}
        began = time.time()
        for i, a in enumerate(news, 1):
            key = template(a["headline"])
            rule = self.rules.get(key)
            ts = targets(a)
            names = ",".join(NAMES[s] for s in ts)
            read = read_article(a, self.model)  # 아는 기사든 아니든 전문을 읽는다
            if rule:
                eff, p_up, n = rule
                conf = p_up if eff > 0 else 1 - p_up
                direction = "상승" if eff > 0 else "하락"
                self.log(f"기사{i} [{a['sector']}] {a['headline']} → {names} {direction} {eff:+.0f}% "
                         f"(확신도 {conf:.0%}, 관측 {n}회, 규칙 '{key}')")
                for s in ts:
                    score[s] = score.get(s, 0) + eff
                    known[s] = known.get(s, 0) + eff
            else:
                conf = n = None
                eff = read["effect"]
                self.log(f"기사{i} [{a['sector']}] {a['headline']} → {names} 새 기사 {read['direction']}({read['strength']}) {eff:+.0f}% "
                         f"| {read['chars']:,}자 읽음{'' if read['has_body'] else ' (본문 없음!)'} "
                         + ("| 반전형: 4번째 문단 뒤 결론으로 판정" if read["kind"] == "반전형" else
                            f"| 본문 {read['parts']['body']:+.1f} 제목 {read['parts']['title']:+.1f} 모델 {read['parts']['model']:+.1f}"))
                for s in ts:
                    score[s] = score.get(s, 0) + eff
            why.append({"headline": a["headline"], "targets": ts, "effect": eff, "confidence": conf,
                        "observations": n, "rule": key if rule else None, "read": read})
        self.log(f"기사 {len(news)}건 전문 읽기·판단 {time.time() - began:.2f}초 "
                 f"(새 기사 {sum(1 for w in why if not w['rule'])}건, 과거에 본 기사 {sum(1 for w in why if w['rule'])}건)")
        ranked = sorted(((s, max(-90, min(90, v))) for s, v in score.items()), key=lambda x: -x[1])
        # 두 대회 1등은 모두 매 분기 1종목 전액이었고, 판단기 비교(analysis/eval_reader.py)에서도 1종목이 2·3종목보다 높았다.
        self.split = 1
        self.log("투자 방식: 1종목 전액 (" + ("과거에 본 기사 근거" if ranked and known.get(ranked[0][0], 0) > 0 else "본문 읽기 근거") + ")")
        self.log("예상 순위: " + ", ".join(f"{NAMES[s]} {v:+.0f}%" for s, v in ranked), ranked=ranked, judgments=why)
        self.last_why = why
        return ranked

    # ---------- 주문 ----------
    def order(self, pg, stock, side, qty, price):
        before = self.state(pg)[2].get("positions", {}).get(stock, {}).get("shares", 0)
        pg.get_by_role("link", name="거래").first.click(timeout=3000)
        pg.get_by_role("combobox", name="종목 필터").select_option(label="전체", timeout=3000)
        pg.get_by_role("button", name=re.compile("^" + re.escape(NAMES[stock]))).first.click(timeout=3000)
        pg.get_by_role("tab", name=side).click(timeout=3000)
        pg.get_by_role("textbox", name="수량").fill(str(qty), timeout=3000)
        pg.get_by_role("button", name=side, exact=True).click(timeout=3000)
        pg.get_by_role("button", name=f"{side} 실행").click(timeout=3000)
        pg.wait_for_timeout(400)
        pf = self.state(pg)[2]
        held = {NAMES[s]: p["shares"] for s, p in pf.get("positions", {}).items()}
        after = pf.get("positions", {}).get(stock, {}).get("shares", 0)
        if after != before + (qty if side == "매수" else -qty):
            raise RuntimeError(f"체결 확인 실패: {NAMES[stock]} 보유 {before} → {after}")
        self.log(f"주문 {side} {NAMES[stock]} {qty:,}주 @{price:,} = {qty * price:,}원 | 현금 {pf.get('cash'):,}원 | 보유 {held}",
                 order={"stock": stock, "side": side, "qty": qty, "price": price}, cash=pf.get("cash"), holdings=held)
        if self.pending is not None:
            self.pending.setdefault("orders", []).append(
                {"stock": stock, "name": NAMES[stock], "side": side, "qty": qty, "price": price, "amount": qty * price})
            self.save_progress()

    def trade(self, pg, target, left_now):
        """목표 외 종목을 팔고 목표를 산다. 끝까지 마치면 True."""
        for side in ("매도", "매수"):
            game, market, pf = self.state(pg)
            prices = {s["id"]: s["currentPrice"] for s in market["stocks"]}
            if side == "매도":
                now = f"Y{game['currentYear']}Q{game['currentQuarter']}"
                new = {}  # 이번 분기에 산 수량은 팔 수 없다
                for t in pf.get("transactions", []):
                    if t["type"] == "buy" and t["quarter"] == now:
                        new[t["stockId"]] = new.get(t["stockId"], 0) + t["shares"]
                jobs = [(s, p["shares"] - new.get(s, 0)) for s, p in pf.get("positions", {}).items()
                        if s != target and p["shares"] - new.get(s, 0) > 0]
            else:
                qty = int(pf["cash"] / self.split // prices[target]) if target else 0
                jobs = [(target, qty)] if qty > 0 else []
            for stock, qty in jobs:
                left = left_now()
                if self.check_stop() or (left is not None and left <= self.safe + self.margin):
                    return False
                try:
                    self.order(pg, stock, side, qty, prices[stock])
                except Exception as e:
                    self.log(f"{side} 실패 {NAMES[stock]}: {str(e).splitlines()[0]}")
                    self.cancel_modal(pg)
                    # 이번 분기에 산 주식은 팔 수 없으므로, 매도 실패는 넘어가고 매수 실패만 다시 시도한다.
                    if side == "매수":
                        return False
        # 남은 현금은 예상 수익이 양수인 다음 순위 종목에 순서대로 넣는다. 실패해도 마감은 진행한다.
        for i, stock in enumerate(self.extras if target else []):
            _, market, pf = self.state(pg)
            price = next(x["currentPrice"] for x in market["stocks"] if x["id"] == stock)
            qty = int(pf["cash"] / max(1, self.split - 1 - i) // price)
            held = sum(x["shares"] * next(m["currentPrice"] for m in market["stocks"] if m["id"] == k)
                       for k, x in pf.get("positions", {}).items())
            # 자산의 2% 미만 자투리 주문은 하지 않는다 (주문 1건에 약 1.5초, 다음 분기 매도까지 하면 3초)
            if qty <= 0 or qty * price < 0.02 * (pf["cash"] + held):
                continue
            left = left_now()
            if self.check_stop() or (left is not None and left <= self.safe + self.margin):
                return False
            try:
                self.order(pg, stock, "매수", qty, price)
            except Exception as e:
                self.log(f"잔여 현금 매수 실패 {NAMES[stock]}: {str(e).splitlines()[0]}")
                self.cancel_modal(pg)
        return True

    def cancel_modal(self, pg):
        try:
            cancel = pg.get_by_role("button", name=re.compile("^(취소|×)$"))
            if cancel.count():
                cancel.first.click(timeout=1000)
        except Exception:
            pass
        self.dismiss(pg)

    # ---------- 마감 ----------
    def close(self, pg, timeout=3000):
        started = time.time()
        confirm = pg.get_by_role("button", name=re.compile("^(마감하기|진행하기)$"))
        if not (confirm.count() and confirm.first.is_visible()):  # 사용자가 확인창을 열어 둔 경우는 바로 확인
            self.cancel_modal(pg)
            pg.get_by_role("button", name=re.compile("^(이번 분기 마감|마지막 분기 마감|다음 분기로)$")).click(timeout=timeout)
        confirm.click(timeout=timeout)
        self.log(f"분기 마감 클릭 ({time.time() - started:.1f}초)")

    # ---------- 결과 ----------
    def record_result(self, game, market, assets, prices):
        p = self.pending
        real = {s: round((prices[s] / v - 1) * 100, 1) for s, v in p["prices"].items() if s in prices}
        flip = (market.get("lastFlippedArticle") or {}).get("headline", "없음") if market.get("lastFlipped") else "없음"
        hits, misses = [], []
        self.log(f"--- Q{p['q']} 결과 | 뒤집힌 기사: {flip}")
        for s, exp in p["ranked"]:
            actual = real.get(s, 0)
            ok = exp * actual > 0
            (hits if ok else misses).append(NAMES[s])
            self.log(f"  {NAMES[s]}: 예상 {exp:+.0f}% / 실제 {actual:+.1f}% / 차이 {actual - exp:+.1f}%p / {'맞음' if ok else '틀림'}")
        total = assets / p["start"] * 100 - 100
        self.log(f"Q{p['q']} 총자산 {assets:,}원, 분기 {assets / p['assets'] * 100 - 100:+.1f}%, 누적 {total:+.1f}%",
                 changes=real, assets=assets, flipped=flip)
        board = self.standings(p["q"])
        if board:
            me = next((b for b in board if b["nickname"] == USER), None)
            self.log(f"Q{p['q']} 참가자 {len(board)}명 순위(누적): "
                     + ", ".join(f"{b['rank']}위 {b['nickname']} {b['total']:+.1f}%" for b in board[:5])
                     + (f" … 나 {me['rank']}위 {me['total']:+.1f}%" if me else ""), standings=board)
        self.save_game(type="quarter", quarter=p["q"], contest=p.get("contest"), news=p.get("news"),
                       judgments=p.get("judgments"), ranked=p["ranked"], pick=p["pick"], orders=p.get("orders", []),
                       changes=real, flipped=flip, assets_before=p["assets"], assets_after=assets,
                       return_quarter=round(assets / p["assets"] * 100 - 100, 2), return_total=round(total, 2),
                       standings=board)
        pick = p["pick"]
        self.history.append({"q": p["q"], "assets": assets, "total": round(total, 1),
                             "pick": NAMES.get(pick, "현금"), "exp": p["exp"], "real": real.get(pick, 0),
                             "hits": hits, "misses": misses, "flip": flip})
        self.pending = None
        self.save_progress()

    def log_rank(self):
        """순위표 응답에서 내 순위를 분기별로 한 번 기록한다."""
        for q in range(1, 13):
            scored = [(p["quarter_returns"][q - 1], p["nickname"]) for p in self.players
                      if len(p.get("quarter_returns") or []) >= q and p["quarter_returns"][q - 1] is not None]
            mine = [v for v, n in scored if n == USER]
            # 내 점수가 올라오면 기록하고, 집계된 인원이 늘면 다시 기록한다 (끝까지 제출하지 않는 참가자가 있다).
            if mine and len(scored) > self.rank_counts.get(q, 0):
                self.rank_counts[q] = len(scored)
                rank = 1 + sum(float(v) > float(mine[0]) for v, _ in scored)
                self.log(f"Q{q} 순위 {rank}/{len(scored)}위 (수익률 {float(mine[0]):+.1f}%)", rank=rank)
                board = self.standings(q)  # 분기 중 순위표도 바로 남긴다 (중간에 봇이 죽어도 남도록)
                self.log(f"Q{q} 참가자 {len(board)}명 수익률·등수: "
                         + ", ".join(f"{b['rank']}위 {b['nickname']} {b['total']:+.1f}%" for b in board), standings=board)
                self.save_game(type="standings", quarter=q, standings=board)

    def on_response(self, response):
        if "/rpc/get_leaderboard" in response.url and response.ok:
            try:
                self.players = response.json().get("players") or self.players
            except Exception:
                pass

    def summary(self, assets):
        top = ["# 요약", f"- 최종 자산 {assets:,}원"]
        if self.history:
            top.append(f"- 최종 수익률 {self.history[-1]['total']:+.1f}%")
        for h in self.history:
            top.append(f"- Q{h['q']}: 자산 {h['assets']:,}원 | 선택 {h['pick']} (예상 {h['exp']:+}% / 실제 {h['real']:+}%) "
                       f"| 맞힘 {', '.join(h['hits']) or '없음'} | 틀림 {', '.join(h['misses']) or '없음'} | 뒤집힘 {h['flip']}")
        body = self.md.read_text(encoding="utf-8")
        self.md.write_text("\n".join(top) + "\n\n" + body, encoding="utf-8")

    # ---------- 참가 ----------
    def join(self, pg):
        pg.goto(URL)
        pg.wait_for_timeout(1500)
        game = self.state(pg)[0]
        if (not self.practice and game.get("mode") == "contest" and game.get("phase") in ("lobby", "playing")
                and game["contest"]["code"].upper() == self.code.upper()):
            self.log("진행 중인 대회를 이어서 합니다")
            if self.progress_file().exists():
                data = json.loads(self.progress_file().read_text(encoding="utf-8"))
                self.history, self.pending = data["history"], data["pending"]
            return True
        pg.goto(URL + "/setup")
        pg.get_by_placeholder("홍길동").fill(USER)
        pg.get_by_role("combobox", name="참가 방식").select_option(label="연습" if self.practice else "대회")
        if self.practice:
            pg.get_by_role("button", name="주식 거래 시작하기").click()
        else:
            self.progress_file().unlink(missing_ok=True)
            pg.get_by_placeholder("코드를 입력하세요").fill(self.code)
            pg.get_by_role("button", name="대회 참가하기").click()
        for _ in range(60):
            pg.wait_for_timeout(500)
            if self.state(pg)[0].get("phase") in ("lobby", "playing"):
                self.log("연습 시작" if self.practice else "대회 참가 성공. 시작을 기다립니다. 창을 닫지 마세요.")
                return True
            alerts = [a for a in pg.get_by_role("alert").all_inner_texts() if a.strip()]
            if alerts:
                self.log("참가 실패: " + " / ".join(alerts))
                return False
        self.log("참가 실패: 30초 안에 대기실로 들어가지 못했습니다")
        return False

    # ---------- 진행 ----------
    def run(self, pg):
        done, traded, seen, starts, picks = set(), set(), {}, {}, {}
        reloaded, errors = set(), 0
        while True:
            try:
                pg.wait_for_timeout(400)
                self.check_stop()
                self.log_rank()
                game, market, pf = self.state(pg)
                phase = game.get("phase")
                if phase == "setup":
                    self.log("처음 화면으로 돌아갔습니다 (제외되었거나 게임이 지워짐). 종료합니다.")
                    return False
                if phase not in ("playing", "finished") or not market.get("stocks"):
                    continue
                prices = {s["id"]: s["currentPrice"] for s in market["stocks"]}
                assets = int(pf.get("cash", 0) + sum(x["shares"] * prices[s] for s, x in pf.get("positions", {}).items()))
                q = (game["currentYear"] - 1) * 4 + game["currentQuarter"]
                if self.pending and (q > self.pending["q"] or phase == "finished"):
                    self.record_result(game, market, assets, prices)
                if phase == "finished":
                    self.finish(pg, assets)
                    return True

                seen.setdefault(q, time.time())
                news = market.get("currentNews") or []
                ready = bool(news) and all(a["quarter"].endswith(f"Q{game['currentQuarter']}") for a in news)
                limit = None if self.practice else game["contest"]["roundSeconds"]
                self.safe, self.margin = timing(limit)
                start = game.get("quarterStartedAt")
                # 분기가 바뀐 직후에는 이전 분기의 시작 시각이 남아 있다. 그 값은 쓰지 않는다.
                fresh = bool(start) and start != starts.get(q - 1)
                if fresh and ready:
                    starts[q] = start

                def left_now(q=q, limit=limit, fresh=fresh):
                    if limit is None:
                        return None
                    g = self.state(pg)[0]
                    value = self.remaining(g) if fresh else None
                    return value if value is not None else limit - (time.time() - seen[q])

                left = left_now()
                # 순위 발표 중(다음 분기 시작 전)에는 화면이 가려지므로 기다린다.
                if left is not None and left > limit + 0.3:
                    seen[q] = time.time()
                    continue
                if (not self.practice and game.get("roundSubmitted", 0) >= q) or q in done:
                    if q not in done:
                        done.add(q)
                        self.log(f"Q{q} 마감 확인 (사용자가 마감)")
                    self.dismiss(pg)
                    continue
                if self.stopped and left is not None and time.time() - self.last_notice > 10:
                    self.last_notice = time.time()
                    self.log(f"비상 정지 상태. 남은 시간 {left:.0f}초")

                # 분기 시작 시각을 아직 모르면(fresh 아님) 마감하지 않는다: 순위 발표 중일 수 있다.
                force = left is not None and left <= self.safe and not self.no_force and (fresh or left <= 0)
                if force:
                    self.log(f"최후 안전장치: 봇이 대신 마감 (남은 시간 {left:.1f}초)")
                    try:
                        self.close(pg, timeout=1200)
                    except Exception as e:
                        self.log(f"마감 실패, 재시도: {str(e).splitlines()[0]}")
                        self.close(pg, timeout=1200)
                    self.confirm_closed(pg, q, done)
                    continue
                if self.check_stop():
                    continue
                if not ready or (limit is not None and not fresh):
                    if time.time() - seen[q] > 20 and q not in reloaded:
                        reloaded.add(q)
                        self.log("뉴스가 로드되지 않아 새로고침합니다")
                        pg.reload(timeout=8000)
                    continue
                if q not in traded:
                    pg.wait_for_timeout(800)
                    self.dismiss(pg)
                    if q not in picks:
                        self.log(f"=== Q{q} 시작 | 남은 시간 {'제한 없음' if left is None else f'{left:.0f}초'} | 총자산 {assets:,}원",
                                 quarter=q)
                        # 부제·본문까지 jsonl 에 남긴다 (다음 분석용)
                        self.log("기사 8건 제목: " + " / ".join(a["headline"] for a in news), news=news,
                                 contest=None if self.practice else game.get("contest"))
                        ranked = self.decide(news)
                        picks[q] = ranked[0][0] if ranked and ranked[0][1] > 0 else None
                        if not self.pending or self.pending["q"] != q:
                            start_cash = game.get("initialCapital") or 10_000_000
                            self.pending = {"news": news, "judgments": self.last_why, "orders": [],
                                            "contest": None if self.practice else game.get("contest"),
                                            "q": q, "prices": prices, "ranked": ranked, "pick": picks[q], "assets": assets,
                                            "start": start_cash, "exp": round(ranked[0][1]) if picks[q] else 0}
                            self.save_progress()
                        self.log(f"목표 종목: {NAMES.get(picks[q], '없음(현금 보유)')}")
                        self.extras = [s for s, v in ranked if v > 0 and s != picks[q]]
                    if self.trade(pg, picks[q], left_now):
                        traded.add(q)
                elif self.auto_close:
                    self.close(pg)
                    self.confirm_closed(pg, q, done)
                elif q not in self.told:
                    self.told.add(q)
                    tail = "" if left is None or self.no_force else f" {self.safe:g}초 남으면 봇이 대신 마감합니다."
                    self.log(f"Q{q} 주문 완료. 분기 마감은 직접 누르세요."
                             + ("" if left is None else f" 남은 시간 {left_now():.0f}초.") + tail)
                errors = 0
            except KeyboardInterrupt:
                raise
            except Exception as e:
                message = str(e).splitlines()[0] if str(e) else type(e).__name__
                if pg.is_closed() or "has been closed" in message:
                    self.log("브라우저가 닫혔습니다. 같은 명령으로 다시 실행하세요.")
                    return False
                errors += 1
                self.log(f"오류(계속 진행): {message}")
                self.cancel_modal(pg)
                if errors % 5 == 0:
                    try:
                        pg.reload(timeout=8000)
                    except Exception:
                        pass

    def confirm_closed(self, pg, q, done):
        pg.wait_for_timeout(1000)
        game = self.state(pg)[0]
        now = (game.get("currentYear", 1) - 1) * 4 + game.get("currentQuarter", 1)
        if game.get("phase") == "finished" or now > q or (not self.practice and game.get("roundSubmitted", 0) >= q):
            done.add(q)
            self.log(f"Q{q} 마감 확인")

    def finish(self, pg, assets):
        self.log(f"게임 종료. 최종 자산 {assets:,}원")
        if not self.practice:
            until = time.time() + 90  # 순위 발표가 끝날 때까지 기다렸다가 저장
            while time.time() < until:
                pg.wait_for_timeout(2000)
                self.log_rank()
                text = pg.locator("body").inner_text()
                if "최종 순위" in text and not re.search("순위 발표 중|집계하는 중|불러오는 중", text):
                    break
            pg.wait_for_timeout(2000)
        self.log_rank()
        pg.screenshot(path=str(self.md.with_name(self.md.stem + "-final.png")), full_page=True)
        (self.md.with_name(self.md.stem + "-final.txt")).write_text(pg.locator("body").inner_text(), encoding="utf-8")
        if self.players:
            self.log("최종 순위표 저장", players=self.players)
            total = max(len(p.get("quarter_returns") or []) for p in self.players)
            final = {str(q): self.standings(q) for q in range(1, total + 1)}
            for q, board in final.items():  # 분기 중에 덜 모였던 순위표를 최종본으로 다시 남긴다
                self.log(f"Q{q} 최종 집계 {len(board)}명: "
                         + ", ".join(f"{b['rank']}위 {b['nickname']} {b['total']:+.1f}%(분기 {b['quarter']:+.1f}%)"
                                     if b["quarter"] is not None else f"{b['rank']}위 {b['nickname']} {b['total']:+.1f}%"
                                     for b in board))
            self.save_game(type="final", assets=assets, players=self.players, standings=final)
        self.log(f"판 전체 기록: {self.game_file}")
        self.summary(assets)
        self.log(f"기록 저장: {self.md}")


def prepare_console():
    """빠른 편집(드래그 시 프로그램이 멈춤)을 끄고, 실행 중 PC 절전을 막는다."""
    try:
        kernel = ctypes.windll.kernel32
        handle = kernel.GetStdHandle(-10)
        mode = ctypes.c_uint32()
        if kernel.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel.SetConsoleMode(handle, (mode.value & ~0x0040) | 0x0080)
        kernel.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000002)
    except Exception:
        pass


def main():
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    codes = [a for a in sys.argv[1:] if not a.startswith("--")]
    practice = "--practice" in flags
    code = codes[0] if codes else ""
    if not practice and not code:
        code = input("대회 코드: ").strip()
    prepare_console()
    bot = Bot(code, practice, "--no-force-close" in flags, auto_close="--auto-close" in flags)
    with sync_playwright() as p:
        profile = ROOT / ("profile-practice" if practice else "profile")
        ctx = p.chromium.launch_persistent_context(
            str(profile), headless=False, viewport={"width": 1280, "height": 850},
            # 창이 가려지거나 최소화돼도 타이머가 느려지지 않게 한다.
            args=["--disable-background-timer-throttling", "--disable-backgrounding-occluded-windows",
                  "--disable-renderer-backgrounding"])
        pg = ctx.pages[0] if ctx.pages else ctx.new_page()
        pg.on("response", bot.on_response)
        while not bot.join(pg):
            if practice:
                break
            bot.code = input("대회 코드를 다시 입력하세요 (그만두려면 Enter): ").strip()
            if not bot.code:
                return
        bot.run(pg)
        try:
            input("엔터를 누르면 브라우저를 닫습니다.")
        except EOFError:
            pass


if __name__ == "__main__":
    main()
