"""분석 공용: 데이터 로드와 섹터 단위 관측값."""

import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEC = {
    "교육": "MINC DKCD CRZU".split(),
    "금융": "DRBN SSSN NNBK".split(),
    "기술": "SSEI CHOC SKYH".split(),
    "게임": "NEXT MKSF OBSD".split(),
    "물류": "CPNG NVRL CHMK".split(),
}


def load():
    text = (ROOT / "data" / "practice.jsonl").read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines()]


def cells(rows):
    """(row, sector, 그 섹터 기사들, 섹터 평균 등락). 등락에 없는 종목은 0."""
    for r in rows:
        for sec, stocks in SEC.items():
            arts = [a for a in r["news"] if a["sector"] == sec]
            if arts:
                yield r, sec, arts, st.mean(r["changes"].get(s, 0) for s in stocks)


NAMES = {
    "MINC": "aishift", "DKCD": "득코딩", "CRZU": "크레이지", "DRBN": "두리은행", "SSSN": "사성증권",
    "NNBK": "너네은행", "SSEI": "사성전자", "CHOC": "초콜릿", "SKYH": "SKY", "NEXT": "넥스트",
    "MKSF": "MK소프트", "OBSD": "옵시디안", "CPNG": "콘팡", "NVRL": "네버라인", "CHMK": "체리마켓",
}


def targets(article):
    """제목에 회사명이 있으면 그 종목, 없으면 섹터 전체."""
    stocks = SEC[article["sector"]]
    named = [s for s in stocks if NAMES[s] in article["headline"]]
    return named or stocks


def template(headline):
    """회사명을 지운 제목. 같은 틀은 같은 규칙으로 묶는다."""
    for name in ["크레이지 유니버스", "SKY 하이", "MK소프트", *NAMES.values()]:
        headline = headline.replace(name, "{회사}")
    return headline


def stock_cells(rows):
    """(row, 종목, 그 종목을 겨냥한 기사들, 등락)."""
    for r in rows:
        hit = {}
        for a in r["news"]:
            for s in targets(a):
                hit.setdefault(s, []).append(a)
        for s, arts in hit.items():
            yield r, s, arts, r["changes"].get(s, 0)
