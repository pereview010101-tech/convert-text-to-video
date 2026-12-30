"""Tìm và gọi FFmpeg, có hỗ trợ huỷ giữa chừng."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import threading
from functools import lru_cache
from pathlib import Path
from typing import Callable

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class Cancelled(Exception):
    """Người dùng đã dừng Job."""


class FFmpegError(Exception):
    pass


def check_cancel(cancel: threading.Event) -> None:
    if cancel.is_set():
        raise Cancelled()


@lru_cache(maxsize=1)
def find_ffmpeg() -> str:
    """FFmpeg trong PATH, nếu không có thì dùng bản đi kèm gói imageio-ffmpeg."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise FFmpegError(
            "Không tìm thấy FFmpeg. Chạy: pip install imageio-ffmpeg, hoặc: winget install Gyan.FFmpeg"
        ) from exc


def run_ffmpeg(
    args: list[str],
    cancel: threading.Event,
    on_seconds: Callable[[float], None] | None = None,
) -> None:
    """Chạy FFmpeg; ``on_seconds`` nhận số giây video đã xuất."""
    check_cancel(cancel)
    command = [find_ffmpeg(), "-hide_banner", "-nostdin", "-nostats", "-loglevel", "error", "-y",
               "-progress", "pipe:1", *args]
    # stderr ghi ra file tạm để không bao giờ nghẽn pipe.
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(
            command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors,
            text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
        )
        try:
            for line in process.stdout:
                check_cancel(cancel)
                key, _, value = line.strip().partition("=")
                if key == "out_time_us" and value.isdigit() and on_seconds:
                    on_seconds(int(value) / 1_000_000)
            code = process.wait()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
            process.stdout.close()
        if code != 0:
            errors.seek(0)
            detail = errors.read().decode("utf-8", errors="replace").strip()[-600:]
            raise FFmpegError(f"FFmpeg lỗi (mã {code}): {detail}")


def check_audio(path: Path, cancel: threading.Event) -> None:
    """Giải mã thử 1 giây đầu để phát hiện file nhạc hỏng trước khi build."""
    try:
        run_ffmpeg(["-xerror", "-t", "1", "-i", str(path), "-map", "0:a:0", "-f", "null", "-"], cancel)
    except FFmpegError as exc:
        raise FFmpegError(f"{path.name} không phải file âm thanh hợp lệ") from exc
