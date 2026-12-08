"""ShiftStocks 투자 봇 (상위 1종목 집중). 같은 폴더의 rules.json 이 필요하다.

python bot.py                 # 대회 (코드를 물어본다)
python bot.py 대회코드          # 대회
python bot.py --practice      # 연습 (대회와 다른 브라우저 프로필 사용)

비상 정지: 이 창에서 q 키 (또는 STOP 파일 생성). 강제 마감은 유지된다.
강제 마감까지 끄려면 --no-force-close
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

ROOT = Path(__file__).resolve().parent
URL = "https://aishift-stock-market.vercel.app"
USER = "형나윤"
FORCE_SEC = 30  # 남은 시간이 이만큼이면 강제 마감
ORDER_MARGIN = 8  # 강제 마감 직전에는 새 주문을 시작하지 않는다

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


POS = ["사상 최대", "급증", "돌파", "완판", "호평", "승소", "수주", "계약", "확대", "상향", "흑자", "성공", "늘었", "늘어", "증가",
       "상승", "확보", "유입", "순항", "개선", "수혜", "따냈", "1위", "휩쓸", "지원", "세액공제", "활황", "폭주", "딛고",
       "확정", "완화", "수요", "폐지", "출시", "신설", "올라", "반등", "호조", "최대"]
NEG = ["감소", "급감", "하락", "폭락", "이탈", "탈취", "해지", "중단", "사고", "추락", "부실", "부담", "압박", "붕괴", "비상",
       "제한", "규제", "금지", "인상", "논란", "분쟁", "위기", "보류", "둔화", "줄어", "줄고", "줄며", "도산", "경고", "훼손",
       "불가피", "종료", "통폐합", "미달", "재검토", "우려", "절벽", "적자", "지연", "변수", "위축", "급등", "인하 요구",
       "불만", "공실", "더뎌", "엇갈려", "약세", "침해로", "부도"]
STRONG = ["사상 최대", "급증", "폭락", "전면", "폭주", "완판", "탈취", "해지 통보", "종료", "2배", "붕괴", "최종 승소", "돌파",
          "폭발", "확정", "서비스 중단", "전면 중단", "의무"]


def guess(article):
    """처음 보는 기사: 단어로 방향과 세기를 추정한다. 뒤집는 표현(…지만, 그러나) 뒤쪽을 더 믿는다."""
    def val(text):
        v = sum(w in text for w in POS) - sum(w in text for w in NEG)
        return v
    head = article.get("headline", "")
    sub = article.get("subheadline") or ""
    parts = re.split(r"지만|으나|에도 |그러나|그런데", head)
    v = val(parts[-1]) * 2 + (val(parts[0]) * -0.5 if len(parts) > 1 else 0)
    if len(parts) == 1:
        v = val(head) * 2
    v += val(sub) * 0.5
    body = article.get("body") or ""
    if body:
        tail = re.split(r"지만|으나|그러나|그런데|다만|하지만", body)[-1] if re.search(r"지만|으나|그러나|그런데|다만|하지만", body) else ""
        b = val(body) + val(tail) * 2
        v += max(-3, min(3, b)) * 0.8
    if re.search(r"그러나\s*$|그런데\s*$|은\s*$", sub.strip()):
        v = -v
    if v == 0:
        return 0
    size = 45 if any(w in head for w in STRONG) else 25
    return size if v > 0 else -size


class Bot:
    def __init__(self, code="", practice=False, no_force=False, root=ROOT):
        self.code, self.practice, self.no_force = code.strip(), practice, no_force
        self.root = Path(root)
        self.rules = json.loads((ROOT / "rules.json").read_text(encoding="utf-8"))
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        (self.root / "logs").mkdir(parents=True, exist_ok=True)
        self.md = self.root / "logs" / f"{stamp}.md"
        self.jl = self.root / "logs" / f"{stamp}.jsonl"
        self.stopfile = ROOT / "STOP"
        self.stopfile.unlink(missing_ok=True)
        self.stopped = False
        self.fsec, self.margin = FORCE_SEC, ORDER_MARGIN
        self.history = []
        self.pending = None  # 결과를 기다리는 분기
        self.players = []
        self.ranked_quarters = set()
        self.last_notice = 0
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
        score, why = {}, []
        for i, a in enumerate(news, 1):
            key = template(a["headline"])
            rule = self.rules.get(key)
            ts = targets(a)
            names = ",".join(NAMES[s] for s in ts)
            if rule:
                eff, p_up, n = rule
                conf = p_up if eff > 0 else 1 - p_up
                direction = "상승" if eff > 0 else "하락"
                self.log(f"기사{i} [{a['sector']}] {a['headline']} → {names} {direction} {eff:+.0f}% "
                         f"(확신도 {conf:.0%}, 관측 {n}회, 규칙 '{key}')")
                for s in ts:
                    score[s] = score.get(s, 0) + eff
            else:
                conf = n = None
                try:
                    eff = guess(a) or None
                except Exception:
                    eff = None
                if eff:
                    conf, n = 0.5, 0
                    self.log(f"기사{i} [{a['sector']}] {a['headline']} → {names} "
                             f"{'상승' if eff > 0 else '하락'} {eff:+.0f}% (처음 보는 기사, 단어로 추정)")
                    for s in ts:
                        score[s] = score.get(s, 0) + eff
                else:
                    self.log(f"기사{i} [{a['sector']}] {a['headline']} → {names} 모름(처음 보는 기사, 무시)")
            why.append({"headline": a["headline"], "targets": ts, "effect": eff, "confidence": conf,
                        "observations": n, "rule": key if rule else None})
        ranked = sorted(((s, max(-90, min(90, v))) for s, v in score.items()), key=lambda x: -x[1])
        self.log("예상 순위: " + ", ".join(f"{NAMES[s]} {v:+.0f}%" for s, v in ranked), ranked=ranked, judgments=why)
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
                qty = int(pf["cash"] // prices[target]) if target else 0
                jobs = [(target, qty)] if qty > 0 else []
            for stock, qty in jobs:
                left = left_now()
                if self.check_stop() or (left is not None and left <= self.fsec + self.margin):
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
        for stock in self.extras if target else []:
            _, market, pf = self.state(pg)
            price = next(x["currentPrice"] for x in market["stocks"] if x["id"] == stock)
            qty = int(pf["cash"] // price)
            if qty <= 0:
                continue
            left = left_now()
            if self.check_stop() or (left is not None and left <= self.fsec + self.margin):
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
    def close(self, pg):
        self.cancel_modal(pg)
        started = time.time()
        pg.get_by_role("button", name=re.compile("^(이번 분기 마감|마지막 분기 마감|다음 분기로)$")).click(timeout=3000)
        pg.get_by_role("button", name=re.compile("^(마감하기|진행하기)$")).click(timeout=3000)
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
            if q not in self.ranked_quarters and mine and len(scored) == len(self.players):
                rank = 1 + sum(float(v) > float(mine[0]) for v, _ in scored)
                self.ranked_quarters.add(q)
                self.log(f"Q{q} 순위 {rank}/{len(scored)}위 (수익률 {float(mine[0]):+.1f}%)", rank=rank, quarter=q)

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
                if limit:
                    # 제한시간이 짧은 대회에서는 강제 마감 시점도 줄인다 (제한시간의 20%, 5~30초)
                    self.fsec = max(5, min(FORCE_SEC, limit * 0.2))
                    self.margin = max(3, min(ORDER_MARGIN, limit * 0.1))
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
                    self.dismiss(pg)
                    continue
                if self.stopped and left is not None and time.time() - self.last_notice > 10:
                    self.last_notice = time.time()
                    self.log(f"비상 정지 상태. 남은 시간 {left:.0f}초")

                force = left is not None and left <= self.fsec and not self.no_force
                if force:
                    self.log(f"강제 마감 (남은 시간 {left:.0f}초)")
                    try:
                        self.close(pg)
                    except Exception as e:
                        self.log(f"마감 실패, 새로고침 후 재시도: {str(e).splitlines()[0]}")
                        pg.reload(timeout=8000)
                        pg.wait_for_timeout(1000)
                        self.close(pg)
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
                        self.log("기사 8건 제목: " + " / ".join(a["headline"] for a in news))
                        ranked = self.decide(news)
                        picks[q] = ranked[0][0] if ranked and ranked[0][1] > 0 else None
                        if not self.pending or self.pending["q"] != q:
                            start_cash = game.get("initialCapital") or 10_000_000
                            self.pending = {"q": q, "prices": prices, "ranked": ranked, "pick": picks[q], "assets": assets,
                                            "start": start_cash, "exp": round(ranked[0][1]) if picks[q] else 0}
                            self.save_progress()
                        self.log(f"목표 종목: {NAMES.get(picks[q], '없음(현금 보유)')}")
                        self.extras = [s for s, v in ranked if v > 0 and s != picks[q]]
                    if self.trade(pg, picks[q], left_now):
                        traded.add(q)
                else:
                    self.close(pg)
                    self.confirm_closed(pg, q, done)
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
    bot = Bot(code, practice, "--no-force-close" in flags)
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
