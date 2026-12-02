"""이미지 불러오기: 파일 / 폴더 / ZIP (wx 비의존)."""
import atexit
import os
import shutil
import tempfile
import zipfile
from dataclasses import dataclass, field

from PIL import Image

IMAGE_EXTS = {".jpg", ".jpeg", ".png"}
MAX_ZIP_IMAGES = 200
MAX_ZIP_BYTES = 500 * 1024 * 1024


@dataclass
class LoadResult:
    added: list[str] = field(default_factory=list)
    skipped: list[tuple[str, str]] = field(default_factory=list)  # (이름, 이유)


class TempStore:
    """ZIP을 풀어 둘 임시 폴더. 종료 시 삭제한다."""

    def __init__(self):
        self.root: str | None = None
        atexit.register(self.cleanup)

    def new_dir(self) -> str:
        if self.root is None:
            self.root = tempfile.mkdtemp(prefix="receipt_ocr_")
        return tempfile.mkdtemp(dir=self.root)

    def cleanup(self):
        if self.root:
            shutil.rmtree(self.root, ignore_errors=True)
            self.root = None


def norm(path: str) -> str:
    return os.path.normcase(os.path.abspath(path))


def is_image_name(name: str) -> bool:
    return os.path.splitext(name)[1].lower() in IMAGE_EXTS


def is_readable_image(path: str) -> bool:
    try:
        with Image.open(path) as img:
            img.verify()
        return True
    except Exception:
        return False


def _add_image(path: str, res: LoadResult, seen: set[str], label: str | None = None):
    name = label or os.path.basename(path)
    key = norm(path)
    if key in seen:
        res.skipped.append((name, "이미 추가된 파일"))
    elif not is_readable_image(path):
        res.skipped.append((name, "손상되었거나 읽을 수 없는 이미지"))
    else:
        seen.add(key)
        res.added.append(path)


def _extract_zip(zip_path: str, temp: TempStore, res: LoadResult, seen: set[str]):
    zname = os.path.basename(zip_path)
    try:
        zf = zipfile.ZipFile(zip_path)
    except (zipfile.BadZipFile, OSError):
        res.skipped.append((zname, "손상되었거나 열 수 없는 ZIP"))
        return
    with zf:
        members = [m for m in zf.infolist() if not m.is_dir() and is_image_name(m.filename)]
        if len(members) > MAX_ZIP_IMAGES:
            res.skipped.append((zname, f"이미지가 {MAX_ZIP_IMAGES}개를 넘어 중단했어요"))
            return
        if sum(m.file_size for m in members) > MAX_ZIP_BYTES:
            res.skipped.append((zname, "압축을 풀면 500MB를 넘어 중단했어요"))
            return
        dest = os.path.realpath(temp.new_dir())
        written = 0
        for m in members:
            target = os.path.realpath(os.path.join(dest, m.filename))
            if os.path.commonpath([dest, target]) != dest:  # ../ 등 경로 조작 차단
                res.skipped.append((f"{zname}/{m.filename}", "안전하지 않은 경로"))
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            try:
                with zf.open(m) as src, open(target, "wb") as out:
                    while chunk := src.read(1024 * 1024):
                        written += len(chunk)
                        if written > MAX_ZIP_BYTES:  # 헤더 크기를 속인 경우 대비
                            raise OverflowError
                        out.write(chunk)
            except OverflowError:
                res.skipped.append((zname, "압축을 풀면 500MB를 넘어 중단했어요"))
                return
            except (RuntimeError, zipfile.BadZipFile, OSError):
                res.skipped.append((f"{zname}/{m.filename}", "풀 수 없는 파일 (암호 또는 손상)"))
                continue
            _add_image(target, res, seen, label=f"{zname}/{m.filename}")


def load_paths(paths: list[str], existing: list[str], temp: TempStore) -> LoadResult:
    """파일·폴더·ZIP 경로들에서 새로 추가할 이미지 경로를 모은다."""
    res = LoadResult()
    seen = {norm(p) for p in existing}
    for path in paths:
        if os.path.isdir(path):
            for name in sorted(os.listdir(path)):  # 폴더 바로 아래 파일만
                full = os.path.join(path, name)
                if os.path.isfile(full) and is_image_name(name):
                    _add_image(full, res, seen)
        elif path.lower().endswith(".zip"):
            _extract_zip(path, temp, res, seen)
        elif is_image_name(path):
            _add_image(path, res, seen)
        else:
            res.skipped.append((os.path.basename(path), "지원하지 않는 형식"))
    return res
