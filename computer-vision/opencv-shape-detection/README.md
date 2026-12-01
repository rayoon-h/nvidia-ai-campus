# OpenCV 실시간 도형 인식

**[▶ 브라우저에서 바로 해보기 →](https://rayoon-h.github.io/nvidia-ai-campus/computer-vision/opencv-shape-detection/web/)** (설치 없이 웹캠·마우스로)

> 웹캠에 비친 종이 도형을 찾아 삼각형 · 사각형 · 원 · 하트 · 별 · 오각형으로 구분해 표시하는 고전 컴퓨터 비전 실습

<img src="examples/shape.jpg" width="480" alt="종이에 그린 원, 사각형, 삼각형, 하트를 인식해 이름을 표시한 웹캠 화면">

딥러닝 없이 **영상 처리만으로** 도형을 구분합니다.

```
회색조 → 가우시안 블러(5×5) → Canny 엣지 → 바깥 윤곽선 → 면적 필터(1000 이상) → 도형 판별
```

| 판별 | 기준 |
|---|---|
| 삼각형 | 다각형 근사(`approxPolyDP`) 꼭짓점 3개 |
| 사각형 | 꼭짓점 4개 |
| 원 | 꼭짓점 8개 이상 + 원형도 `4πA / P²` ≥ 0.85 |
| 하트 | 꼭짓점 6~9개 + 원형도 0.65~0.85 (둥글지만 위가 파여 원보다 낮음) |
| 별 | 꼭짓점 10개 + 원형도 0.2~0.5 (뾰족해서 매우 낮음) |
| 오각형 | 꼭짓점 5개 + 원형도 0.7~0.87 |

실습 기본 과제(삼각형·사각형·원)에 **하트·별·오각형 판별 규칙을 직접 추가**했습니다.

## 실행

```powershell
pip install -r requirements.txt
python shape_detection.py                # Q로 종료
python shape_detection.py --show-edges   # Canny 엣지 창도 함께
```

---
NVIDIA AI CAMPUS 과정 실습을 정리한 코드입니다. (원래 코드의 종료 함수 오타 `destroyAl1Windows`도 고쳤습니다.)

## 웹 버전

web/ 폴더는 같은 파이프라인(5×5 가우시안 → Canny 80/160 → 바깥 윤곽선 → approxPolyDP)을 순수 자바스크립트로 구현한 버전입니다. 8MB짜리 OpenCV.js 없이 바로 열리고, 웹캠·사진 올리기·예시 사진을 지원합니다. Python OpenCV와 같은 이미지 25장(도형 55개)으로 비교해 엣지 픽셀 99.8% 일치, 도형 판별 55/55 일치를 확인했습니다.

- 바로 열기: https://rayoon-h.github.io/nvidia-ai-campus/computer-vision/opencv-shape-detection/web/
- 영상은 브라우저 안에서만 처리되고 저장·전송되지 않습니다.
- 로컬에서 열려면 이 폴더에서 `python -m http.server` 실행 후 `http://localhost:8000/web/` (파일을 더블클릭하면 모듈 로딩이 막혀서 동작하지 않아요)
