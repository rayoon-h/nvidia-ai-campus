"""4단계: CVAT에서 내보낸 YOLO 데이터셋으로 YOLO11n 객체 탐지 모델을 학습합니다.

준비: data/data.yaml (data.example.yaml 참고)
결과: runs/rps_train*/weights/best.pt
"""
import argparse
import os
from pathlib import Path

import torch
from ultralytics import YOLO

BASE_DIR = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description="가위바위보 YOLO11 학습")
    parser.add_argument("--data", default=str(BASE_DIR / "data" / "data.yaml"))
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--imgsz", type=int, default=640)
    parser.add_argument("--batch", type=int, default=8)
    args = parser.parse_args()

    os.chdir(BASE_DIR)
    data_yaml = Path(args.data)
    if not data_yaml.exists():
        raise FileNotFoundError(f"data.yaml이 없습니다: {data_yaml} (data.example.yaml을 참고해 만드세요)")

    device = 0 if torch.cuda.is_available() else "cpu"
    print("학습 장치:", torch.cuda.get_device_name(0) if device == 0 else "CPU (GPU보다 훨씬 느립니다)")

    model = YOLO("yolo11n.pt")  # COCO로 사전학습된 가장 작은 YOLO11 탐지 모델
    model.train(
        data=str(data_yaml),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        workers=0,          # Windows에서 데이터 로더 오류를 피하기 위해 0
        device=device,
        project=str(BASE_DIR / "runs"),
        name="rps_train",
    )
    print("학습 완료! runs/ 폴더의 results.png와 weights/best.pt를 확인하세요.")


if __name__ == "__main__":
    main()
