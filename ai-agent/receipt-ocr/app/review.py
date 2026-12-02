"""리뷰 초안 생성 (wx 비의존). 상호명과 사용자가 적은 메모만 모델에 보낸다."""
import openai

from app import extractor

SYSTEM_PROMPT = (
    "사용자가 적은 메모에 있는 내용만 사용해 네이버 리뷰 초안을 쓴다.\n"
    "메모에 없는 메뉴·가격·분위기·경험·감상은 절대 지어내지 않는다.\n"
    "자연스러운 존댓말 3~5문장으로, 본문만 출력한다."
)
MAX_OUTPUT_TOKENS = 600


class ReviewError(Exception):
    """사용자에게 그대로 보여줄 한국어 안내 (키·메모 내용은 담지 않음)."""


def draft_review(key: str, store: str, memo: str, client_factory=extractor._make_client) -> str:
    memo = memo.strip()
    if not memo:
        raise ReviewError("메모를 먼저 적어 주세요. 적은 내용만으로 초안을 만들어요.")
    try:
        resp = client_factory(key).chat.completions.create(
            model=extractor.MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT},
                      {"role": "user", "content": f"가게: {store}\n메모: {memo}"}],
            max_completion_tokens=MAX_OUTPUT_TOKENS,
        )
    except openai.AuthenticationError:
        raise ReviewError("API 키가 올바르지 않아요. [설정]에서 키를 다시 인증해 주세요.") from None
    except openai.RateLimitError:
        raise ReviewError("사용 한도를 넘었거나 요청이 너무 많아요. 잠시 후 다시 시도해 주세요.") from None
    except (openai.APIConnectionError, openai.APITimeoutError):
        raise ReviewError("OpenAI에 연결하지 못했어요. 인터넷 연결을 확인하고 다시 시도해 주세요.") from None
    except openai.OpenAIError:
        raise ReviewError("초안을 만들지 못했어요. 모델 설정을 확인하거나 잠시 후 다시 시도해 주세요.") from None
    text = (resp.choices[0].message.content or "").strip()
    if not text:
        raise ReviewError("초안이 비어 있어요. 메모를 조금 더 적고 다시 시도해 주세요.")
    return text
