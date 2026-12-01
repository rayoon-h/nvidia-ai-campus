# VibeCast — 멀티 에이전트 크리에이터 스튜디오

> 트렌드 탐색부터 흥행 분석, 촬영 대본, 리스크 진단까지 5개 AI 에이전트가 협업하는 크리에이터 기획 서비스

- **팀 프로젝트 (5인, 팀명 온컨크)** · NVIDIA AI CAMPUS AI코어 엔지니어 AX과정 미니 프로젝트 · 2026.11
- **내 역할:** 팀장 · Discovery 담당 (트렌드 소재 발굴, 레퍼런스 영상 추천)
- **코드:** 팀 저장소 [hyunseochae/onconc](https://github.com/hyunseochae/onconc)
- **라이브 데모:** [onconc.isitsoft.kr](https://onconc.isitsoft.kr)

코드는 팀 저장소에서 관리하므로 이 폴더에는 소개만 둡니다.

## 해결하려는 문제

크리에이터는 영상 하나를 만들 때마다 혼자 고민합니다.

- 다음 영상은 뭘로 만들지?
- 요즘 잘되는 영상은 뭐고, 왜 잘됐지?
- 어떤 구도와 흐름으로 찍고, 대본은 어떻게 쓰지?
- 올렸다가 논란이 생기면 어떡하지?

## 구조

| 에이전트 | 하는 일 |
|---|---|
| Total Trend Agent | YouTube · Google 뉴스 · Trends 신호를 병렬로 모아 지금 뜨는 소재 추천 |
| YouTube Trend Agent | 관련도 + 최근 180일 인기 2트랙 검색, 오리지널 크리에이터 영상 선별 |
| Analysis Agent | 키프레임(최대 180장) VLM 분석 + 자막·댓글로 흥행 구조 분석 |
| Script Agent | 분석을 바탕으로 스토리보드와 촬영 대본(PDF) 생성 |
| Risk Agent | 논란·평판 리스크 사전 진단 |

- **흐름:** LangGraph로 에이전트를 연결하고, 탐색 경로를 두 가지(지금 뜨는 주제 찾기 / 벤치마킹 영상 바로 찾기)로 나눴습니다. 중간에 사용자가 직접 고르는 단계(Human-in-the-loop)가 있습니다.
- **4계층 오리지널 크리에이터 필터:** 양산형 채널 차단 → 구독자 규모별 점수 보정 → 썸네일 VLM 검증 → 부족분 자동 보강
- **스택:** Python · FastAPI · LangGraph · OpenAI LLM/VLM · YouTube Data API · Next.js · SSE · Docker Compose

## 결과

- 분석 파이프라인 **약 160초 → 42초** (약 4배 단축)
- 대본 작성 시간 **약 90% 단축** (발표 기준)
