"""대회 리허설. 사이트 화면은 그대로 쓰고, 대회 서버 응답(/api/game, Supabase)은 이 PC에서 흉내 낸다.

대회 관련 요청은 실제 서버로 보내지 않는다. 가짜 서버는 번들 코드를 읽고 만든 추정이므로 실제와 다를 수 있다.
사용법: python analysis/rehearsal.py [normal|user|stop|restart|badcode|hang|keys] [분기 제한시간(초)]
new: 처음 보는 기사만 (1차 대회 Q5~Q8, 규칙표 끔, 연습만 학습한 모델). 아무도 마감하지 않음.
normal: 아무도 마감하지 않음 → 최후 안전장치가 마감.  user: 주문 완료 2초 뒤 사용자가 마감 버튼을 누른 것처럼 흉내.
"""

import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import bot as botmod  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
SCENARIO = sys.argv[1] if len(sys.argv) > 1 else "normal"
ROUND = int(sys.argv[2]) if len(sys.argv) > 2 else 70
BREAK, LOBBY, QUARTERS = 8, 5, 4
PRICES = {"MINC": 18900, "DKCD": 10300, "CRZU": 8900, "DRBN": 115700, "SSSN": 127600, "NNBK": 29600,
          "SSEI": 288900, "CHOC": 42400, "SKYH": 2369000, "NEXT": 22000, "MKSF": 297000, "OBSD": 43200,
          "CPNG": 19600, "NVRL": 25700, "CHMK": 210000}
rows = [json.loads(l) for l in (ROOT / "data" / "practice.jsonl").read_text(encoding="utf-8").splitlines()]
GAME = {r["quarter"]: r for r in rows if r["game"] == 5}
if SCENARIO == "new":
    GAME = {}
    for line in (ROOT / "data" / "contest1.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["type"] == "quarter" and r["quarter"] >= 5:
            q = r["quarter"] - 4
            news = [{**a, "id": f"Y1Q{q}-{i}", "quarter": f"YEAR1-Q{q}", "author": "기자", "publishedAt": "2026.01.01  09:00"}
                    for i, a in enumerate(r["news"])]
            flipped = next((a["id"] for a in news if a["headline"] == r["flipped"]), None)
            GAME[q] = {"news": news, "changes": r["changes"], "flippedArticleId": flipped}


class FakeServer:
    def __init__(self):
        self.joined = None
        self.round, self.start, self.status = 0, None, "lobby"
        self.penalties, self.closed_at, self.returns = [], {}, [None] * QUARTERS

    def now(self):
        return int(time.time() * 1000)

    def advance(self):
        self.round += 1
        self.start = self.now() + BREAK * 1000
        if self.round > QUARTERS:
            self.status = "finished"

    def tick(self):
        if self.status == "lobby" and self.joined and time.time() - self.joined > LOBBY:
            self.status, self.round, self.start = "running", 1, self.now()
        while self.status == "running" and self.now() > self.start + ROUND * 1000:
            self.penalties.append(self.round)
            self.advance()

    def rpc(self, name, body):
        self.tick()
        if name == "join_contest":
            if body["p_code"].upper() != "TEST":
                return 400, {"message": "contest_not_found"}
            self.joined = self.joined or time.time()
            return 200, {"code": "TEST", "title": "리허설", "quarters": QUARTERS, "initial_capital": 10_000_000,
                         "round_seconds": ROUND, "penalty_rate": 0.25, "status": self.status, "resumed": False,
                         "quarter": max(self.round, 1), "finished": False, "server_time": self.now()}
        if name == "get_round_state":
            return 200, {"status": self.status, "current_round": self.round, "quarters": QUARTERS,
                         "round_seconds": ROUND, "round_started_at": self.start, "server_time": self.now(),
                         "total_players": 1, "done_players": 0, "my_round_done": False,
                         "my_penalty_rounds": self.penalties, "kicked": False, "players": []}
        if name == "finish_round":
            if self.status == "running" and body["p_round"] == self.round:
                if self.now() < self.start:
                    return 400, {"message": "round_not_started"}
                self.closed_at[self.round] = round(ROUND - (self.now() - self.start) / 1000, 1)
                self.advance()
            return 200, None
        if name == "submit_score":
            q = body["p_quarter"]
            if 1 <= q <= QUARTERS:
                self.returns[q - 1] = round(body["p_total_assets"] / 100_000 - 100, 2)
            return 200, None
        if name == "get_leaderboard":
            done = [x for x in self.returns if x is not None]
            me = {"nickname": botmod.USER, "quarter_returns": self.returns, "return_pct": done[-1] if done else None,
                  "total_assets": None, "forfeited_quarter": None, "kicked": False, "finished": len(done) == QUARTERS,
                  "quarter": len(done), "rank": 1}
            return 200, {"status": self.status, "quarters": QUARTERS, "current_round": self.round, "players": [me],
                         "title": "리허설", "code": "TEST"}
        return 200, None

    def game(self, body):
        self.tick()
        action, q = body["action"], body.get("quarter", 1)
        if action == "contest.start":
            return 200, {"startPrices": PRICES, "news": GAME[1]["news"]}
        if action == "contest.news":
            return 200, {"news": GAME[q]["news"]}
        if action == "contest.outcome":
            if q >= self.round:
                return 400, {"error": "not_yet"}
            return 200, {"changes": GAME[q]["changes"], "flippedArticleId": GAME[q]["flippedArticleId"]}
        return 400, {"error": "unexpected_in_rehearsal"}

    def install(self, ctx):
        cors = {"access-control-allow-origin": "*", "access-control-allow-headers": "*",
                "access-control-allow-methods": "*"}

        def reply(route, status, data):
            route.fulfill(status=status, headers=cors, content_type="application/json", body=json.dumps(data))

        def supabase(route):
            if route.request.method == "OPTIONS":
                return route.fulfill(status=204, headers=cors)
            name = route.request.url.split("/rpc/")[-1].split("?")[0]
            reply(route, *self.rpc(name, route.request.post_data_json or {}))

        ctx.route("https://glirckthucsqsjrhnxku.supabase.co/**", supabase)
        ctx.route("**/api/game", lambda route: reply(route, *self.game(route.request.post_data_json)))
        ctx.route_web_socket("**/*supabase.co/**", lambda ws: None)


class Interrupted(botmod.Bot):
    """Q2에서 주문 직후(마감 전) 프로그램이 죽는 상황."""

    def trade(self, pg, target, left_now):
        ok = super().trade(pg, target, left_now)
        game = self.state(pg)[0]
        if game["currentQuarter"] == 2:
            raise KeyboardInterrupt
        return ok


class Broken(botmod.Bot):
    """주문 확인창을 연 채로 계속 실패하는 상황."""

    def order(self, pg, stock, side, qty, price):
        pg.get_by_role("link", name="거래").first.click(timeout=3000)
        pg.get_by_role("button", name=side, exact=True).click(timeout=3000)
        raise RuntimeError("(리허설) 확인창에서 실패")

    def cancel_modal(self, pg):
        if self.broken_close:
            self.broken_close = False
            super().cancel_modal(pg)

    broken_close = False


class UserCloses(botmod.Bot):
    """주문 완료 안내 2초 뒤 사용자가 마감을 누르는 상황 (봇의 close 가 아니라 화면 버튼을 따로 누른다)."""

    def log(self, text, **data):
        super().log(text, **data)
        if "직접 누르세요" in text:
            self.user_at = time.time() + 2

    def check_stop(self):
        if getattr(self, "user_at", None) and time.time() >= self.user_at and self.page:
            self.user_at = None
            self.page.get_by_role("button", name=botmod.re.compile("^(이번 분기 마감|마지막 분기 마감)$")).click(timeout=3000)
            self.page.get_by_role("button", name="마감하기").click(timeout=3000)
        return super().check_stop()

    page = None


def session(p, server, profile, bot):
    ctx = p.chromium.launch_persistent_context(str(profile), headless=False, viewport={"width": 1280, "height": 850})
    server.install(ctx)
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    pg.on("response", bot.on_response)
    bot.page = pg
    result = None
    try:
        result = bot.join(pg)
        if result:
            result = bot.run(pg)
    except KeyboardInterrupt:
        bot.log("(리허설) 프로그램 강제 종료")
    ctx.close()
    return result


def main():
    server = FakeServer()
    out = ROOT / "rehearsal"
    profile = Path(tempfile.mkdtemp(prefix="rehearsal-profile-"))
    (out / "logs" / "progress-TEST.json").unlink(missing_ok=True)
    with sync_playwright() as p:
        if SCENARIO == "badcode":
            print("join 결과:", session(p, server, profile, botmod.Bot("WRONG", root=out)))
        elif SCENARIO == "restart":
            session(p, server, profile, Interrupted("TEST", root=out))
            time.sleep(3)
            print("재실행 결과:", session(p, server, profile, botmod.Bot("TEST", root=out)))
        else:
            bot = {"hang": Broken, "user": UserCloses}.get(SCENARIO, botmod.Bot)("TEST", no_force="--no-force-close" in sys.argv, root=out)
            if SCENARIO == "new":
                bot.rules = {}
                bot.model = botmod.J.load_model(out / "judge_model_practice.json")
            if SCENARIO == "stop":
                bot.stopped = True  # q 키를 누른 것과 같음
            print("결과:", session(p, server, profile, bot))
    shutil.rmtree(profile, ignore_errors=True)
    logfile = max((out / "logs").glob("2*.jsonl"))
    orders = {}
    q = 0
    for line in logfile.read_text(encoding="utf-8").splitlines():
        d = json.loads(line)
        q = d.get("quarter", q) if d["msg"].startswith("===") else q
        if "order" in d:
            orders[q] = orders.get(q, 0) + 1
    ok = not server.penalties and all(orders.get(i) for i in range(1, QUARTERS + 1))
    print(f"분기별 주문 건수 {orders} | 합격(매 분기 주문 체결·페널티 없음): {'예' if ok else '아니오'}")
    print(f"[{SCENARIO}] 페널티 분기 {server.penalties} | 마감 시 남은 시간(초) {server.closed_at} | 분기 수익률 {server.returns}")


if __name__ == "__main__":
    main()
