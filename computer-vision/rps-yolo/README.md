# 웹캠 가위바위보 — 직접 만든 데이터로 학습한 YOLO11 객체 탐지

> 웹캠에 손 모양을 보여 주면, 직접 촬영·라벨링한 데이터로 학습한 모델이 가위·바위·보를 알아보고 컴퓨터와 한 판 겨룹니다.

데이터 수집부터 게임까지 **객체 탐지 파이프라인 전체를 직접** 만들었습니다.

## 파이프라인

| 단계 | 파일 | 하는 일 |
|---|---|---|
| 1. 촬영 | `01_capture.py` | 웹캠으로 rock · sci · paper 클래스별 100장씩, 0.1초 간격 자동 촬영 (거울 반전) |
| 2. 분할 | `02_split.py` | 클래스별 train 80% / val 20%로 나눔 (seed 42) → train 240장 · val 60장 |
| 3. 라벨링 | (CVAT) | CVAT에 올려 손마다 바운딩 박스와 클래스를 지정하고 YOLO 형식으로 내보냄 |
| 4. 학습 | `04_train.py` | COCO 사전학습 `yolo11n.pt`를 전이학습 (50 epoch, 640px, batch 8, GPU) |
| 5. 확인 | `05_predict.py` | 웹캠으로 실시간 탐지 결과 확인 |
| 6. 게임 | `06_game.py` | 신뢰도가 가장 높은 손 하나로 컴퓨터와 승부 |

## 결과

검증 데이터 60장(클래스별 20장) 기준, `best.pt`(22 epoch) 성능입니다.

| Precision | Recall | mAP@50 | mAP@50-95 |
|---|---|---|---|
| 0.922 | 0.871 | **0.938** | 0.496 |

<img src="results/confusion_matrix_normalized.jpg" width="420" alt="정규화 혼동 행렬: rock 0.90, sci 1.00, paper 1.00">

- 가위(sci)와 보(paper)는 검증 손을 모두 맞혔고, 바위(rock)는 90%를 맞혔습니다.
- **배경을 손으로 잘못 잡는 경우**가 남아 있습니다(혼동 행렬의 background 열). 라벨링을 살펴보니 학습 이미지 중 라벨이 있는 장이 rock 79 · sci 71 · paper **38**장(각 80장 중)으로, 보 사진 절반에 박스가 빠져 있었습니다. 손이 찍혔는데 라벨이 없는 사진은 모델에게 "이건 손이 아니다"라고 가르치게 되므로, 라벨을 채우면 성능이 더 오를 것으로 봅니다.

학습 곡선과 PR 곡선은 [`results/`](results) 폴더에 있습니다.

## 정리하면서 고친 점

- **좌우 반전 통일:** 촬영·예측은 거울 반전을 하는데 게임만 반전하지 않아 손 방향이 학습 데이터와 달랐던 문제를 고쳤습니다.
- **GPU가 없어도 동작:** 학습·예측·게임 모두 GPU가 있으면 쓰고, 없으면 CPU로 실행합니다. (원래는 GPU가 없으면 멈춤)
- **가중치 자동 탐색:** `runs/` 아래 가장 최근 `best.pt`를 자동으로 찾습니다. `--weights`로 직접 지정할 수도 있습니다.
- 파일 이름에 단계 번호를 붙여 실행 순서가 보이게 정리했습니다.

## 실행

```powershell
pip install -r requirements.txt

python 01_capture.py      # 1/2/3으로 클래스 선택, SPACE로 촬영
python 02_split.py
# 3) CVAT에서 라벨링 → YOLO 형식으로 내보내 dataset/ 에 풀기
#    data.example.yaml을 data/data.yaml로 복사하고 경로·클래스 순서 확인
python 04_train.py        # --epochs 50 --batch 8
python 05_predict.py
python 06_game.py         # SPACE로 한 판, Q로 종료
```

> 촬영한 손 사진(데이터셋)과 학습된 가중치는 개인 사진이 포함되어 있어 저장소에 올리지 않았습니다.

---
NVIDIA AI CAMPUS 과정 프로젝트입니다.
