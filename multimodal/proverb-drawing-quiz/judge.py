"""정답 비교 (API·UI 없이 테스트할 수 있는 부분)."""
import re
from difflib import SequenceMatcher


def normalize(text):
    """띄어쓰기·문장부호를 무시하고 비교하도록 글자만 남깁니다."""
    return re.sub(r"[^0-9A-Za-z가-힣]", "", text or "")


def judge(guess, answer):
    """'정답' / '아까워요' / '오답' 중 하나를 돌려줍니다.

    - 띄어쓰기·마침표만 다르면 정답
    - 글자가 85% 이상 같으면 '아까워요' (점수는 오르지 않음)
    """
    g, a = normalize(guess), normalize(answer)
    if not g:
        return "오답"
    if g == a:
        return "정답"
    if SequenceMatcher(None, g, a).ratio() >= 0.85:
        return "아까워요"
    return "오답"
