"""네이버 지역 검색 (wx 비의존). Client ID/Secret은 메모리에만 두고 기록하지 않는다.

로그인·계정 정보 입력·리뷰 자동 등록은 하지 않는다. 장소를 찾아 지도 검색 페이지를 열 뿐이다.
"""
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

SEARCH_URL = "https://openapi.naver.com/v1/search/local.json"
MAP_SEARCH_URL = "https://map.naver.com/p/search/"


class NaverError(Exception):
    """사용자에게 그대로 보여줄 한국어 안내 (키는 담지 않음)."""


@dataclass
class Place:
    name: str
    address: str


class NaverSession:
    def __init__(self):
        self._id: str | None = None
        self._secret: str | None = None

    @property
    def configured(self) -> bool:
        return bool(self._id and self._secret)

    def set(self, client_id: str, client_secret: str) -> None:
        self._id, self._secret = client_id.strip(), client_secret.strip()

    def clear(self) -> None:
        self._id = self._secret = None

    def headers(self) -> dict:
        return {"X-Naver-Client-Id": self._id or "", "X-Naver-Client-Secret": self._secret or ""}


def _fetch(url: str, headers: dict) -> bytes:
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.read()


def _clean(text: str) -> str:
    return re.sub(r"<[^>]+>", "", html.unescape(text)).strip()


def search_places(session: NaverSession, query: str, fetch=_fetch, display: int = 5) -> list[Place]:
    query = query.strip()
    if not session.configured:
        raise NaverError("네이버 Client ID/Secret이 없어요. [설정]에서 입력해 주세요.")
    if not query:
        raise NaverError("검색할 상호명을 입력해 주세요.")
    url = f"{SEARCH_URL}?query={urllib.parse.quote(query)}&display={display}"
    try:
        raw = fetch(url, session.headers())
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise NaverError("네이버 Client ID/Secret이 올바르지 않아요. [설정]에서 다시 입력해 주세요.") from None
        if e.code == 429:
            raise NaverError("네이버 검색 한도를 넘었어요. 잠시 후 다시 시도해 주세요.") from None
        raise NaverError("네이버 검색에 문제가 생겼어요. 잠시 후 다시 시도해 주세요.") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise NaverError("네이버에 연결하지 못했어요. 인터넷 연결을 확인하고 다시 시도해 주세요.") from None
    try:
        items = json.loads(raw)["items"]
        return [Place(_clean(i["title"]), i.get("roadAddress") or i.get("address", "")) for i in items]
    except (ValueError, KeyError, TypeError):
        raise NaverError("검색 결과를 해석하지 못했어요. 잠시 후 다시 시도해 주세요.") from None


def place_url(place: Place) -> str:
    """네이버 지도 검색 페이지 URL (상호명 + 주소로 검색)."""
    return MAP_SEARCH_URL + urllib.parse.quote(f"{place.name} {place.address}".strip())
