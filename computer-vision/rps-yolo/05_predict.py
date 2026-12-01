"""5단계: 학습한 모델로 웹캠 속 가위·바위·보를 실시간 탐지합니다. (Q: 종료)"""
import argparse

import cv2
import torch
from ultralytics import YOLO

from weights import find_best_weights


def main():
    parser = argparse.ArgumentParser(description="가위바위보 실시간 탐지")
    parser.add_argument("--weights", help="best.pt 경로 (생략하면 자동으로 찾음)")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--conf", type=float, default=0.5)
    args = parser.parse_args()

    model = YOLO(str(find_best_weights(args.weights)))
    device = 0 if torch.cuda.is_available() else "cpu"
    print("클래스:", model.names)

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError("웹캠을 열 수 없습니다. --camera 1 로 바꿔 보세요.")

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.flip(frame, 1)  # 촬영 때와 똑같이 좌우 반전
        result = model.predict(source=frame, conf=args.conf, device=device, verbose=False)[0]
        cv2.imshow("YOLO11 RPS Detection", result.plot())
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
