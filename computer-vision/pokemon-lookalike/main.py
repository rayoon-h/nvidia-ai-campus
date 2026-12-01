"""나는 어떤 포켓몬? - 웹캠 실시간 추론 (ResNet18 전이학습 모델)

웹캠 속 얼굴을 찾아서, 얼굴 옆에 가장 닮은 포켓몬의 사진과 이름을 띄웁니다.

준비물
  1) pokemon_resnet18.pth : 코랩 노트북(pokemon_resnet18_전이학습.ipynb)에서 학습하고 내려받은 파일
                            (이 파일과 같은 폴더에 두세요)
  2) pip install -U torch torchvision opencv-python numpy truststore certifi

실행
  python main.py                   웹캠으로 실행
  python main.py --camera 1        웹캠이 안 열리면 번호를 바꿔 보세요
  python main.py --backend msmf    화면이 검거나 안 열리면 접근 방식을 바꿔 보세요
  python main.py --image me.jpg    사진 한 장으로 테스트 (결과를 me_result.png로 저장)

키: q 또는 Esc = 종료, s = 스크린샷 저장
"""
import argparse
import os
import sys
import ssl
import urllib.error
import tempfile
import time
import unicodedata
import urllib.request
from collections import deque
from pathlib import Path

import cv2
import numpy as np
import torch
from torch import nn
from torchvision.models import resnet18

HERE = Path(__file__).resolve().parent
DEFAULT_CHECKPOINT = HERE / "pokemon_resnet18.pth"
# OpenCV 5의 ONNX 엔진은 가변 해상도를 위한 dynamic-shape 모델을 사용합니다.
YUNET_NAME = ("face_detection_yunet_2026may.onnx"
              if int(cv2.__version__.split(".")[0]) >= 5
              else "face_detection_yunet_2023mar.onnx")
YUNET_URLS = (
    "https://media.githubusercontent.com/media/opencv/opencv_zoo/main/"
    "models/face_detection_yunet/" + YUNET_NAME,
    "https://huggingface.co/opencv/opencv_zoo/resolve/main/"
    "models/face_detection_yunet/" + YUNET_NAME,
)

FRAME_HEIGHT = 480      # 화면에 보여줄 웹캠 영상 높이
SMOOTHING_FRAMES = 5    # 최근 몇 프레임의 점수를 평균 낼지 (클수록 결과가 덜 흔들림)
FACE_MARGIN = 0.25      # 모델에 넣을 얼굴을 자를 때 얼굴 상자 주변에 남길 여유 비율
CARD_GAP = 12           # 얼굴 상자와 포켓몬 카드 사이 간격(픽셀)
WINDOW_NAME = "Pokemon Mirror (q: quit, s: screenshot)"


# ───────────────────────── 모델 ─────────────────────────
class PokemonModel:
    def __init__(self, checkpoint_path, device):
        # 이름·그림(bytes)·텐서만 들어 있으므로 weights_only=True로 안전하게 불러옵니다.
        ckpt = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
        net = resnet18(weights=None)
        net.fc = nn.Linear(net.fc.in_features, ckpt["num_classes"])
        net.load_state_dict(ckpt["model_state_dict"])
        self.net = net.to(device).eval()
        self.device = device
        self.size = ckpt["input_size"]
        self.mean = np.array(ckpt["mean"], dtype=np.float32)
        self.std = np.array(ckpt["std"], dtype=np.float32)
        self.names = ckpt["class_names"]
        self.types = ckpt["class_types"]
        self.card_jpegs = ckpt["card_jpegs"]
        self.logit_mean = ckpt["logit_mean"].to(device)
        self.logit_std = ckpt["logit_std"].to(device)
        self._cards = {}

    def preprocess(self, face_bgr):
        """얼굴 사진(BGR) -> 모델 입력 Tensor (1,3,H,W). 학습 때와 같은 방식입니다."""
        rgb = cv2.cvtColor(face_bgr, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        side = max(h, w)                       # 흰색으로 정사각형을 만든 뒤 줄입니다.
        canvas = np.full((side, side, 3), 255, dtype=np.uint8)
        top, left = (side - h) // 2, (side - w) // 2
        canvas[top:top + h, left:left + w] = rgb
        canvas = cv2.resize(canvas, (self.size, self.size), interpolation=cv2.INTER_AREA)
        x = (canvas.astype(np.float32) / 255 - self.mean) / self.std
        return torch.from_numpy(x).permute(2, 0, 1).unsqueeze(0)

    @torch.no_grad()
    def logits(self, face_bgr):
        return self.net(self.preprocess(face_bgr).to(self.device))[0]

    def top_matches(self, logits, k=3):
        """점수를 사람 얼굴 기준으로 보정한 뒤, 가장 닮은 포켓몬 k마리를 돌려줍니다."""
        z = (logits - self.logit_mean) / self.logit_std
        values, positions = z.topk(k)
        return [{"position": p, "dex": p + 1, "name": self.names[p], "types": self.types[p], "score": v}
                for v, p in zip(values.tolist(), positions.tolist())]

    def card(self, position, size):
        """포켓몬 그림(BGR)을 size x size로 돌려줍니다. 한 번 만든 것은 저장해 둡니다."""
        key = (position, size)
        if key not in self._cards:
            data = np.frombuffer(self.card_jpegs[position], dtype=np.uint8)
            image = cv2.imdecode(data, cv2.IMREAD_COLOR)
            self._cards[key] = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
        return self._cards[key]


# ───────────────────────── 얼굴 찾기 ─────────────────────────
def yunet_path():
    """OpenCV에서 읽을 수 있는 영문 경로 중 쓰기 가능한 캐시를 고릅니다."""
    bases = [HERE, Path(tempfile.gettempdir())]
    bases += [Path(os.environ[key]) for key in ("PUBLIC", "ProgramData") if os.environ.get(key)]
    for base in bases:
        folder = base / "pokemon_yunet_cache"
        if not str(folder).isascii():
            continue
        try:
            folder.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryFile(dir=folder):
                pass
            return folder / YUNET_NAME
        except OSError:
            continue
    raise RuntimeError("YuNet 저장용 영문 경로가 없습니다. 프로젝트를 C:\\pokemon 등으로 옮겨 주세요.")


def download_yunet(path):
    """인증서 검증을 유지하며 OS 인증서와 certifi를 순서대로 시도합니다."""
    contexts = []
    try:
        import truststore
        contexts.append(truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT))
    except ImportError:
        pass
    contexts.append(ssl.create_default_context())
    try:
        import certifi
        contexts.append(ssl.create_default_context(cafile=certifi.where()))
    except ImportError:
        pass

    errors = []
    for url in YUNET_URLS:
        for context in contexts:
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "PokemonMirror/1.0"})
                with urllib.request.urlopen(request, context=context, timeout=20) as response:
                    data = response.read(5_000_001)
                # Git LFS 포인터나 오류 HTML을 모델로 저장하지 않습니다.
                if not 100_000 <= len(data) <= 5_000_000 or data.lstrip().startswith((b"<", b"version https://git-lfs")):
                    raise ValueError("모델 대신 잘못된 응답을 받았습니다.")
                with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".part", delete=False) as tmp:
                    temporary = Path(tmp.name)
                    try:
                        tmp.write(data)
                    except OSError:
                        temporary.unlink(missing_ok=True)
                        raise
                try:
                    temporary.replace(path)
                finally:
                    temporary.unlink(missing_ok=True)
                print("YuNet 다운로드 완료:", path)
                return
            except (OSError, ValueError) as error:
                errors.append(str(error))
    raise RuntimeError(
        "YuNet 다운로드 실패. python -m pip install -U truststore certifi 를 실행해 주세요.\n"
        "계속 실패하면 브라우저에서 " + YUNET_URLS[0] + " 을 내려받아\n"
        + str(path) + " 에 저장해 주세요.\n마지막 오류: " + errors[-1]
    )


class FaceFinder:
    """OpenCV 4/5의 YuNet으로 얼굴을 찾습니다. Haar/contrib는 필요 없습니다."""

    def __init__(self):
        api = getattr(cv2, "FaceDetectorYN", None)
        create = getattr(api, "create", None) or getattr(cv2, "FaceDetectorYN_create", None)
        if create is None:
            raise RuntimeError("YuNet API가 없습니다. python -m pip install -U opencv-python 을 실행해 주세요.")
        path = yunet_path()
        # main.py 옆에 수동으로 내려받은 모델도 사용할 수 있습니다.
        local = HERE / YUNET_NAME
        if not path.exists() and local.is_file():
            path.write_bytes(local.read_bytes())
        for attempt in range(2):
            if not path.exists():
                print("얼굴 탐지 모델(YuNet)을 내려받습니다...")
                download_yunet(path)
            try:
                self.yunet = create(str(path), "", (320, 320), 0.8, 0.3, 5000)
                # 파일 로딩뿐 아니라 실제 DNN 실행도 확인합니다.
                self.yunet.detect(np.zeros((320, 320, 3), dtype=np.uint8))
                break
            except cv2.error as error:
                if attempt == 1:
                    raise RuntimeError("YuNet 초기화 실패. OpenCV를 업데이트해 주세요.\n" + str(error)) from error
                print("캐시 모델을 다시 내려받습니다:", error)
                path.unlink(missing_ok=True)
        print("얼굴 탐지: YuNet / OpenCV", cv2.__version__)

    def find(self, frame):
        """가장 큰 얼굴 상자 (x, y, w, h)를 돌려줍니다. 없으면 None."""
        height, width = frame.shape[:2]
        self.yunet.setInputSize((width, height))
        _, found = self.yunet.detect(frame)
        if found is None or len(found) == 0:
            return None
        x, y, w, h = max(found, key=lambda f: f[2] * f[3])[:4]
        left, top = max(0, int(x)), max(0, int(y))
        right, bottom = min(width, int(x + w)), min(height, int(y + h))
        if right - left < 40 or bottom - top < 40:
            return None
        return left, top, right - left, bottom - top


def crop_with_margin(frame, box):
    """얼굴 상자에 여유를 더해 잘라낸 사진을 돌려줍니다."""
    x, y, w, h = box
    height, width = frame.shape[:2]
    margin = int(FACE_MARGIN * w)
    return frame[max(0, y - margin):min(height, y + h + margin), max(0, x - margin):min(width, x + w + margin)]


# ───────────────────────── 화면 그리기 ─────────────────────────
def ascii_text(text):
    """OpenCV 글꼴은 영문만 그릴 수 있어서 é, ♀ 같은 글자를 영문으로 바꿉니다."""
    text = text.replace("♀", " F").replace("♂", " M")
    return unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")


def fit_scale(text, max_width, scale, thickness):
    """글자가 max_width를 넘으면 크기를 줄여서, 들어가는 가장 큰 크기를 돌려줍니다."""
    while scale > 0.3:
        (width, _), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)
        if width <= max_width:
            break
        scale -= 0.05
    return scale


def put_text(image, text, x, y, max_width, scale, color, thickness):
    cv2.putText(image, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, fit_scale(text, max_width, scale, thickness),
                color, thickness, cv2.LINE_AA)


def draw_pokemon_next_to_face(screen, model, box, matches):
    """얼굴 상자 옆(오른쪽, 자리가 없으면 왼쪽)에 포켓몬 사진과 이름을 그립니다."""
    x, y, w, h = box
    frame_h, frame_w = screen.shape[:2]
    first = matches[0]

    card = int(np.clip(h * 1.1, 120, 200))     # 얼굴 크기에 맞춰 사진 크기를 정합니다.
    label_h = 62                                # 사진 아래 글자 영역 높이
    box_w, box_h = card, card + label_h

    # 얼굴 오른쪽에 두고, 화면 밖으로 나가면 왼쪽에 둡니다.
    left = x + w + CARD_GAP
    if left + box_w > frame_w:
        left = x - CARD_GAP - box_w
    left = int(np.clip(left, 0, frame_w - box_w))
    top = int(np.clip(y + h // 2 - box_h // 2, 0, frame_h - box_h))

    # 흰 카드 바탕 + 포켓몬 사진 + 번호·이름·타입
    cv2.rectangle(screen, (left, top), (left + box_w, top + box_h), (255, 255, 255), -1)
    screen[top:top + card, left:left + card] = model.card(first["position"], card)
    cv2.rectangle(screen, (left, top), (left + box_w, top + box_h), (60, 60, 60), 2)

    text_w = box_w - 12
    put_text(screen, f"No.{first['dex']:04d}", left + 6, top + card + 16, text_w, 0.5, (110, 110, 110), 1)
    put_text(screen, ascii_text(first["name"]), left + 6, top + card + 38, text_w, 0.8, (20, 20, 20), 2)
    put_text(screen, ascii_text(first["types"]), left + 6, top + card + 56, text_w, 0.45, (110, 110, 110), 1)


def draw_extras(screen, matches, fps):
    """왼쪽 위에 2~3위 후보를, 왼쪽 아래에 FPS를 작게 적습니다."""
    for rank, match in enumerate(matches[1:], start=2):
        text = f"{rank}. {ascii_text(match['name'])} ({match['score']:.1f})"
        y = 22 * (rank - 1)
        put_text(screen, text, 10, y, 260, 0.55, (0, 0, 0), 3)         # 검은 테두리
        put_text(screen, text, 10, y, 260, 0.55, (255, 255, 255), 1)   # 흰 글자
    if fps is not None:
        put_text(screen, f"{fps:.1f} FPS", 10, screen.shape[0] - 10, 120, 0.5, (255, 255, 255), 1)


def render(screen, model, box, matches, fps=None):
    """얼굴 상자, 얼굴 옆 포켓몬 카드, 부가 정보를 screen 위에 그립니다."""
    if box is None:
        put_text(screen, "Show your face!", 20, screen.shape[0] // 2, screen.shape[1] - 40, 1.0, (0, 0, 0), 4)
        put_text(screen, "Show your face!", 20, screen.shape[0] // 2, screen.shape[1] - 40, 1.0, (255, 255, 255), 2)
    else:
        x, y, w, h = box
        cv2.rectangle(screen, (x, y), (x + w, y + h), (0, 200, 0), 2)
        draw_pokemon_next_to_face(screen, model, box, matches)
        draw_extras(screen, matches, fps)
    return screen


# ───────────────────────── 실행 ─────────────────────────
def run_image(model, finder, image_path):
    frame = cv2.imread(str(image_path))
    if frame is None:
        sys.exit(f"사진을 읽을 수 없습니다: {image_path}")
    scale = FRAME_HEIGHT / frame.shape[0]
    frame = cv2.resize(frame, (int(frame.shape[1] * scale), FRAME_HEIGHT))

    box = finder.find(frame)
    if box is None:
        print("얼굴을 못 찾았습니다. 사진 가운데를 얼굴로 보고 판별합니다.")
        height, width = frame.shape[:2]
        box = (width // 4, height // 4, width // 2, height // 2)
    matches = model.top_matches(model.logits(crop_with_margin(frame, box)))
    for rank, match in enumerate(matches, start=1):
        print(f"{rank}. No.{match['dex']:04d} {match['name']} ({match['types']}) score {match['score']:.2f}")

    out_path = Path(image_path).with_name(Path(image_path).stem + "_result.png")
    cv2.imwrite(str(out_path), render(frame, model, box, matches))
    print("결과 저장:", out_path)


BACKENDS = {"auto": None, "dshow": "CAP_DSHOW", "msmf": "CAP_MSMF", "any": "CAP_ANY"}

CAMERA_TIPS = ["1) Camera privacy switch / shutter / Fn key (laptop)",
               "2) Windows Settings > Privacy > Camera: allow desktop apps",
               "3) Close other apps using the camera (Zoom, Teams, browser)",
               "4) Try: python main.py --camera 1   or   --backend msmf"]


def open_camera(camera_index, backend_name):
    """웹캠을 엽니다. auto이면 Windows에서는 DSHOW를 씁니다."""
    if backend_name == "auto":
        backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
    else:
        backend = getattr(cv2, BACKENDS[backend_name])
    return cv2.VideoCapture(camera_index, backend)


def draw_lines(screen, lines, top):
    """글자 여러 줄을 검은 테두리를 두르고 흰 글자로 씁니다."""
    for i, line in enumerate(lines):
        y = top + 24 * i
        put_text(screen, line, 10, y, screen.shape[1] - 20, 0.6, (0, 0, 0), 3)
        put_text(screen, line, 10, y, screen.shape[1] - 20, 0.6, (255, 255, 255), 1)


def run_webcam(model, finder, camera_index, backend_name="auto"):
    capture = open_camera(camera_index, backend_name)
    if not capture.isOpened():
        sys.exit("웹캠을 열 수 없습니다. --camera 1 로 바꾸거나, 카메라를 쓰는 다른 프로그램(줌, 팀즈 등)을 끄고, "
                 "--backend msmf 도 시도해 보세요.")
    capture.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    recent = deque(maxlen=SMOOTHING_FRAMES)   # 최근 프레임의 점수를 평균 내서 결과가 덜 흔들리게 합니다.
    frames, started = 0, time.time()
    no_face_since, black_count, warned = None, 0, False
    print("OpenCV 창이 떴습니다. (q: 종료, s: 스크린샷)")
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                print("웹캠 프레임을 읽지 못했습니다.")
                break
            frame = cv2.flip(frame, 1)   # 거울처럼 좌우 반전
            scale = FRAME_HEIGHT / frame.shape[0]
            frame = cv2.resize(frame, (int(frame.shape[1] * scale), FRAME_HEIGHT))

            black_count = black_count + 1 if frame.max() < 15 else 0   # 카메라가 검은 화면만 보낼 때
            if black_count == 30 and not warned:
                warned = True
                print("카메라 화면이 검은색입니다. 얼굴 문제가 아니라 카메라가 막혀 있는 것입니다.")
                print("\n".join(CAMERA_TIPS))

            box = finder.find(frame)
            matches = None
            if box is None:
                recent.clear()
                no_face_since = no_face_since or time.time()
            else:
                no_face_since = None
                recent.append(model.logits(crop_with_margin(frame, box)))
                matches = model.top_matches(torch.stack(list(recent)).mean(dim=0))

            frames += 1
            fps = frames / (time.time() - started)
            screen = render(frame, model, box, matches, fps)
            if black_count >= 30:
                draw_lines(screen, ["CAMERA IMAGE IS BLACK (camera is blocked)"] + CAMERA_TIPS, 60)
            elif no_face_since and time.time() - no_face_since > 5:
                draw_lines(screen, ["No face found. Face the camera in good light."], screen.shape[0] - 20)
            cv2.imshow(WINDOW_NAME, screen)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27):
                break
            if key == ord("s"):
                shot = Path(f"pokemon_mirror_{time.strftime('%Y%m%d_%H%M%S')}.png")
                cv2.imwrite(str(shot), screen)
                print("스크린샷 저장:", shot.resolve())
            if cv2.getWindowProperty(WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                break
    except KeyboardInterrupt:
        pass
    finally:
        capture.release()
        cv2.destroyAllWindows()
    print(f"평균 초당 {frames / max(time.time() - started, 1e-6):.1f}회 판별")


def find_checkpoint(path):
    """기본 위치에 없으면, 이 폴더의 .pth 파일이 하나일 때 그것을 씁니다."""
    if Path(path).exists():
        return Path(path)
    candidates = sorted(HERE.glob("*.pth"))
    if len(candidates) == 1:
        print("pokemon_resnet18.pth가 없어서", candidates[0].name, "을(를) 사용합니다.")
        return candidates[0]
    sys.exit(f"{path} 파일이 없습니다. 코랩 노트북에서 학습한 뒤 내려받아 main.py와 같은 폴더에 두세요.")


def main():
    parser = argparse.ArgumentParser(description="웹캠 속 내 얼굴과 닮은 포켓몬 찾기")
    parser.add_argument("--checkpoint", default=str(DEFAULT_CHECKPOINT))
    parser.add_argument("--camera", type=int, default=0, help="웹캠 번호 (기본 0)")
    parser.add_argument("--backend", choices=list(BACKENDS), default="auto",
                        help="카메라 접근 방식 (화면이 검거나 안 열리면 msmf 또는 any를 시도)")
    parser.add_argument("--image", help="웹캠 대신 사진 한 장으로 테스트")
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print("device:", device)
    model = PokemonModel(find_checkpoint(args.checkpoint), device)
    try:
        finder = FaceFinder()
    except RuntimeError as error:
        sys.exit(str(error))

    if args.image:
        run_image(model, finder, args.image)
    else:
        run_webcam(model, finder, args.camera, args.backend)


if __name__ == "__main__":
    main()
