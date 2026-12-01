# 직접 만든 듀오링고 — AI 외국어 회화 퀴즈

> 한국어 문장을 보고 외국어로 **말하면**, AI가 듣고 채점·교정한 뒤 모범답안 발음까지 들려주는 회화 연습 앱

| 영어 | 일본어 (한글 발음 표시) |
|---|---|
| <img src="examples/duo-english.jpg" alt="영어 퀴즈: 여행 가고 싶어 → I want to travel, 100점"> | <img src="examples/duo-japanese.jpg" alt="일본어 퀴즈: 커피 한 잔 주세요, 40점과 교정 피드백"> |
| **중국어** | **스페인어** |
| <img src="examples/duo-chinese.jpg" alt="중국어 퀴즈: 오늘 날씨가 정말 좋네요, 100점"> | <img src="examples/duo-spanish.jpg" alt="스페인어 퀴즈: 요즘 어떻게 지내세요, 90점"> |

*언어별로 따로 만들었던 버전의 실행 화면입니다. 지금 코드는 이 기능을 언어 선택 앱 하나로 합쳤습니다.*

**지원 언어:** 영어 · 중국어 · 스페인어 · 일본어 · 프랑스어 (일본어·프랑스어는 한글 발음도 함께 보여 줌)

## 어떻게 동작하나

```
문제 출제 (LLM, JSON)  →  내가 말하기  →  STT  →  LLM 채점·교정 (JSON)  →  TTS로 모범답안 듣기
```

| 단계 | 모델 | 포인트 |
|---|---|---|
| 출제 | `gpt-4o-mini` | 생활 주제 10개를 겹치지 않게 돌며, 한국어 문제와 모범답안을 JSON으로 한 번에 생성 |
| 음성 인식 | `gpt-4o-mini-transcribe` | 언어 코드를 지정해 인식 정확도를 높임 |
| 채점 | `gpt-4o-mini` | 언어별 문법 기준(관사, 양사, 조사, 성수 일치 등)으로 0~100점과 한국어 피드백 |
| 발음 | `gpt-4o-mini-tts` | 초보자용으로 천천히, 원어민 억양으로 읽기 |

- **공정한 채점:** 음성 인식 결과(텍스트)만으로 채점하므로 발음·억양은 점수에서 빼도록 기준을 명시했습니다.
- **언어 추가가 쉬운 구조:** `languages.py`에 설정 한 덩어리만 추가하면 새 언어가 생깁니다.

## 파일

| 파일 | 내용 |
|---|---|
| `app.py` | Gradio 화면, OpenAI API 호출 |
| `languages.py` | 언어별 출제·채점·발음 설정, 주제 목록 |
| `quiz.py` | 프롬프트 만들기, 주제 고르기 (API 없이 테스트 가능) |

## 실행

```powershell
pip install -r requirements.txt
$env:OPENAI_API_KEY="sk-..."      # macOS/Linux: export OPENAI_API_KEY=sk-...
python app.py
```

브라우저에서 `http://127.0.0.1:7860`이 열립니다. 언어를 고르고 **새 문제** → 녹음 → **평가하기** 순서로 진행하세요.
Colab에서는 보안 비밀에 `OPENAI_API_KEY`를 저장해 두면 자동으로 읽습니다.

---
NVIDIA AI CAMPUS 과정 실습에서 출발해, 언어별로 따로 있던 앱 4개를 하나로 합치고 영어를 추가했습니다.
