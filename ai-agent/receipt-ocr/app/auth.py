"""OpenAI API 키 인증 (wx 비의존). 키는 메모리에만 보관하고 어디에도 기록하지 않는다."""
import openai


class AuthError(Exception):
    """사용자에게 그대로 보여줄 한국어 안내 문구만 담는다 (키나 원본 오류 내용은 담지 않음)."""


def _make_client(key: str):
    return openai.OpenAI(api_key=key, timeout=15.0, max_retries=0)


def verify_key(key: str, client_factory=_make_client) -> None:
    """모델 목록을 조회해 키를 검증한다. 실패하면 AuthError."""
    key = key.strip()
    if not key:
        raise AuthError("API 키를 입력해 주세요.")
    try:
        client_factory(key).models.list()
    except openai.AuthenticationError:
        raise AuthError("API 키가 올바르지 않아요. 키를 다시 확인해서 입력해 주세요.") from None
    except openai.PermissionDeniedError:
        raise AuthError("이 키로는 모델 목록을 볼 권한이 없어요. OpenAI 계정에서 키 권한을 확인해 주세요.") from None
    except openai.RateLimitError:
        raise AuthError("사용 한도를 넘었거나 요청이 너무 많아요. 결제·한도 설정을 확인하거나 잠시 후 다시 시도해 주세요.") from None
    except (openai.APIConnectionError, openai.APITimeoutError):
        raise AuthError("OpenAI에 연결하지 못했어요. 인터넷 연결을 확인하고 다시 시도해 주세요.") from None
    except openai.OpenAIError:
        raise AuthError("인증 중 알 수 없는 문제가 생겼어요. 잠시 후 다시 시도해 주세요.") from None


class ApiSession:
    """인증된 키를 메모리에만 들고 있는다."""

    def __init__(self):
        self._key: str | None = None

    @property
    def authenticated(self) -> bool:
        return self._key is not None

    @property
    def key(self) -> str | None:
        return self._key

    def authenticate(self, key: str, client_factory=_make_client) -> None:
        verify_key(key, client_factory)
        self._key = key.strip()

    def clear(self) -> None:
        self._key = None
