"""속담 그림 퀴즈 — 텍스트를 그림으로 바꾸는 멀티모달 게임

AI가 한국 속담 하나를 글자 없이 흑백 스케치로 그려 줍니다.
그림을 보고 어떤 속담인지 맞혀 보세요.

실행:
    pip install -r requirements.txt
    OPENAI_API_KEY=sk-... python app.py
"""
import base64
import io
import os
import random

import gradio as gr
from openai import OpenAI
from PIL import Image

from judge import judge
from proverbs import PROVERBS

IMAGE_MODEL = "gpt-image-1-mini"


def get_api_key():
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        try:
            from google.colab import userdata
            key = userdata.get("OPENAI_API_KEY")
        except Exception:
            pass
    if not key:
        raise SystemExit("OPENAI_API_KEY 환경변수를 설정해 주세요. (.env.example 참고)")
    return key


client = OpenAI(api_key=get_api_key())

PROMPT = """너는 퀴즈 그림 제공자다. 흰색 배경에 검은 마커 스케치로만 아래 한국 속담을 표현하라.
- 글자, 숫자, 말풍선은 절대 넣지 않는다.
- 속담에 나오는 사물과 동물, 행동을 알아볼 수 있게 단순하고 또렷하게 그린다.

[속담]
{proverb}"""


def draw(state):
    """새 속담을 골라 그림을 만듭니다. state는 사용자마다 따로 유지됩니다."""
    state = dict(state or {"score": 0, "total": 0})
    proverb = random.choice(PROVERBS)
    response = client.images.generate(model=IMAGE_MODEL, prompt=PROMPT.format(proverb=proverb), size="1024x1024")
    image = Image.open(io.BytesIO(base64.b64decode(response.data[0].b64_json)))
    state.update(answer=proverb, answered=False)
    return image, state, "", f"### 점수 {state['score']} / {state['total']}"


def check(guess, state):
    if not state or not state.get("answer"):
        raise gr.Error("먼저 '새 그림'을 눌러 주세요.")
    state = dict(state)
    verdict = judge(guess, state["answer"])
    if not state.get("answered"):          # 한 문제는 한 번만 점수에 반영
        state["total"] += 1
        state["score"] += verdict == "정답"
        state["answered"] = True
    message = f"### {verdict}\n정답: **{state['answer']}**"
    return message, state, f"### 점수 {state['score']} / {state['total']}"


with gr.Blocks(title="속담 그림 퀴즈") as app:
    gr.Markdown("# 속담 그림 퀴즈\n그림을 보고 어떤 속담인지 맞혀 보세요. 띄어쓰기와 문장부호는 신경 쓰지 않아도 돼요.")
    state = gr.State({"score": 0, "total": 0})
    with gr.Row():
        with gr.Column():
            image = gr.Image(label="속담 그림", interactive=False)
            new_btn = gr.Button("새 그림", variant="primary")
        with gr.Column():
            guess = gr.Textbox(label="정답 입력 (Enter)")
            result = gr.Markdown()
            score = gr.Markdown("### 점수 0 / 0")

    new_btn.click(draw, state, [image, state, result, score])
    guess.submit(check, [guess, state], [result, state, score]).then(lambda: "", None, guess)

if __name__ == "__main__":
    app.launch(share=bool(os.getenv("GRADIO_SHARE")))
