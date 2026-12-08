"""python analysis/test_judge.py : 처음 보는 기사에도 판단과 매수가 나오는지 확인."""
import json
import sys

from common import ROOT, load, targets, template

sys.path.insert(0, str(ROOT))
import judge as J  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


def art(sector, headline, sub=""):
    return {"sector": sector, "headline": headline, "subheadline": sub, "body": ""}


NEW = [  # 규칙에 없는 기사 8건
    art("기술", "사성전자, 위성 통신 부품 대형 수주 따내", "5년 공급 계약 확정, 매출 급증 전망"),
    art("기술", "초콜릿, 번역 기기 판매 사상 최대", "두 분기 연속 흑자"),
    art("게임", "옵시디안, 새 퍼즐 게임 출시 첫 주 돌풍", "다운로드 300만 돌파, 호평"),
    art("게임", "넥스트, 서버 화재로 서비스 전면 중단", "복구 시점 미정"),
    art("금융", "두리은행, 전산 마비에 고객 정보 유출", "당국 제재 검토"),
    art("교육", "득코딩, 해외 대학과 공동 과정 개설", "첫 모집 정원 마감"),
    art("물류", "콘팡, 무인 창고 가동에 처리량 확대", "인건비 부담은 줄어"),
    art("물류", "네버라인, 배송 지연 늘었지만 신규 가맹점은 증가", "소폭 개선 검토"),
]

model = J.load_model()
known = {template(a["headline"]) for r in load() for a in r["news"]}
known |= set(json.loads((ROOT / "rules.json").read_text(encoding="utf-8")))
failed = 0


def check(name, ok):
    global failed
    failed += not ok
    print("통과" if ok else "실패", name)


check("8건 모두 규칙에 없음", len(NEW) == 8 and not any(template(a["headline"]) in known for a in NEW))
results = [J.judge(a, model) for a in NEW]
for a, r in zip(NEW, results):
    print(f"   {r['direction']}({r['strength']}) {r['effect']:+.0f}% {a['headline']}")
check("8건 모두 방향·강도 판단", all(r["effect"] != 0 and r["strength"] in "강중약" for r in results))
ranked, buys = J.pick(NEW, model, targets, model["top_k"])
check(f"매수가 나옴: {buys}", bool(buys))
empty = J.judge(art("게임", "…"), model)
check("단어가 없는 기사에도 방향이 나옴", empty["direction"] in ("상승", "하락"))
sys.exit(1 if failed else 0)
