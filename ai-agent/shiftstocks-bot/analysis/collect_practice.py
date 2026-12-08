"""사이트 분석용: 연습 게임을 정상 화면 조작으로 N판 진행하며 기사와 분기 결과를 저장한다.

분기를 넘긴 뒤 화면이 받는 응답만 기록한다. API를 직접 호출하지 않는다.
사용법: python analysis/collect_practice.py [판수]
"""

import json
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8")
URL = "https://aishift-stock-market.vercel.app"
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "practice.jsonl"
SHOTS = ROOT / "data" / "screens"


class RateLimited(Exception):
    pass


def snap(pg, name):
    pg.screenshot(path=SHOTS / f"{name}.png")
    tree = pg.locator("body").aria_snapshot()
    keep = [l for l in tree.splitlines() if "▲" not in l and "▼" not in l and "option " not in l]
    (SHOTS / f"{name}.txt").write_text("\n".join(keep), encoding="utf-8")


def order(pg, stock, side, qty, shot=None):
    pg.get_by_role("link", name="거래").first.click()
    pg.get_by_role("button", name=stock).click()
    pg.get_by_role("tab", name=side).click()
    pg.get_by_role("textbox", name="수량").fill(str(qty))
    pg.get_by_role("button", name=side, exact=True).click()
    if shot:
        snap(pg, shot)
    pg.get_by_role("button", name=f"{side} 실행").click()


def play(browser, game_no, explore):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    pg = ctx.new_page()
    pg.set_default_timeout(15000)
    got = []

    def on_response(r):
        if "/api/game" in r.url:
            got.append((r.request.post_data_json["action"], r.status, r.json()))

    pg.on("response", on_response)

    def wait_for(count):
        for _ in range(150):
            if any(s == 429 for _, s, _ in got):
                raise RateLimited
            if len(got) >= count:
                action, status, body = got[count - 1]
                if status != 200:
                    raise RuntimeError(f"{action} HTTP {status} {body}")
                return body
            pg.wait_for_timeout(100)
        raise TimeoutError("no /api/game response")

    pg.goto(URL)
    pg.get_by_role("textbox").fill("형나윤")
    pg.get_by_role("combobox", name="참가 방식").select_option(label="연습")
    pg.get_by_role("button", name="주식 거래 시작하기").click()
    news = wait_for(1)["news"]

    for quarter in range(1, 5):
        if explore and quarter == 1:
            order(pg, "초콜릿", "매수", 2, "buy-confirm")
        if explore and quarter == 2:
            order(pg, "초콜릿", "매도", 2, "sell-confirm")
            pg.wait_for_timeout(1000)
            snap(pg, "after-sell")
        pg.get_by_role("button", name=re.compile("^(다음 분기로|마지막 분기 마감)$")).click()
        if explore:
            pg.wait_for_timeout(500)
            snap(pg, f"q{quarter}-close-confirm")
        pg.get_by_role("button", name=re.compile("^(진행하기|마감하기)$")).click()
        result = wait_for(quarter + 1)
        record = {
            "game": game_no,
            "quarter": quarter,
            "news": news,
            "changes": result.get("changes"),
            "flippedArticleId": result.get("flippedArticleId"),
        }
        with DATA.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        news = result.get("news")
        if quarter < 4:
            start = pg.get_by_role("button", name="거래 시작 →")
            start.wait_for()
            if explore:
                snap(pg, f"q{quarter}-result-popup")
            start.click()
        else:
            pg.wait_for_timeout(5000)
            if explore:
                snap(pg, "final")
                stored = pg.evaluate("localStorage.getItem('shiftstocks-market')")
                (SHOTS / "final-market-storage.json").write_text(stored or "", encoding="utf-8")
    ctx.close()


def main():
    games = int(sys.argv[1]) if len(sys.argv) > 1 else 8
    SHOTS.mkdir(parents=True, exist_ok=True)
    first = 1
    if DATA.exists():
        first = 1 + max(json.loads(l)["game"] for l in DATA.read_text(encoding="utf-8").splitlines())
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        for n in range(first, first + games):
            try:
                play(browser, n, explore=(n == 1 or "--explore" in sys.argv))
            except RateLimited:
                print(f"game {n}: 429, 중단")
                break
            print(f"game {n}: done", flush=True)
            time.sleep(20)
        browser.close()


if __name__ == "__main__":
    main()
