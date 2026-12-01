"""2단계: Data/ 폴더의 사진을 클래스별로 train 80% / val 20%로 나눕니다.

결과: train_data/, val_data/  →  다음 단계에서 CVAT에 올려 바운딩 박스를 라벨링합니다.
"""
from pathlib import Path
import random
import shutil

# =====================================
# 1. Python 파일이 있는 폴더 기준 경로
# =====================================

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "Data"
TRAIN_DIR = BASE_DIR / "train_data"
VAL_DIR = BASE_DIR / "val_data"

TRAIN_DIR.mkdir(parents=True, exist_ok=True)
VAL_DIR.mkdir(parents=True, exist_ok=True)

# =====================================
# 2. Train 80% / Validation 20% 분리
# =====================================

random.seed(42)

labels = ["rock", "sci", "paper"]

for label in labels:

    images = list(DATA_DIR.glob(f"{label}_*.jpg"))

    random.shuffle(images)

    train_count = int(len(images) * 0.8)

    train_images = images[:train_count]
    val_images = images[train_count:]

    for img in train_images:
        destination = TRAIN_DIR / img.name
        if destination.exists():
            raise FileExistsError(destination)
        shutil.move(str(img), str(destination))

    for img in val_images:
        destination = VAL_DIR / img.name
        if destination.exists():
            raise FileExistsError(destination)
        shutil.move(str(img), str(destination))

    print(
        f"{label}: Train {len(train_images)}장 / "
        f"Val {len(val_images)}장"
    )

print("데이터 분리 완료!")
