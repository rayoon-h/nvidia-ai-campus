# OpenCV 실시간 도형 인식

> 웹캠에 비친 종이 도형을 찾아 삼각형 · 사각형 · 원으로 구분해 표시하는 고전 컴퓨터 비전 실습

딥러닝 없이 **영상 처리만으로** 도형을 구분합니다.

```
회색조 → 가우시안 블러(5×5) → Canny 엣지 → 바깥 윤곽선 → 면적 필터(1000 이상) → 도형 판별
```

| 판별 | 기준 |
|---|---|
| 삼각형 | 다각형 근사(`approxPolyDP`) 꼭짓점 3개 |
| 사각형 | 꼭짓점 4개 |
| 원 | 꼭짓점 8개 이상 + 원형도 `4πA / P²` ≥ 0.85 |

## 실행

```powershell
pip install -r requirements.txt
python shape_detection.py                # Q로 종료
python shape_detection.py --show-edges   # Canny 엣지 창도 함께
```

---
NVIDIA AI CAMPUS 과정 실습을 정리한 코드입니다. (원래 코드의 종료 함수 오타 `destroyAl1Windows`도 고쳤습니다.)
