"""OpenCV 실시간 도형 인식

웹캠 영상에서 윤곽선을 찾아 삼각형 · 사각형 · 원 · 하트 · 별 · 오각형을 구분해 표시합니다. (Q: 종료)

처리 순서:
    회색조 → 5x5 가우시안 블러 → Canny 엣지 → 바깥 윤곽선 → 면적 필터 → 도형 판별
"""
import argparse

import cv2
import numpy as np

MIN_AREA = 1000          # 이보다 작은 윤곽선은 잡음으로 보고 무시
CANNY_LOW, CANNY_HIGH = 80, 160
CIRCULARITY_MIN = 0.85   # 원으로 볼 최소 원형도 (1에 가까울수록 원)


def classify_shape(contour):
    """꼭짓점 개수와 원형도로 도형 이름을 돌려줍니다."""
    area = cv2.contourArea(contour)
    perimeter = cv2.arcLength(contour, True)
    if area <= 0 or perimeter == 0:
        return "Unknown"

    vertices = len(cv2.approxPolyDP(contour, 0.02 * perimeter, True))
    circularity = 4 * np.pi * area / (perimeter ** 2)

    # 꼭짓점 수 + 원형도 조합으로 판별 (순서가 중요: 원을 하트보다 먼저 확인)
    if vertices == 3:
        return "Triangle"
    if vertices == 4:
        return "Quadrilateral"
    if vertices >= 8 and circularity >= CIRCULARITY_MIN:
        return "Circle"
    if 6 <= vertices <= 9 and 0.65 <= circularity < CIRCULARITY_MIN:
        return "Heart"        # 둥글지만 위쪽이 파여 원형도가 원보다 낮음
    if vertices == 10 and 0.2 <= circularity <= 0.5:
        return "Star"         # 꼭짓점 10개(바깥 5 + 안쪽 5), 뾰족해서 원형도가 낮음
    if vertices == 5 and 0.7 <= circularity <= 0.87:
        return "Pentagon"
    return "Unknown"


def detect(frame):
    """프레임에서 도형을 찾아 윤곽선과 이름을 그린 결과와 엣지 이미지를 돌려줍니다."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), CANNY_LOW, CANNY_HIGH)
    contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    result = frame.copy()
    for contour in contours:
        if cv2.contourArea(contour) < MIN_AREA:
            continue
        label = classify_shape(contour)
        x, y, _, _ = cv2.boundingRect(contour)
        cv2.drawContours(result, [contour], -1, (0, 255, 0), 2)
        cv2.putText(result, label, (x, max(20, y - 10)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.6, (255, 0, 0), 2, cv2.LINE_AA)
    return result, edges


def main():
    parser = argparse.ArgumentParser(description="OpenCV 실시간 도형 인식")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--show-edges", action="store_true", help="Canny 엣지 창도 함께 보기")
    args = parser.parse_args()

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError("카메라를 열 수 없습니다. --camera 1 로 바꿔 보세요.")

    while True:
        ret, frame = cap.read()
        if not ret:
            break
        result, edges = detect(frame)
        cv2.imshow("Shape Detection", result)
        if args.show_edges:
            cv2.imshow("Edges", edges)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
