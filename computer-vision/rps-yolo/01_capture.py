"""1단계: 웹캠으로 가위·바위·보 손 사진을 클래스별로 촬영합니다.

1/2/3 키로 클래스(rock/sci/paper)를 고르고 SPACE로 촬영을 시작하면,
0.1초마다 한 장씩 Data/ 폴더에 rock_0001.jpg 형식으로 저장합니다. (클래스별 100장)
화면은 거울처럼 좌우 반전해서 저장하며, 이후 예측·게임에서도 똑같이 반전합니다.
"""
import cv2
import time
from pathlib import Path

# ==========================================
# 1. 기본 설정
# ==========================================

DATA_DIR = Path(__file__).resolve().parent / "Data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

TARGET_COUNT = 100       # 동작별 촬영 목표
CAPTURE_INTERVAL = 0.1   # 촬영 간격 (초)
COUNTDOWN = 3            # 촬영 시작 전 대기시간

LABELS = {
    ord("1"): "rock",     # 바위
    ord("2"): "sci",      # 가위
    ord("3"): "paper"     # 보
}

# 기존 사진 확인
def get_next_number(label):
    numbers = []

    for path in DATA_DIR.glob(f"{label}_*.jpg"):
        try:
            numbers.append(int(path.stem.split("_")[-1]))
        except ValueError:
            continue

    return max(numbers, default=0) + 1


next_numbers = {
    label: get_next_number(label)
    for label in LABELS.values()
}

counts = {
    label: len(list(DATA_DIR.glob(f"{label}_*.jpg")))
    for label in LABELS.values()
}

# ==========================================
# 2. 웹캠 실행
# ==========================================

cap = cv2.VideoCapture(0)

if not cap.isOpened():
    raise RuntimeError("웹캠을 열 수 없습니다.")

cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

current_label = "rock"
capturing = False
start_time = 0
last_capture = 0

print("===== RPS Auto Capture =====")
print("1: Rock")
print("2: Scissors")
print("3: Paper")
print("SPACE: Start / Pause")
print("Q: Quit")

# ==========================================
# 3. 자동 촬영
# ==========================================

while True:

    ret, frame = cap.read()

    if not ret:
        print("카메라 영상을 읽을 수 없습니다.")
        break

    # 좌우 반전 (거울 모드)
    frame = cv2.flip(frame, 1)

    # 원본 저장용 (화면 안내 문구 제외)
    save_frame = frame.copy()

    now = time.monotonic()

    if capturing:

        remaining = start_time - now

        if remaining > 0:
            status = f"Starting in {remaining:.1f}s"

        else:
            status = "CAPTURING"

            if now - last_capture >= CAPTURE_INTERVAL:

                if counts[current_label] < TARGET_COUNT:

                    number = next_numbers[current_label]

                    filename = (
                        f"{current_label}_{number:04d}.jpg"
                    )

                    filepath = DATA_DIR / filename

                    success = cv2.imwrite(
                        str(filepath),
                        save_frame
                    )

                    if success:
                        counts[current_label] += 1
                        next_numbers[current_label] += 1
                        last_capture = now

                        print(
                            f"Saved: {filename}"
                            f" ({counts[current_label]}/{TARGET_COUNT})"
                        )
                    else:
                        print("이미지 저장 실패:", filepath)
                        capturing = False

                if counts[current_label] >= TARGET_COUNT:
                    capturing = False
                    print(f"{current_label} 촬영 완료!")

    else:
        status = "PAUSED - Press SPACE to start"

    # ======================================
    # 4. 화면 정보 표시
    # ======================================

    cv2.putText(
        frame,
        f"Class: {current_label}",
        (30, 45),
        cv2.FONT_HERSHEY_SIMPLEX,
        1,
        (0, 255, 0),
        2
    )

    cv2.putText(
        frame,
        f"Count: {counts[current_label]}/{TARGET_COUNT}",
        (30, 90),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (0, 255, 255),
        2
    )

    cv2.putText(
        frame,
        status,
        (30, 135),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (0, 0, 255),
        2
    )

    cv2.putText(
        frame,
        "1:Rock  2:Sci  3:Paper  SPACE:Start/Pause  Q:Quit",
        (30, frame.shape[0] - 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.6,
        (255, 255, 255),
        2
    )

    cv2.imshow("RPS Auto Capture", frame)

    key = cv2.waitKey(1) & 0xFF

    # 클래스 변경
    if key in LABELS:
        current_label = LABELS[key]
        capturing = False

        print("Selected:", current_label)

    # 촬영 시작 / 정지
    elif key == 32:

        if capturing:
            capturing = False

        elif counts[current_label] < TARGET_COUNT:
            capturing = True
            start_time = time.monotonic() + COUNTDOWN
            last_capture = 0

        else:
            print("이미 100장을 촬영했습니다.")

    # 종료
    elif key == ord("q"):
        break

cap.release()
cv2.destroyAllWindows()

print("촬영 종료!")
print("최종 촬영 개수:", counts)
