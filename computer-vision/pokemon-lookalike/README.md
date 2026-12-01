# 나는 어떤 포켓몬을 닮았을까? — ResNet18 전이학습

> 웹캠 속 내 얼굴을 찾아, 가장 닮은 포켓몬의 그림과 이름을 얼굴 옆에 실시간으로 띄워 줍니다.

| 항목 | 내용 |
|---|---|
| 모델 | ImageNet 사전학습 **ResNet18** → 포켓몬 **1,025종** 분류로 전이학습 |
| 성능 | **test top-1 78.9% · top-5 89.4%** |
| 얼굴 검출 | OpenCV **YuNet** (ONNX) |
| 실행 환경 | 학습: Colab T4 GPU / 추론: 내 PC 웹캠 (CPU 가능) |

## 어떻게 만들었나

1. **데이터:** Hugging Face `JJMack/pokemon-classification-gen1-9`. 뒷모습 이미지는 빼고, 투명 배경을 흰색으로 합성해 128×128로 맞췄습니다.
2. **증강:** 좌우 반전, ±15° 회전, 0.85~1.15배 확대/축소, 밝기 변화 (train에만 적용)
3. **2단계 전이학습**
   - ① 기존 층을 모두 고정하고 마지막 층(fc)만 1025종용으로 교체해 학습 (lr 1e-3, 5 epoch)
   - ② 뒤쪽 블록 `layer4`를 풀어 fc와 함께 미세조정 (lr 1e-4, 5 epoch)
4. **사람 얼굴 보정:** 포켓몬 그림으로만 학습해서 사람 얼굴을 넣으면 결과가 몇몇 포켓몬으로 쏠립니다. CelebA 얼굴 1,500장으로 포켓몬별 점수의 평균·표준편차를 구해 저장하고, 추론할 때 점수를 표준화해서 다양한 포켓몬이 나오게 했습니다.
5. **실시간 추론 (`main.py`):** YuNet으로 가장 큰 얼굴을 찾고 → 여유를 두고 잘라 → 분류 → 최근 5프레임 점수를 평균 내서 결과가 덜 흔들리게 했습니다.

## 파일

| 파일 | 내용 |
|---|---|
| `train_pokemon_resnet18.ipynb` | Colab 학습 노트북 → `pokemon_resnet18.pth` 생성 |
| `main.py` | 웹캠 실시간 추론 프로그램 |

> `pokemon_resnet18.pth`(약 62MB)에는 결과 화면용 포켓몬 공식 그림이 들어 있어 저장소에 올리지 않았습니다. 노트북을 실행해 직접 만들어 주세요.

## 실행

1. Colab에서 `train_pokemon_resnet18.ipynb`를 열고 **T4 GPU**로 위에서부터 실행 → `pokemon_resnet18.pth` 다운로드
2. `main.py`와 같은 폴더에 `.pth`를 두고:

```powershell
pip install -r requirements.txt
python main.py                  # 웹캠
python main.py --image me.jpg   # 사진 한 장으로 테스트
```

처음 실행할 때 YuNet 얼굴 검출 모델을 자동으로 내려받습니다. 키: `q`/`Esc` 종료, `s` 스크린샷.

---
NVIDIA AI CAMPUS 과정 프로젝트입니다. 학습 노트북과 `main.py`는 과정에서 제공된 코드를 바탕으로 전이학습 단계를 직접 구현하고 정리했습니다.
