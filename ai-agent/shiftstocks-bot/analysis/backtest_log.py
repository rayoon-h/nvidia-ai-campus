"""백테스트를 봇과 같은 로그 형식으로 남긴다. 1~22판으로 규칙을 만들고 23판 이후를 검증한다.

결과: backtest/logs/ 아래 판마다 .md 와 .jsonl
"""

import statistics as st
import sys

from backtest2 import PRICE0, games, complete, train_obs
from common import ROOT

sys.path.insert(0, str(ROOT))
import bot as botmod  # noqa: E402

CUT = 23
obs = train_obs([r for g, v in games.items() if g < CUT for r in v])
rules = {t: [st.mean(v), sum(y > 0 for y in v) / len(v), len(v)] for t, v in obs.items()}
out = ROOT / "backtest"

for g in [g for g in complete if g >= CUT]:
    b = botmod.Bot(practice=True, root=out)
    b.md, b.jl = b.md.with_name(f"{b.md.stem}-game{g}.md"), b.jl.with_name(f"{b.jl.stem}-game{g}.jsonl")
    b.rules = rules
    price, cash, hold = dict(PRICE0), 10_000_000, {}
    for q, r in enumerate(games[g], 1):
        assets = cash + sum(n * price[s] for s, n in hold.items())
        b.log(f"=== Q{q} 시작 | 백테스트 {g}판 | 총자산 {assets:,}원", quarter=q)
        b.log("기사 8건 제목: " + " / ".join(a["headline"] for a in r["news"]))
        ranked = b.decide(r["news"])
        pick = ranked[0][0] if ranked and ranked[0][1] > 0 else None
        b.log(f"목표 종목: {botmod.NAMES.get(pick, '없음(현금 보유)')}")
        for s, n in list(hold.items()):
            if s != pick:
                cash += n * price[s]
                del hold[s]
                b.log(f"주문 매도 {botmod.NAMES[s]} {n:,}주 @{price[s]:,} = {n * price[s]:,}원 | 현금 {cash:,}원",
                      order={"stock": s, "side": "매도", "qty": n, "price": price[s]}, cash=cash)
        n = cash // price[pick] if pick else 0
        if n:
            hold[pick] = hold.get(pick, 0) + n
            cash -= n * price[pick]
            b.log(f"주문 매수 {botmod.NAMES[pick]} {n:,}주 @{price[pick]:,} = {n * price[pick]:,}원 | 현금 {cash:,}원",
                  order={"stock": pick, "side": "매수", "qty": n, "price": price[pick]}, cash=cash)
        b.pending = {"q": q, "prices": dict(price), "ranked": ranked, "pick": pick, "assets": assets,
                     "start": 10_000_000, "exp": round(ranked[0][1]) if pick else 0}
        for s in price:
            price[s] = max(100, int(price[s] * (1 + r["changes"].get(s, 0) / 100) / 100 + 0.5) * 100)
        flipped = next((a for a in r["news"] if a["id"] == r["flippedArticleId"]), None)
        assets = cash + sum(n * price[s] for s, n in hold.items())
        b.record_result({}, {"lastFlipped": bool(flipped), "lastFlippedArticle": flipped}, assets, price)
    b.summary(assets)
