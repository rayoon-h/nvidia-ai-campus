import httpx
import openai
import pytest

from app.auth import ApiSession, AuthError, verify_key

FAKE = "dummy-key-for-test"  # 실제 키가 아님


def _resp(code):
    return httpx.Response(code, request=httpx.Request("GET", "http://test"))


class FakeClient:
    def __init__(self, exc=None):
        self.exc = exc
        self.models = self

    def list(self):
        if self.exc:
            raise self.exc


def factory(exc=None):
    return lambda key: FakeClient(exc)


@pytest.mark.parametrize("exc,word", [
    (openai.AuthenticationError("x", response=_resp(401), body=None), "올바르지"),
    (openai.PermissionDeniedError("x", response=_resp(403), body=None), "권한"),
    (openai.RateLimitError("x", response=_resp(429), body=None), "한도"),
    (openai.APIConnectionError(request=httpx.Request("GET", "http://test")), "연결"),
])
def test_errors_are_korean_and_hide_key(exc, word):
    with pytest.raises(AuthError) as e:
        verify_key(FAKE, factory(exc))
    assert word in str(e.value)
    assert FAKE not in str(e.value)


def test_empty_key():
    with pytest.raises(AuthError):
        verify_key("  ", factory())


def test_session_lifecycle():
    s = ApiSession()
    assert not s.authenticated
    s.authenticate(FAKE, factory())
    assert s.authenticated
    s.clear()
    assert not s.authenticated and s.key is None


def test_failed_auth_keeps_locked():
    s = ApiSession()
    with pytest.raises(AuthError):
        s.authenticate(FAKE, factory(openai.RateLimitError("x", response=_resp(429), body=None)))
    assert not s.authenticated
