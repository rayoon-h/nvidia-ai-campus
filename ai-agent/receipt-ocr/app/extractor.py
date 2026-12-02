"""영수증 이미지 → 구조화 데이터 (OpenAI, wx 비의존). 영수증 내용과 키는 기록하지 않는다."""
import base64
import io
import json
import re

import openai
from PIL import Image, ImageOps

from app.models import LineItem, Receipt, Status

MODEL = "gpt-5-mini"          # 사용할 모델. 바꿀 때는 여기만 고친다.
MAX_SIDE = 2048             # 전송 전 긴 변 상한(px)
CROP_BRIGHTNESS = 170       # 흰 종이로 볼 최소 밝기(0~255)
CROP_MAX_SATURATION = 60    # 종이로 볼 최대 채도(색 있는 배경 제외)
CROP_MARGIN = 0.04          # 영수증 영역 자동 크롭 시 여백 비율
CROP_MIN_AREA = 0.08        # 크롭 영역이 이미지의 이 비율보다 작으면 크롭하지 않는다
CROP_MAX_AREA = 0.90        # 이 비율보다 크면 이미 꽉 찬 사진으로 보고 크롭하지 않는다
JPEG_QUALITY = 85
MAX_OUTPUT_TOKENS = 8000

SYSTEM_PROMPT = (
    "영수증 이미지에서 값을 읽어 주어진 스키마로만 답한다.\n"
    "읽을 수 없는 값은 문자열은 빈 문자열, 숫자는 null로 두고 추측하지 않는다. "
    "사업자번호에서 못 읽은 자리는 ?로 쓴다.\n"
    "날짜는 YYYY-MM-DD, 금액은 쉼표 없는 정수(원)로 쓴다."
)

_INT_OR_NULL = {"type": ["integer", "null"]}
SCHEMA = {
    "type": "object",
    "properties": {
        "store": {"type": "string"},
        "business_no": {"type": "string"},
        "date": {"type": "string"},
        "payment": {"type": "string"},
        "items": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "qty": _INT_OR_NULL,
                    "unit_price": _INT_OR_NULL,
                    "amount": _INT_OR_NULL,
                },
                "required": ["name", "qty", "unit_price", "amount"],
                "additionalProperties": False,
            },
        },
        "vat": _INT_OR_NULL,
        "total": _INT_OR_NULL,
    },
    "required": ["store", "business_no", "date", "payment", "items", "vat", "total"],
    "additionalProperties": False,
}


class ExtractError(Exception):
    """사용자에게 그대로 보여줄 한국어 안내. 영수증 내용·키는 담지 않는다."""


def _make_client(key: str):
    return openai.OpenAI(api_key=key, timeout=60.0, max_retries=0)


def crop_receipt(img: Image.Image) -> Image.Image:
    """밝은 종이 영역(영수증)을 찾아 그 부분만 잘라낸다. 못 찾거나 OpenCV가 없으면 원본 그대로."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return img
    try:
        small = img.copy()
        small.thumbnail((800, 800))
        scale = img.width / small.width
        arr = np.array(small)
        gray = cv2.GaussianBlur(cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY), (9, 9), 0)
        sat = cv2.cvtColor(arr, cv2.COLOR_RGB2HSV)[..., 1]
        mask = ((gray > CROP_BRIGHTNESS) & (sat < CROP_MAX_SATURATION)).astype(np.uint8) * 255
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((15, 15), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return img
        x, y, w, h = cv2.boundingRect(max(contours, key=cv2.contourArea))
        ratio = (w * h) / (small.width * small.height)
        if not (CROP_MIN_AREA <= ratio <= CROP_MAX_AREA):
            return img
        mx, my = w * CROP_MARGIN, h * CROP_MARGIN
        box = (max(0, int((x - mx) * scale)), max(0, int((y - my) * scale)),
               min(img.width, int((x + w + mx) * scale)), min(img.height, int((y + h + my) * scale)))
        return img.crop(box)
    except Exception:
        return img


def prepare_image(path: str) -> bytes:
    """EXIF 방향 보정 → 영수증 영역 크롭 → 긴 변 MAX_SIDE로 축소 → JPEG. 원본 파일은 건드리지 않는다."""
    try:
        with Image.open(path) as img:
            img = crop_receipt(ImageOps.exif_transpose(img).convert("RGB"))
            img.thumbnail((MAX_SIDE, MAX_SIDE))
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=JPEG_QUALITY)
            return buf.getvalue()
    except Exception:
        raise ExtractError("이미지를 열 수 없어요. 파일이 손상되지 않았는지 확인해 주세요.") from None


def _int(value, default=0) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def parse_response(text: str) -> dict:
    """모델 응답(JSON 문자열)을 Receipt 필드 값으로 정리한다."""
    try:
        data = json.loads(text)
        items = [
            LineItem(str(i["name"]), _int(i["qty"], 1), _int(i["unit_price"]),
                     amount=i["amount"] if isinstance(i["amount"], int) else None)
            for i in data["items"]
        ]
        date = str(data["date"]).strip()
        return {
            "store": str(data["store"]).strip(),
            "business_no": str(data["business_no"]).strip(),
            "date": date if re.fullmatch(r"\d{4}-\d{2}-\d{2}", date) else "",
            "payment": str(data["payment"]).strip(),
            "items": items,
            "vat": _int(data["vat"]),
            "total": _int(data["total"]),
        }
    except (ValueError, KeyError, TypeError):
        raise ExtractError("응답을 해석하지 못했어요. 다시 시도해 주세요.") from None


def extract(key: str, image_path: str, client_factory=_make_client) -> dict:
    """영수증 1장을 1회 호출로 읽는다. 실패하면 ExtractError."""
    jpeg = prepare_image(image_path)
    url = "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")
    try:
        resp = client_factory(key).chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": [{"type": "image_url", "image_url": {"url": url, "detail": "high"}}]},
            ],
            response_format={"type": "json_schema",
                             "json_schema": {"name": "receipt", "strict": True, "schema": SCHEMA}},
            max_completion_tokens=MAX_OUTPUT_TOKENS,
        )
    except openai.AuthenticationError:
        raise ExtractError("API 키가 올바르지 않아요. [설정]에서 키를 다시 인증해 주세요.") from None
    except openai.NotFoundError:
        raise ExtractError(f"모델 '{MODEL}'을 찾을 수 없어요. 모델 이름과 계정 권한을 확인해 주세요.") from None
    except openai.PermissionDeniedError:
        raise ExtractError(f"이 키로는 '{MODEL}'을 쓸 수 없어요. OpenAI 계정에서 모델 권한을 확인해 주세요.") from None
    except openai.RateLimitError:
        raise ExtractError("사용 한도를 넘었거나 요청이 너무 많아요. 한도를 확인하거나 잠시 후 다시 시도해 주세요.") from None
    except (openai.APIConnectionError, openai.APITimeoutError):
        raise ExtractError("OpenAI에 연결하지 못했어요. 인터넷 연결을 확인하고 다시 시도해 주세요.") from None
    except openai.BadRequestError:
        raise ExtractError("요청이 받아들여지지 않았어요. 이미지 형식이나 모델 설정을 확인해 주세요.") from None
    except openai.OpenAIError:
        raise ExtractError("인식 중 알 수 없는 문제가 생겼어요. 잠시 후 다시 시도해 주세요.") from None
    msg = resp.choices[0].message
    if getattr(msg, "refusal", None) or not msg.content:
        raise ExtractError("모델이 이 이미지를 읽지 못했어요. 이미지를 확인하고 다시 시도해 주세요.")
    return parse_response(msg.content)


def can_recognize(receipt: Receipt) -> bool:
    """이미 인식한 영수증은 다시 호출하지 않는다 (대기·실패만 인식)."""
    return receipt.status in (Status.PENDING, Status.FAILED)


def apply_result(receipt: Receipt, fields: dict) -> None:
    for k, v in fields.items():
        setattr(receipt, k, v)
    receipt.status = Status.REVIEW  # 추출 직후는 항상 검토
