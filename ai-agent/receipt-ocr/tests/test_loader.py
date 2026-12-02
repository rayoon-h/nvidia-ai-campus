import os
import zipfile

import pytest
from PIL import Image

from app import loader
from app.loader import TempStore, load_paths


def make_img(path):
    Image.new("RGB", (10, 10), "white").save(path)
    return str(path)


@pytest.fixture
def temp():
    t = TempStore()
    yield t
    t.cleanup()


def test_image_file_and_duplicate(tmp_path, temp):
    p = make_img(tmp_path / "a.jpg")
    res = load_paths([p], [], temp)
    assert res.added == [p]
    res2 = load_paths([p], [p], temp)
    assert not res2.added and "이미 추가" in res2.skipped[0][1]


def test_unsupported_and_corrupt(tmp_path, temp):
    txt = tmp_path / "a.txt"; txt.write_text("x")
    bad = tmp_path / "b.png"; bad.write_bytes(b"not an image")
    res = load_paths([str(txt), str(bad)], [], temp)
    assert not res.added and len(res.skipped) == 2


def test_folder_only_images(tmp_path, temp):
    make_img(tmp_path / "a.png"); (tmp_path / "n.txt").write_text("x")
    res = load_paths([str(tmp_path)], [], temp)
    assert len(res.added) == 1 and not res.skipped


def test_zip_extracts_and_blocks_traversal(tmp_path, temp):
    img = make_img(tmp_path / "i.jpg")
    z = tmp_path / "r.zip"
    with zipfile.ZipFile(z, "w") as zf:
        zf.write(img, "ok.jpg")
        zf.write(img, "../evil.jpg")
        zf.writestr("note.txt", "x")
    res = load_paths([str(z)], [], temp)
    assert len(res.added) == 1 and res.added[0].startswith(temp.root)
    assert any("안전하지 않은" in why for _, why in res.skipped)
    assert not (tmp_path.parent / "evil.jpg").exists()


def test_zip_limits(tmp_path, temp, monkeypatch):
    img = make_img(tmp_path / "i.jpg")
    z = tmp_path / "r.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for n in range(3):
            zf.write(img, f"{n}.jpg")
    monkeypatch.setattr(loader, "MAX_ZIP_IMAGES", 2)
    res = load_paths([str(z)], [], temp)
    assert not res.added and "중단" in res.skipped[0][1]


def test_bad_zip_and_cleanup(tmp_path, temp):
    z = tmp_path / "bad.zip"; z.write_bytes(b"junk")
    assert load_paths([str(z)], [], temp).skipped
    temp.new_dir(); root = temp.root
    temp.cleanup()
    assert not os.path.exists(root)
