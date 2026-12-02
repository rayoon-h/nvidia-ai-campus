import json
import urllib.error
from types import SimpleNamespace

import httpx
import openai
import pytest

from app import naver, review
from app.naver import NaverError, NaverSession, Place, place_url, search_places

CID, SECRET = "dummy-id", "dummy-secret"  # 실제 키가 아님


def session():
    s = NaverSession(); s.set(CID, SECRET); return s


def fetch_ok(url, headers):
    fetch_ok.last = (url, headers)
    items = [{"title": "<b>스타벅스</b> 강남R점", "address": "서울 강남구", "roadAddress": "서울 강남구 테헤란로 152"}]
    return json.dumps({"items": items}).encode()


def test_search_parses_and_strips_tags():
    places = search_places(session(), "스타벅스", fetch_ok)
    assert places == [Place("스타벅스 강남R점", "서울 강남구 테헤란로 152")]
    assert fetch_ok.last[1]["X-Naver-Client-Id"] == CID


def test_search_empty_result_and_validation():
    assert search_places(session(), "없는가게", lambda u, h: b'{"items": []}') == []
    with pytest.raises(NaverError):
        search_places(NaverSession(), "x", fetch_ok)
    with pytest.raises(NaverError):
        search_places(session(), "  ", fetch_ok)


@pytest.mark.parametrize("code,word", [(401, "올바르지"), (429, "한도"), (500, "문제")])
def test_search_http_errors(code, word):
    def fetch(url, headers):
        raise urllib.error.HTTPError(url, code, "x", {}, None)
    with pytest.raises(NaverError) as e:
        search_places(session(), "x", fetch)
    assert word in str(e.value) and SECRET not in str(e.value)


def test_search_network_error():
    def fetch(url, headers):
        raise urllib.error.URLError("down")
    with pytest.raises(NaverError, match="연결"):
        search_places(session(), "x", fetch)


def test_place_url_and_clear():
    url = place_url(Place("스타벅스 강남R점", "서울 강남구"))
    assert url.startswith("https://map.naver.com/p/search/") and " " not in url
    s = session(); s.clear()
    assert not s.configured


class FakeClient:
    def __init__(self, content="좋았어요.", exc=None):
        self.calls, self.content, self.exc = [], content, exc
        self.chat = SimpleNamespace(completions=self)

    def create(self, **kw):
        self.calls.append(kw)
        if self.exc:
            raise self.exc
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=self.content))])


def test_draft_sends_only_store_and_memo():
    c = FakeClient("커피가 맛있었어요.")
    out = review.draft_review("dummy-key", "스타벅스", "커피가 맛있었다", lambda k: c)
    assert out == "커피가 맛있었어요."
    sent = json.dumps(c.calls[0]["messages"], ensure_ascii=False)
    assert "커피가 맛있었다" in sent and "dummy-key" not in sent
    assert "지어내지" in review.SYSTEM_PROMPT


def test_draft_needs_memo_and_maps_errors():
    with pytest.raises(review.ReviewError):
        review.draft_review("k", "s", "  ", lambda k: FakeClient())
    req = httpx.Request("POST", "http://t")
    exc = openai.RateLimitError("x", response=httpx.Response(429, request=req), body=None)
    with pytest.raises(review.ReviewError, match="한도"):
        review.draft_review("k", "s", "메모", lambda k: FakeClient(exc=exc))
    with pytest.raises(review.ReviewError):
        review.draft_review("k", "s", "메모", lambda k: FakeClient(content=""))
