"""문제 출제·채점 프롬프트와 작은 도우미 함수 (API·UI 없이 테스트할 수 있는 부분)."""
import random

from languages import LANGUAGES, TOPICS


def pick_topic(used, rng=random):
    """아직 안 나온 주제 하나를 고릅니다. 다 나오면 처음부터 다시 돕니다."""
    remaining = [t for t in TOPICS if t not in used]
    if not remaining:
        used, remaining = [], list(TOPICS)
    topic = rng.choice(remaining)
    return topic, used + [topic]


def numbered(lines, start=1):
    return "\n".join(f"{i}. {line}" for i, line in enumerate(lines, start))


def question_messages(lang, topic):
    cfg = LANGUAGES[lang]
    rules = [
        "짧고 자연스러운 한국어 문장 하나를 출제해.",
        f"해당 문장의 자연스러운 {lang} 번역을 모범답안으로 만들어줘.",
        *cfg["rules"],
        f"한국어 문제에는 {lang} 정답을 포함하지 마.",
    ]
    fields = '    "korean": "한국어 문장",\n    "answer": "모범답안"'
    if cfg["pronunciation"]:
        rules.append("모범답안의 발음을 실제 발음에 가깝게 한글로 적어줘.")
        fields += ',\n    "pronunciation_ko": "모범답안의 한글 발음"'
    system = f"너는 한국인을 위한 {lang} 회화 퀴즈 출제자야.\n{cfg['teach']}\n반드시 JSON 형식으로 출력해."
    user = (f"다음 주제와 관련된 초급~중급 난이도의 일상 회화 문장 하나를 한국어로 만들어줘.\n\n"
            f"주제: {topic}\n\n[출제 조건]\n{numbered(rules)}\n\n[출력 형식]\n{{\n{fields}\n}}")
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def grading_messages(lang, korean, answer, spoken):
    cfg = LANGUAGES[lang]
    criteria = [
        "한국어 원문의 의미를 정확히 전달하는지 평가해.",
        f"{lang} 문법과 어순이 정확한지 평가해.",
        *cfg["grading"],
        "단어 선택과 표현이 자연스러운지 평가해.",
        "모범답안과 표현이 달라도 의미가 같고 자연스러우면 100점을 줄 수 있어.",
        "0~100점으로 평가하고, 피드백은 한국어로 잘한 점과 개선할 점을 구체적으로 적어.",
        f"틀린 표현이 있으면 올바른 {lang} 표현을 알려줘.",
        "음성 인식 결과만 있으므로 발음과 억양은 채점하지 마.",
    ]
    system = (f"너는 한국인을 가르치는 친절하고 공정한 {lang} 선생님이야.\n"
              f"{lang} 문장의 의미, 문법, 어휘, 자연스러움을 평가해.\n"
              "피드백은 한국어로 작성하고, 반드시 JSON 형식으로 출력해.")
    user = (f"한국어 문장을 {lang}로 말하는 퀴즈를 평가해줘.\n\n"
            f"[한국어 문제]\n{korean}\n\n[{lang} 모범답안]\n{answer}\n\n"
            f"[학습자가 말한 {lang}]\n{spoken}\n\n[평가 기준]\n{numbered(criteria)}\n\n"
            '[출력 형식]\n{\n    "score": 85,\n    "feedback": "한국어로 작성한 평가와 교정"\n}')
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def clamp_score(value):
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return 0
