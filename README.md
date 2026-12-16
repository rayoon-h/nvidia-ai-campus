# NVIDIA AI CAMPUS 프로젝트 모음

**Rayoon Hyung 형나윤 · AI PM**
NVIDIA AI CAMPUS · K-디지털 트레이닝 AI코어 엔지니어 AX과정에서 만든 프로젝트를 분야별로 정리한 저장소입니다.

포트폴리오 사이트: **[rayoon-h.github.io/portfolio_1](https://rayoon-h.github.io/portfolio_1/)** · 연락: rayoon.hyung@gmail.com

## 브라우저에서 바로 해보기

설치 없이 웹캠(또는 마우스·키보드)으로 바로 실행됩니다. 영상은 브라우저 밖으로 나가지 않습니다.

- [MAESTRO RUSH](https://rayoon-h.github.io/nvidia-ai-campus/computer-vision/maestro-rush/web/) — 손을 들어 오케스트라 지휘
- [MOSQUITO SMASH](https://rayoon-h.github.io/nvidia-ai-campus/computer-vision/mosquito-smash/web/) — 손목을 휘둘러 모기 잡기
- [도형 인식](https://rayoon-h.github.io/nvidia-ai-campus/computer-vision/opencv-shape-detection/web/) — 웹캠·사진 속 도형 구분
- [폭탄 돌리기: 금요일 5시 59분](https://friday-559.onrender.com) — 부장님의 업무 폭탄을 떠넘기는 원형 블록깨기 배틀. 주소를 공유하면 2~10명이 같이 플레이 ([혼자 하는 체험판](https://rayoon-h.github.io/nvidia-ai-campus/games/friday-559/web/))

## 프로젝트

### 🤖 AI Agent
| 프로젝트 | 한 줄 소개 | 기술 |
|---|---|---|
| [VibeCast](ai-agent/vibecast) | 5개 AI 에이전트가 트렌드 탐색부터 흥행 분석·촬영 대본·리스크 진단까지 협업하는 크리에이터 기획 서비스 (팀장) | LangGraph · FastAPI · VLM · Next.js |
| [ShiftStocks 투자 봇](ai-agent/shiftstocks-bot) · [▶ 개발 기록](https://rayoon-h.github.io/nvidia-ai-campus/ai-agent/shiftstocks-bot/record/) | 기사 본문을 읽고 가장 오를 1종목을 골라 매매하는 모의 주식 대회 봇. 30초 대회 55명 중 1위 (+8,248%) | Python · Playwright · 규칙 기반 기사 판단 · Claude Code |
| [영수증 OCR](ai-agent/receipt-ocr) | 영수증 사진을 AI가 읽어 구조화하고, 사람이 검수한 뒤 회사 제출용 PDF·Excel로 내보내는 데스크톱 앱 | OpenAI Vision · Structured Outputs · OpenCV · wxPython |

### 💬 LLM
| 프로젝트 | 한 줄 소개 | 기술 |
|---|---|---|
| [사과 대작전](llm/apology-simulator) | 화난 여자친구가 된 나에게, LLM 남자친구가 진심으로 사과하는 시뮬레이션 게임 | Responses API · 캐릭터 프롬프트 · Tkinter |

### 🎨 Multimodal
| 프로젝트 | 한 줄 소개 | 기술 |
|---|---|---|
| [직접 만든 듀오링고](multimodal/ai-conversation-quiz) | 외국어로 말하면 AI가 듣고 채점·교정하고 발음까지 들려주는 회화 퀴즈 (5개 언어) | STT · LLM · TTS · Gradio |
| [속담 그림 퀴즈](multimodal/proverb-drawing-quiz) | AI가 글자 없이 그린 그림을 보고 속담 맞히기 | 이미지 생성 · Gradio |
| [그림판 아티스트](multimodal/paint-artist) | 대충 그린 그림을 AI가 해석해 완성된 작품으로 | 비전 → 텍스트 → 이미지 생성 |

### 👁️ Computer Vision
| 프로젝트 | 한 줄 소개 | 기술 |
|---|---|---|
| [MAESTRO RUSH](computer-vision/maestro-rush) · [▶ 플레이](https://rayoon-h.github.io/nvidia-ai-campus/computer-vision/maestro-rush/web/) | 손을 들어 오케스트라를 지휘하는 웹캠 리듬 게임 | YOLO11 Pose · Pygame (웹: MediaPipe) |
| [MOSQUITO SMASH](computer-vision/mosquito-smash) · [▶ 플레이](https://rayoon-h.github.io/nvidia-ai-campus/computer-vision/mosquito-smash/web/) | 손을 휘둘러 모기를 잡는 웹캠 아케이드 | YOLO11 Pose · Pygame (웹: MediaPipe) |
| [웹캠 가위바위보](computer-vision/rps-yolo) | 직접 촬영·라벨링한 데이터로 학습한 객체 탐지 게임 | YOLO11 Detect · CVAT |
| [나와 닮은 포켓몬](computer-vision/pokemon-lookalike) | 웹캠 속 얼굴과 닮은 포켓몬 찾기 (1,025종, top-1 78.9%) | ResNet18 전이학습 · YuNet |
| [OpenCV 도형 인식](computer-vision/opencv-shape-detection) · [▶ 해보기](https://rayoon-h.github.io/nvidia-ai-campus/computer-vision/opencv-shape-detection/web/) | 윤곽선으로 삼각형·사각형·원·하트·별·오각형 구분 | OpenCV |

### 🎮 Games
| 프로젝트 | 한 줄 소개 | 기술 |
|---|---|---|
| [폭탄 돌리기: 금요일 5시 59분](games/friday-559) · [▶ 같이 플레이](https://friday-559.onrender.com) · [혼자 체험](https://rayoon-h.github.io/nvidia-ai-campus/games/friday-559/web/) | 2~10명이 각자 기기로 접속해 업무 폭탄을 떠넘기는 360도 원형 블록깨기 배틀 | Node.js · WebSocket · Canvas · Web Audio · Render |

### 🧱 OOP
| 프로젝트 | 한 줄 소개 | 기술 |
|---|---|---|
| [Dice Battle](oop/dice-battle) | 전사·도적·마법사가 주사위로 싸우는 턴제 배틀 (3인 팀) | Python 클래스 상속 · 메서드 오버라이딩 · 다형성 |

## 공통 실행 방법

각 폴더의 `README.md`에 실행 방법이 있습니다. OpenAI API를 쓰는 프로젝트는 환경변수 `OPENAI_API_KEY`가 필요합니다.

```powershell
cd multimodal/ai-conversation-quiz
pip install -r requirements.txt
$env:OPENAI_API_KEY="sk-..."      # macOS/Linux: export OPENAI_API_KEY=sk-...
python app.py
```

API 키, 학습 데이터, 학습된 가중치(`*.pt`, `*.pth`)는 저장소에 올리지 않습니다. (`.gitignore` 참고)
