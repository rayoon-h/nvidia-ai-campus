"""그림판 아티스트 — 대충 그린 그림을 완성도 높은 그림으로

1) 비전 모델이 손그림을 해석해 '화가에게 줄 작업 지시서(프롬프트)'를 씁니다.
2) 이미지 생성 모델이 그 지시서로 새 그림을 그립니다.
브라우저에서 바로 그리거나, 그림판으로 그린 파일을 올릴 수 있습니다.

실행:
    pip install -r requirements.txt
    OPENAI_API_KEY=sk-... python app.py
"""
import base64
import io
import os

import gradio as gr
from openai import OpenAI
from PIL import Image

VISION_MODEL = "gpt-4o-mini"
IMAGE_MODEL = "gpt-image-1-mini"

STYLES = {
    "유화": "a rich oil painting with visible brush strokes",
    "수채화": "a soft watercolor illustration",
    "동화책 일러스트": "a warm children's picture-book illustration",
    "사진처럼": "a realistic photograph",
}

DESCRIBE = """이건 사람이 그림판으로 대충 그린 그림이야.
1. 무엇을 그린 것인지 해석해.
2. 전문 화가에게 같은 장면을 맡길 수 있도록, 등장하는 대상·위치·색·분위기를 담은 그림 지시서를 써.
지시서만 출력하고, 원래 그림의 구도와 색 배치는 최대한 유지하게 해."""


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


def to_image(value):
    """Sketchpad(dict)나 Image(PIL) 입력을 흰 배경 RGB 이미지로 바꿉니다."""
    if isinstance(value, dict):  # gr.Sketchpad / ImageEditor
        value = value.get("composite") or value.get("background")
    if value is None:
        return None
    image = value.convert("RGBA")
    background = Image.new("RGBA", image.size, (255, 255, 255, 255))
    image = Image.alpha_composite(background, image).convert("RGB")
    if image.convert("L").getextrema()[0] > 245:  # 아무것도 안 그린 빈 캔버스
        return None
    return image


def upgrade(sketch, upload, style):
    image = to_image(upload) or to_image(sketch)
    if image is None:
        raise gr.Error("그림을 그리거나 파일을 올려 주세요.")

    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    data_url = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()

    brief = client.responses.create(
        model=VISION_MODEL,
        input=[{"role": "user", "content": [
            {"type": "input_text", "text": DESCRIBE},
            {"type": "input_image", "image_url": data_url},
        ]}],
    ).output_text

    result = client.images.generate(
        model=IMAGE_MODEL, size="1024x1024",
        prompt=f"{brief}\n\nStyle: {STYLES[style]}. No text in the image.",
    )
    output = Image.open(io.BytesIO(base64.b64decode(result.data[0].b64_json)))
    return brief, output


with gr.Blocks(title="그림판 아티스트") as app:
    gr.Markdown("# 그림판 아티스트\n대충 그려도 괜찮아요. AI가 그림을 해석해서 완성된 작품으로 다시 그려 줍니다.")
    with gr.Row():
        with gr.Column():
            with gr.Tab("직접 그리기"):
                sketch = gr.Sketchpad(type="pil", label="여기에 그려 보세요")
            with gr.Tab("파일 올리기"):
                upload = gr.Image(type="pil", label="그림판으로 그린 이미지")
            style = gr.Radio(list(STYLES), value="유화", label="스타일")
            btn = gr.Button("변환", variant="primary")
        with gr.Column():
            output = gr.Image(type="pil", label="완성된 그림", interactive=False)
            brief = gr.Textbox(label="AI가 쓴 그림 지시서", lines=8, interactive=False)

    btn.click(upgrade, [sketch, upload, style], [brief, output])

if __name__ == "__main__":
    app.launch(share=bool(os.getenv("GRADIO_SHARE")))
