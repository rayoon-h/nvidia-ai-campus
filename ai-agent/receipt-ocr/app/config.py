"""프로젝트 폴더의 .env 읽기 (wx 비의존). 값은 어디에도 출력하거나 기록하지 않는다."""
import os
from pathlib import Path

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
KEY_NAME = "OPENAI_API_KEY"


def read_env(path=ENV_PATH) -> dict[str, str]:
    """KEY=VALUE 줄을 읽는다. 빈 줄·# 주석은 무시하고, 값 양끝의 공백과 따옴표는 뗀다."""
    values: dict[str, str] = {}
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
    except OSError:
        return values
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        values[name.strip()] = value.strip().strip("'\"").strip()
    return values


def get_openai_key(path=ENV_PATH) -> str:
    return read_env(path).get(KEY_NAME, "")


def mtime(path=ENV_PATH) -> float | None:
    try:
        return os.stat(path).st_mtime
    except OSError:
        return None
