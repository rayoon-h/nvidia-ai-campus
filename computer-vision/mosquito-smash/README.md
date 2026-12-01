# MOSQUITO SMASH — 웹캠 모기잡기 아케이드

**[▶ 브라우저에서 바로 플레이 →](https://rayoon-h.github.io/nvidia-ai-campus/computer-vision/mosquito-smash/web/)** (설치 없이 웹캠·마우스로)

> 웹캠 앞에서 손을 휘둘러 화면 속 모기를 잡는 60초 아케이드 게임

## 게임 방법

- 손목을 모기 위로 가져가거나 **휘둘러 지나가면** 잡힙니다.
- 일반(청록) · 빠른(분홍) · 골드(노랑, 점수 2.5배) 모기가 나오고, 연속으로 잡으면 콤보 배수가 올라갑니다.
- 모기를 놓치면 목숨이 줄어듭니다. 60초가 끝나거나 목숨 6개를 다 잃으면 게임 종료.

## 기술 포인트

| 포인트 | 내용 |
|---|---|
| 포즈 인식 | YOLO11 Pose(`yolo11n-pose.pt`)로 손목·팔꿈치·어깨 키포인트 추출, 화면에 맞게 거울 반전 |
| 스윙 판정 | 손목의 **이동 경로(선분)와 모기 사이의 거리**로 충돌을 판정해, 빠르게 휘둘러도 놓치지 않음 |
| 튀는 좌표 처리 | 포즈를 잃었다 다시 잡을 때 생기는 큰 점프는 무시하고, 손마다 쿨다운을 둬서 한 번에 여러 번 판정되지 않게 함 |
| 반응 속도 | 카메라·추론은 백그라운드 스레드, 화면은 60 FPS 메인 루프로 분리 |
| 대체 입력 | 카메라가 없어도 마우스(클릭·드래그)와 키보드로 플레이 가능 |
| 테스트 | `--self-test`로 카메라 없이 게임 규칙(충돌, 점수, 콤보, 목숨, 일시정지) 검증 |

## 실행

```powershell
pip install -r requirements.txt
python mosquito_smash.py              # 웹캠 + 포즈 인식
python mosquito_smash.py --mouse      # 웹캠 없이 마우스·키보드로
python mosquito_smash.py --self-test  # 게임 규칙 테스트
```

| 키 | 기능 |
|---|---|
| `ENTER` / `SPACE` | 시작 |
| `P` | 일시정지 |
| `R` | 다시 시작 |
| `E` | 포즈 인식 켜기/끄기 |
| `V` | 웹캠 화면 보이기/숨기기 |
| `ESC` | 종료 |

웹캠 영상은 저장하지 않고, 최고 점수만 `mosquito_smash_highscore.json`에 저장합니다.

---
NVIDIA AI CAMPUS 과정 프로젝트입니다.

## 웹 버전

web/ 폴더는 같은 게임 규칙(`Rules`)을 자바스크립트로 옮기고, 포즈 인식을 YOLO11 Pose 대신 브라우저용 **MediaPipe Pose Landmarker**로 바꾼 버전입니다. 손목 경로 판정(선분-점 거리), 히트박스, 쿨다운, 큰 점프 무시 규칙은 원래 코드와 같습니다. 카메라 없이 마우스·터치·키보드로도 플레이할 수 있습니다.

- 바로 열기: https://rayoon-h.github.io/nvidia-ai-campus/computer-vision/mosquito-smash/web/
- 영상은 브라우저 안에서만 처리되고 저장·전송되지 않습니다.
- 로컬에서 열려면 이 폴더에서 `python -m http.server` 실행 후 `http://localhost:8000/web/` (파일을 더블클릭하면 모듈 로딩이 막혀서 동작하지 않아요)
