"""학습된 가중치(best.pt)를 찾는 도우미."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def find_best_weights(explicit=None):
    """--weights로 준 경로 → 같은 폴더의 best.pt → runs/ 아래 가장 최근 best.pt 순서로 찾습니다."""
    if explicit:
        path = Path(explicit)
        if not path.exists():
            raise FileNotFoundError(f"가중치 파일이 없습니다: {path}")
        return path
    local = BASE_DIR / "best.pt"
    if local.exists():
        return local
    candidates = sorted((BASE_DIR / "runs").glob("*/weights/best.pt"), key=lambda p: p.stat().st_mtime)
    if candidates:
        return candidates[-1]
    raise FileNotFoundError("best.pt를 찾지 못했습니다. 04_train.py로 먼저 학습하거나 --weights로 경로를 지정하세요.")
