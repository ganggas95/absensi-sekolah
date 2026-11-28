"""Download the OpenCV Zoo YuNet detector and SFace recognizer.

The files are small enough to prefetch at Docker build time; running this
script again is a no-op when both files exist with the expected checksum.
Models: YuNet (MIT) and SFace (Apache-2.0).
"""

from __future__ import annotations

import hashlib
import os
import sys
import urllib.request
from pathlib import Path

MODELS = {
    "face_detection_yunet_2023mar.onnx": (
        "https://github.com/opencv/opencv_zoo/raw/main/models/"
        "face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4",
    ),
    "face_recognition_sface_2021dec.onnx": (
        "https://github.com/opencv/opencv_zoo/raw/main/models/"
        "face_recognition_sface/face_recognition_sface_2021dec.onnx",
        "0ba9fbfa01b5270c96627c4ef784da859931e02f04419c829e83484087c34e79",
    ),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    root = Path(os.getenv("FACE_MODEL_ROOT", "/models")) / "sface"
    root.mkdir(parents=True, exist_ok=True)
    for filename, (url, expected) in MODELS.items():
        target = root / filename
        if target.is_file() and sha256(target) == expected:
            print(f"{filename}: sudah tersedia")
            continue
        print(f"{filename}: mengunduh...")
        temporary = target.with_suffix(target.suffix + ".tmp")
        urllib.request.urlretrieve(url, temporary)
        actual = sha256(temporary)
        if actual != expected:
            temporary.unlink(missing_ok=True)
            print(
                f"{filename}: checksum tidak cocok (expected {expected}, got {actual})",
                file=sys.stderr,
            )
            return 1
        temporary.replace(target)
        print(f"{filename}: siap ({target.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
