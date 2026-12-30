"""Quy trình của một Job: quét -> đọc tài liệu -> giọng đọc -> ghép MP4 -> đổi tên _done."""

from __future__ import annotations

import os
import re
import tempfile
import threading
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

import doc_reader as docs
from ffmpeg_utils import check_audio, check_cancel, find_ffmpeg, run_ffmpeg
from layout_compositor import QUALITIES, compose_base, compute_layout, load_rgba, resize_layer
from logo_motion import MOTIONS, MotionPath, build_path
from tts_engine import (
    BYTES_PER_SECOND, SAMPLE_RATE, TTSError, Voice, looks_vietnamese, offline_voices, pick_fallback, synthesize,
)

FPS = 30
MUSIC_RATIO = 0.3  # nhạc nền = 30% âm lượng giọng đọc
PREVIEW_SECONDS = 15
PREVIEW_CHARS = 260
PREVIEW_SAMPLE = "Xin chào, đây là bản xem trước của video. Giọng đọc, nhạc nền và logo sẽ giống như bản xuất."

Log = Callable[[str, str], None]  # (mức: info | ok | warn | error, nội dung)
Progress = Callable[[int], None]


class BuildError(Exception):
    """Lỗi có thông báo rõ ràng cho người dùng."""


@dataclass(frozen=True)
class BuildOptions:
    folder: Path
    voice: Voice
    quality: str = "HD"
    voice_volume: float = 1.0  # 1.0 = 100%
    motion: str = "glide"


@dataclass(frozen=True)
class BuildResult:
    video: Path
    renamed: list[Path]
    warnings: int


# Hai Job cùng build một thư mục sẽ đọc và đổi tên trùng tài liệu của nhau.
_active: set[str] = set()
_active_lock = threading.Lock()


@contextmanager
def _claim(folder: Path):
    key = os.path.normcase(str(folder.resolve()))
    with _active_lock:
        if key in _active:
            raise BuildError("Một Job khác đang build thư mục này, hãy đợi Job đó xong")
        _active.add(key)
    try:
        yield
    finally:
        with _active_lock:
            _active.discard(key)


def output_path(folder: Path) -> Path:
    """<tên thư mục>_<ngày giờ>.mp4, không ghi đè video đã có."""
    name = re.sub(r'[<>:"/\\|?*]', "_", folder.resolve().name) or "video"
    stem = f"{name}_{datetime.now():%Y%m%d_%H%M%S}"
    target, number = folder / f"{stem}.mp4", 2
    while target.exists():
        target, number = folder / f"{stem}_{number}.mp4", number + 1
    return target


def audio_filter(voice_volume: float) -> str:
    return (
        f"[2:a]aresample=48000,aformat=channel_layouts=stereo,volume={voice_volume:.4f}[voice];"
        f"[3:a]aresample=48000,aformat=channel_layouts=stereo,volume={MUSIC_RATIO * voice_volume:.4f}[music];"
        "[voice][music]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
        "alimiter=limit=0.95:level=false[a]"
    )


def video_filter(path: MotionPath) -> str:
    x, y = path.ffmpeg_exprs()
    hold = f"loop=loop=-1:size=1:start=0,setpts=N/{FPS}/TB"
    return (
        f"[0:v]format=yuv420p,{hold}[base];[1:v]format=yuva420p,{hold}[run];"
        f"[base][run]overlay=x='{x}':y='{y}':eval=frame,format=yuv420p[v]"
    )


def render(
    options: BuildOptions, voice_pcm: Path, seconds: float, target: Path, tmp: Path,
    cancel: threading.Event, on_fraction: Callable[[float], None],
) -> None:
    folder = options.folder
    background, logo, qr, run_logo = (
        load_rgba(folder / name) for name in (docs.BACKGROUND, docs.LOGO, docs.QR_CODE, docs.RUN_LOGO)
    )
    layout = compute_layout(QUALITIES[options.quality], logo.size, qr.size, run_logo.size)
    path = build_path(layout, options.motion)
    base_png, run_png = tmp / "base.png", tmp / "run.png"
    compose_base(layout, background, logo, qr).save(base_png)
    resize_layer(run_logo, layout.run_size).save(run_png)
    run_ffmpeg(
        [
            "-framerate", str(FPS), "-i", str(base_png),
            "-framerate", str(FPS), "-i", str(run_png),
            "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", "-i", str(voice_pcm),
            "-stream_loop", "-1", "-i", str(folder / docs.MUSIC),
            "-filter_complex", f"{video_filter(path)};{audio_filter(options.voice_volume)}",
            "-map", "[v]", "-map", "[a]", "-r", str(FPS), "-t", f"{seconds:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-f", "mp4", str(target),
        ],
        cancel,
        lambda done: on_fraction(min(done / seconds, 1.0)),
    )


def _speak(options: BuildOptions, texts, pcm: Path, cancel, log: Log, on_progress) -> float:
    def on_document(index: int, name: str) -> None:
        log("info", f"[{index + 1}/{len(texts)}] Đang tạo giọng đọc: {name}")

    def on_retry(message: str) -> None:
        log("info", message)

    voice = options.voice
    log("info", f"Tổng cộng {sum(len(text) for _, text in texts)} ký tự, giọng: {voice.label}")
    if voice.language != "vi" and any(looks_vietnamese(text) for _, text in texts):
        log("warn", f"Tài liệu là tiếng Việt nhưng giọng '{voice.label}' thì không, có thể đọc sai")
    try:
        return synthesize(texts, voice, pcm, cancel, on_document, on_progress, on_retry)
    except TTSError as exc:
        if voice.engine != "edge":
            raise
        fallback = pick_fallback(voice, offline_voices())
        if fallback is None:
            raise BuildError(
                f"{exc}. Các đoạn đã đọc xong được giữ lại: bấm Build video lần nữa sẽ làm tiếp từ đó. Giọng này có thể đang quá tải: hãy chọn giọng khác hoặc thử lại sau, kiểm tra Internet, "
                "hoặc cài thêm giọng trong Windows (Settings > Time & Language > Speech)"
            ) from exc
        # Đọc lại từ đầu bằng một giọng duy nhất, tránh đổi giọng giữa video.
        log("warn", f"{exc}. Chuyển sang giọng offline: {fallback.label}")
        return synthesize(texts, fallback, pcm, cancel, on_document, on_progress, on_retry)


def _scan(folder: Path, log: Log) -> docs.FolderScan:
    try:
        scan = docs.scan_folder(folder)
    except OSError as exc:
        raise BuildError(str(exc)) from exc
    if scan.errors:
        raise BuildError("Thư mục chưa hợp lệ:\n" + "\n".join(f"  - {e}" for e in scan.errors.values()))
    for path in scan.skipped_done:
        log("info", f"Bỏ qua (đã xử lý): {path.name}")
    return scan


def build_video(
    options: BuildOptions, log: Log, progress: Progress, cancel: threading.Event
) -> BuildResult:
    """Xuất MP4 vào thư mục Job rồi đổi tên tài liệu. Lỗi giữa chừng thì không đổi tên file nào."""
    folder = Path(options.folder)
    warnings = 0

    def counted_log(level: str, message: str) -> None:
        nonlocal warnings
        warnings += level == "warn"
        log(level, message)

    with _claim(folder), tempfile.TemporaryDirectory(prefix="doc2video_", ignore_cleanup_errors=True) as tmp_name:
        tmp = Path(tmp_name)
        progress(0)
        find_ffmpeg()
        scan = _scan(folder, counted_log)
        if not scan.documents:
            raise BuildError("Không có tài liệu mới (.doc, .docx, .txt, .pdf không chứa _done)")
        check_audio(folder / docs.MUSIC, cancel)

        texts, failures = [], []
        for number, path in enumerate(scan.documents, 1):
            check_cancel(cancel)
            counted_log("info", f"[{number}/{len(scan.documents)}] Đang đọc tài liệu: {path.name}")
            try:
                texts.append((path.name, docs.read_document(path)))
            except docs.DocumentError as exc:
                failures.append(str(exc))
            progress(5 * number // len(scan.documents))
        if failures:
            raise BuildError("Có tài liệu không đọc được:\n" + "\n".join(f"  - {f}" for f in failures))

        pcm = tmp / "voice.pcm"
        seconds = _speak(options, texts, pcm, cancel, counted_log, lambda f: progress(5 + int(45 * f)))

        width, height = QUALITIES[options.quality]
        counted_log("info", f"Đang ghép video {width}x{height}, dài {int(seconds) // 60}:{int(seconds) % 60:02d}, "
                            f"logo: {MOTIONS[options.motion]}")
        # Ghi file tạm rồi mới đổi tên: build lỗi hoặc bị dừng không để lại video hỏng.
        partial = folder / f"~{uuid.uuid4().hex}.part"
        try:
            render(options, pcm, seconds, partial, tmp, cancel, lambda f: progress(50 + int(49 * f)))
            check_cancel(cancel)
            target = output_path(folder)
            partial.rename(target)
        finally:
            partial.unlink(missing_ok=True)

        renamed = []
        for path in scan.documents:
            try:
                renamed.append(docs.mark_done(path))
                counted_log("info", f"Đổi tên: {path.name} -> {renamed[-1].name}")
            except OSError as exc:
                counted_log("warn", f"Không đổi tên được {path.name} (có thể đang mở): {exc.strerror}. "
                                    "Hãy tự thêm _done để lần sau không build lại")
        progress(100)
        return BuildResult(target, renamed, warnings)


def _preview_text(scan: docs.FolderScan, log: Log) -> str:
    if not scan.documents:
        log("warn", "Chưa có tài liệu mới, xem trước bằng câu mẫu")
        return PREVIEW_SAMPLE
    text = docs.read_document(scan.documents[0])
    if len(text) <= PREVIEW_CHARS:
        return text
    log("info", f"Bản xem trước chỉ đọc đoạn đầu (tối đa {PREVIEW_SECONDS} giây). "
                f"Build video sẽ đọc toàn bộ {len(text)} ký tự")
    return text[:PREVIEW_CHARS].rsplit(None, 1)[0]


def build_preview(
    options: BuildOptions, target: Path, log: Log, progress: Progress, cancel: threading.Event
) -> Path:
    """Dựng đoạn ngắn bằng đúng quy trình xuất video, ghi vào ``target``; không đụng tới tài liệu."""
    folder = Path(options.folder)
    with tempfile.TemporaryDirectory(prefix="doc2video_", ignore_cleanup_errors=True) as tmp_name:
        tmp = Path(tmp_name)
        progress(0)
        find_ffmpeg()
        scan = _scan(folder, log)
        check_audio(folder / docs.MUSIC, cancel)
        try:
            text = _preview_text(scan, log)
        except docs.DocumentError as exc:
            raise BuildError(str(exc)) from exc
        pcm = tmp / "voice.pcm"
        seconds = _speak(options, [("bản xem trước", text)], pcm, cancel, log, lambda f: progress(int(50 * f)))
        seconds = min(seconds, PREVIEW_SECONDS)
        with open(pcm, "r+b") as stream:
            stream.truncate(int(seconds * BYTES_PER_SECOND) // 2 * 2)
        render(options, pcm, seconds, target, tmp, cancel, lambda f: progress(50 + int(49 * f)))
        progress(100)
        return target
