import io
import json
from types import SimpleNamespace

import httpx
import openai
import pytest
from PIL import Image

from app import extractor
from app.extractor import MAX_SIDE, ExtractError, apply_result, can_recognize, extract, parse_response, prepare_image
from app.models import Receipt, Status

FAKE = "dummy-key-for-test"  # 실제 키가 아님


def _resp(code):
    return httpx.Response(code, request=httpx.Request("POST", "http://test"))


class FakeClient:
    def __init__(self, content=None, exc=None, refusal=None):
        self.calls = []
        self.content, self.exc, self.refusal = content, exc, refusal
        self.chat = SimpleNamespace(completions=self)

    def create(self, **kw):
        self.calls.append(kw)
        if self.exc:
            raise self.exc
        msg = SimpleNamespace(content=self.content, refusal=self.refusal)
        return SimpleNamespace(choices=[SimpleNamespace(message=msg)])


GOOD = json.dumps({
    "store": "테스트상점", "business_no": "123-45-6789?", "date": "2026-11-18", "payment": "카드",
    "items": [{"name": "커피", "qty": 2, "unit_price": 1500, "amount": 3000},
              {"name": "빵", "qty": None, "unit_price": None, "amount": None}],
    "vat": None, "total": 3000,
})


@pytest.fixture
def img(tmp_path):
    p = tmp_path / "r.png"
    Image.new("RGB", (3000, 1000), "white").save(p)
    return str(p)


def test_prepare_image_resizes_to_jpeg(img):
    data = prepare_image(img)
    out = Image.open(io.BytesIO(data))
    assert out.format == "JPEG" and max(out.size) == MAX_SIDE


def test_prepare_image_bad_file(tmp_path):
    bad = tmp_path / "x.png"; bad.write_bytes(b"nope")
    with pytest.raises(ExtractError):
        prepare_image(str(bad))


def test_extract_one_call_with_schema_and_limits(img):
    c = FakeClient(GOOD)
    fields = extract(FAKE, img, lambda key: c)
    assert len(c.calls) == 1
    kw = c.calls[0]
    assert kw["model"] == extractor.MODEL
    assert kw["response_format"]["json_schema"]["strict"] is True
    assert kw["max_completion_tokens"] == extractor.MAX_OUTPUT_TOKENS
    assert len(extractor.SYSTEM_PROMPT.splitlines()) <= 3
    assert fields["store"] == "테스트상점" and fields["business_no"].endswith("?")
    assert fields["items"][0].amount == 3000 and fields["vat"] == 0


def test_parse_normalizes_bad_date_and_rejects_garbage():
    data = json.loads(GOOD); data["date"] = "2026/11/18"
    assert parse_response(json.dumps(data))["date"] == ""
    with pytest.raises(ExtractError):
        parse_response("not json")
    with pytest.raises(ExtractError):
        parse_response("{}")


@pytest.mark.parametrize("exc,word", [
    (openai.AuthenticationError("x", response=_resp(401), body=None), "올바르지"),
    (openai.NotFoundError("x", response=_resp(404), body=None), "찾을 수 없어요"),
    (openai.RateLimitError("x", response=_resp(429), body=None), "한도"),
    (openai.APIConnectionError(request=httpx.Request("POST", "http://test")), "연결"),
])
def test_errors_korean_and_hide_key(img, exc, word):
    with pytest.raises(ExtractError) as e:
        extract(FAKE, img, lambda key: FakeClient(exc=exc))
    assert word in str(e.value) and FAKE not in str(e.value)


def test_refusal_or_empty(img):
    with pytest.raises(ExtractError):
        extract(FAKE, img, lambda key: FakeClient(content=None))


def test_status_flow():
    r = Receipt(image_path="x")
    assert can_recognize(r)
    apply_result(r, {"store": "A"})
    assert r.status == Status.REVIEW and not can_recognize(r)
    r.status = Status.FAILED
    assert can_recognize(r)
