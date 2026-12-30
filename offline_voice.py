"""Các giọng tiếng Việt chạy hoàn toàn trên máy (Piper). Tải về: python offline_voice.py

Tải một lần khoảng 113 MB vào thư mục ``voices/``; sau đó không cần Internet.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.request
import uuid
import zipfile
from pathlib import Path

from ffmpeg_utils import NO_WINDOW, Cancelled, check_cancel

VOICE_DIR = Path(__file__).resolve().parent / "voices"

_PIPER_URL = "https://github.com/rhasspy/piper/releases/download/2023.11.14-2/piper_windows_amd64.zip"
# Ghim v1.0.0: mô hình mới hơn cần Piper 1.5 trở lên, làm piper.exe này bị sập.
_MODEL_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/v1.0.0/vi/vi_VN/"
MODELS = {  # tên mô hình -> đường dẫn trong kho giọng
    "vais1000": "vais1000/medium/vi_VN-vais1000-medium.onnx",  # CC BY 4.0
    "vivos": "vivos/x_low/vi_VN-vivos-x_low.onnx",  # CC BY-NC-SA 4.0: không dùng thương mại
}
_SHA256 = {
    "piper.zip": "f3c58906402b24f3a96d92145f58acba6d86c9b5db896d207f78dc80811efcea",
    "vi_VN-vais1000-medium.onnx": "ec7c89e2c85f4d1edc24b6120c18aaf1bda614f06b511567eb9c7c0de15e2dab",
    "vi_VN-vais1000-medium.onnx.json": "fafb9da1354ed4b77c31af228ed41fb41cd825c14cffa105454b25e6ae751ee0",
    "vi_VN-vivos-x_low.onnx": "6ab13374eb0862021a545befe7727aef59e16117f1c075aa9e0362237ecc98ae",
    "vi_VN-vivos-x_low.onnx.json": "9dc373d69b0e4f39d864cb8ac9fe42cee49817a0f02d831e57a9ce6e944e234a",
}


def _files(model: str) -> list[str]:
    name = MODELS[model].rsplit("/", 1)[1]
    return [name + ".json", name]


def is_installed(model: str, folder: Path = VOICE_DIR) -> bool:
    return all((folder / name).is_file() for name in ("piper/piper.exe", *_files(model)))


def _download(url: str, target: Path) -> None:
    print(f"Đang tải {target.name}...", flush=True)
    request = urllib.request.Request(url, headers={"User-Agent": "python"})
    digest = hashlib.sha256()
    with urllib.request.urlopen(request, timeout=60) as response, open(target, "wb") as output:
        while block := response.read(1 << 20):
            digest.update(block)
            output.write(block)
    if digest.hexdigest() != _SHA256[target.name]:
        raise RuntimeError(f"{target.name} tải về không đúng mã kiểm tra, đã huỷ")


def install(folder: Path = VOICE_DIR) -> None:
    """Tải những phần còn thiếu vào thư mục tạm, kiểm tra SHA-256 rồi mới đưa vào chỗ dùng."""
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="download_", dir=folder) as name:
        tmp = Path(name)
        if not (folder / "piper" / "piper.exe").is_file():
            _download(_PIPER_URL, tmp / "piper.zip")
            with zipfile.ZipFile(tmp / "piper.zip") as archive:
                archive.extractall(tmp)
            shutil.rmtree(folder / "piper", ignore_errors=True)
            (tmp / "piper").rename(folder / "piper")
        for model, path in MODELS.items():
            for file in _files(model):
                if not (folder / file).is_file():
                    _download(_MODEL_URL + path.rsplit("/", 1)[0] + "/" + file, tmp / file)
                    (tmp / file).replace(folder / file)


def speak(
    text: str, target: Path, cancel: threading.Event, model: str = "vais1000", speaker: int = 0,
    slowness: float = 1.0, folder: Path = VOICE_DIR,
) -> None:
    """Ghi file WAV. ``slowness`` lớn hơn 1 là đọc chậm lại."""
    check_cancel(cancel)
    if not is_installed(model, folder):
        raise RuntimeError("chưa tải bộ giọng, hãy đóng ứng dụng và mở lại bằng run.cmd khi có Internet")
    # piper.exe không đọc được đường dẫn có dấu nên ghi tạm vào thư mục giọng bằng đường dẫn tương đối.
    # Không lấy âm thanh qua stdout: trên Windows nó chèn thêm byte CR và làm hỏng file WAV.
    output = f"speech_{uuid.uuid4().hex}.wav"
    command = [str(folder / "piper" / "piper.exe"), "--model", _files(model)[1], "--espeak_data",
               "piper/espeak-ng-data", "--speaker", str(speaker), "--length_scale", f"{slowness:.3f}",
               "--output_file", output, "--quiet"]
    # Piper coi mỗi dòng là một file riêng, nên gộp cả khúc thành một dòng.
    line = (" ".join(text.split()) + "\n").encode("utf-8")
    with tempfile.TemporaryFile() as source, tempfile.TemporaryFile() as errors:
        source.write(line)
        source.seek(0)
        process = subprocess.Popen(
            command, cwd=folder, stdin=source, stdout=subprocess.DEVNULL, stderr=errors,
            creationflags=NO_WINDOW,
        )
        try:
            while True:
                try:
                    code = process.wait(0.2)
                    break
                except subprocess.TimeoutExpired:
                    if cancel.is_set():
                        raise Cancelled() from None
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            if process.returncode == 0 and (folder / output).is_file():
                shutil.move(folder / output, target)
            (folder / output).unlink(missing_ok=True)
        errors.seek(0)
        detail = errors.read().decode("utf-8", errors="replace").strip()[-300:]
    if code != 0 or not target.is_file() or target.stat().st_size <= 44:  # 44 byte là phần đầu của WAV rỗng
        raise RuntimeError(f"piper lỗi (mã {code}) {detail}".strip())


if __name__ == "__main__":
    if sys.platform != "win32":
        sys.exit("Các giọng offline này hiện chỉ hỗ trợ Windows")
    if not all(is_installed(model) for model in MODELS):
        try:
            install()
        except (OSError, RuntimeError, zipfile.BadZipFile) as exc:
            sys.exit(f"Không tải được giọng offline: {exc}")
        print("Đã cài giọng offline")
