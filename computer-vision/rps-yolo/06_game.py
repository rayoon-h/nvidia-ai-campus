"""6단계: 웹캠 가위바위보 게임

손 모양을 카메라에 보여 주고 SPACE를 누르면, 탐지된 손(신뢰도가 가장 높은 것)과
컴퓨터의 무작위 선택으로 승부를 냅니다. (Q: 종료)
"""
import argparse
import random
import time

import cv2
import numpy as np
import torch
from ultralytics import YOLO

from weights import find_best_weights

CHOICES = ["rock", "sci", "paper"]
BEATS = {"rock": "sci", "sci": "paper", "paper": "rock"}  # 왼쪽이 오른쪽을 이김


def judge(player, computer):
    if player == computer:
        return "DRAW"
    return "PLAYER WIN" if BEATS[player] == computer else "COMPUTER WIN"


def best_hand(result):
    """신뢰도가 가장 높은 손 하나의 (클래스 이름, 신뢰도)를 돌려줍니다. 없으면 (None, 0)."""
    if result.boxes is None or len(result.boxes) == 0:
        return None, 0.0
    i = int(np.argmax(result.boxes.conf.cpu().numpy()))
    return result.names[int(result.boxes.cls[i].item())], float(result.boxes.conf[i].item())


def put(img, text, color, scale=0.8):
    cv2.putText(img, text, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, scale, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, text, (20, 40), cv2.FONT_HERSHEY_SIMPLEX, scale, color, 2, cv2.LINE_AA)


def main():
    parser = argparse.ArgumentParser(description="웹캠 가위바위보 게임")
    parser.add_argument("--weights", help="best.pt 경로 (생략하면 자동으로 찾음)")
    parser.add_argument("--camera", type=int, default=0)
    args = parser.parse_args()

    model = YOLO(str(find_best_weights(args.weights)))
    device = 0 if torch.cuda.is_available() else "cpu"
    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError("웹캠을 열 수 없습니다. --camera 1 로 바꿔 보세요.")

    message, message_until = "", 0.0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.flip(frame, 1)  # 학습 데이터와 같은 거울 방향
        result = model.predict(frame, imgsz=640, conf=0.5, device=device, verbose=False)[0]
        screen = result.plot()
        player, confidence = best_hand(result)

        if time.time() < message_until:
            put(screen, message, (0, 255, 255))
        else:
            put(screen, "SPACE: PLAY | Q: QUIT", (255, 255, 255), 0.7)
        cv2.imshow("YOLO11 RPS Game", screen)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == 32:  # SPACE
            if player is None:
                message = "NO HAND DETECTED"
            else:
                computer = random.choice(CHOICES)
                message = f"YOU: {player} ({confidence:.2f}) | CPU: {computer} | {judge(player, computer)}"
                print(message)
            message_until = time.time() + 2.5

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
