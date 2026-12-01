"""직접 만든 듀오링고 — AI 외국어 회화 퀴즈

한국어 문장을 보고 외국어로 말하면, AI가 듣고(STT) 채점·교정한 뒤(LLM)
모범답안을 읽어 줍니다(TTS). 영어·중국어·스페인어·일본어·프랑스어를 지원합니다.

실행:
    pip install -r requirements.txt
    OPENAI_API_KEY=sk-... python app.py
"""
import json
import os
import tempfile
import uuid

import gradio as gr
from openai import OpenAI

from languages import LANGUAGES
from quiz import clamp_score, grading_messages, pick_topic, question_messages

TEXT_MODEL = "gpt-4o-mini"
STT_MODEL = "gpt-4o-mini-transcribe"
TTS_MODEL = "gpt-4o-mini-tts"
TTS_VOICE = "coral"


def get_api_key():
    """환경변수 OPENAI_API_KEY → (Colab이면) 보안 비밀 순서로 찾습니다."""
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        try:
            from google.colab import userdata  # Colab에서만 동작
            key = userdata.get("OPENAI_API_KEY")
        except Exception:
            pass
    if not key:
        raise SystemExit("OPENAI_API_KEY 환경변수를 설정해 주세요. (.env.example 참고)")
    return key


client = OpenAI(api_key=get_api_key())


def ask_json(messages):
    response = client.chat.completions.create(
        model=TEXT_MODEL, response_format={"type": "json_object"}, messages=messages)
    return json.loads(response.choices[0].message.content)


def new_question(lang, state):
    used = state.get("used", []) if state and state.get("lang") == lang else []
    topic, used = pick_topic(used)
    problem = ask_json(question_messages(lang, topic))
    state = {
        "lang": lang,
        "korean": problem["korean"],
        "answer": problem["answer"],
        "pronunciation": problem.get("pronunciation_ko", ""),
        "used": used,
    }
    # 문제, 상태, 녹음, 점수, 인식 결과, 모범답안, 한글 발음, 발음 음성을 초기화
    return problem["korean"], state, None, "", "", "", "", None


def speak(text, lang):
    path = os.path.join(tempfile.gettempdir(), f"answer_{uuid.uuid4().hex}.mp3")
    with client.audio.speech.with_streaming_response.create(
            model=TTS_MODEL, voice=TTS_VOICE, input=text,
            instructions=LANGUAGES[lang]["tts"] + " Do not translate or add extra words.") as response:
        response.stream_to_file(path)
    return path


def evaluate(audio_path, state):
    if not state or not state.get("korean"):
        raise gr.Error("먼저 '새 문제'를 눌러 주세요.")
    if not audio_path:
        raise gr.Error("답변을 녹음해 주세요.")
    lang = state["lang"]

    with open(audio_path, "rb") as audio_file:
        spoken = client.audio.transcriptions.create(
            model=STT_MODEL, file=audio_file, language=LANGUAGES[lang]["stt"]).text.strip()
    if not spoken:
        raise gr.Error("음성이 인식되지 않았어요. 다시 녹음해 주세요.")

    grade = ask_json(grading_messages(lang, state["korean"], state["answer"], spoken))
    result = f"점수: {clamp_score(grade.get('score'))}/100\n피드백: {grade.get('feedback', '')}"
    return result, spoken, state["answer"], state["pronunciation"], speak(state["answer"], lang)


def on_language_change(lang):
    show = LANGUAGES[lang]["pronunciation"]
    return {}, "", None, "", "", "", gr.update(value="", visible=show), None


with gr.Blocks(title="AI 회화 퀴즈") as app:
    gr.Markdown("# AI 외국어 회화 퀴즈\n한국어 문장을 보고 외국어로 말해 보세요. AI가 점수와 피드백을 알려 줍니다.")
    state = gr.State({})

    with gr.Row():
        lang = gr.Dropdown(list(LANGUAGES), value="영어", label="언어")
        start_btn = gr.Button("새 문제", variant="primary")
    with gr.Row():
        question = gr.Textbox(label="문제 (한국어)", interactive=False)
        audio = gr.Audio(label="답변 녹음", sources=["microphone", "upload"], type="filepath")
    evaluate_btn = gr.Button("평가하기", variant="primary")
    score = gr.Textbox(label="점수 및 피드백", lines=4, interactive=False)
    recognized = gr.Textbox(label="내가 말한 문장 (음성 인식 결과)", interactive=False)
    model_answer = gr.Textbox(label="모범답안", interactive=False)
    pronunciation = gr.Textbox(label="모범답안 한글 발음 (참고용)", interactive=False,
                               visible=LANGUAGES["영어"]["pronunciation"])
    model_audio = gr.Audio(label="모범답안 발음 듣기", interactive=False)

    outputs = [question, state, audio, score, recognized, model_answer, pronunciation, model_audio]
    start_btn.click(new_question, [lang, state], outputs)
    lang.change(on_language_change, lang,
                [state, question, audio, score, recognized, model_answer, pronunciation, model_audio])
    evaluate_btn.click(evaluate, [audio, state], [score, recognized, model_answer, pronunciation, model_audio])

if __name__ == "__main__":
    app.launch(share=bool(os.getenv("GRADIO_SHARE")))
