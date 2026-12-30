"""Chuyển văn bản thành giọng đọc: Piper (offline), edge-tts (online) và giọng cài trong Windows."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import offline_voice
from ffmpeg_utils import NO_WINDOW, Cancelled, check_cancel, run_ffmpeg

SAMPLE_RATE = 24000  # PCM 16-bit mono
BYTES_PER_SECOND = SAMPLE_RATE * 2
CHUNK_CHARS = 500  # khúc ngắn: kết nối đứt thì chỉ phải đọc lại ít
PARALLEL_CHUNKS = 2
EDGE_ATTEMPTS = 20  # máy chủ chập chờn: kiên trì khoảng 5-10 phút cho mỗi khúc
EDGE_OFFLINE_ATTEMPTS = 6  # không kết nối được tới máy chủ (mất mạng): báo lỗi sớm hơn
EDGE_MAX_WAIT = 15  # giây nghỉ tối đa giữa hai lần thử
CACHE_DAYS = 7  # khúc đã đọc của lần build hỏng được giữ lại tối đa ngần này ngày
MIN_SPOKEN = 0.97  # tỷ lệ chữ tối thiểu máy chủ phải xác nhận đã đọc
EDGE_IDLE_SECONDS = 20  # không nhận thêm dữ liệu trong ngần này giây thì coi như kết nối treo


class TTSError(Exception):
    pass


@dataclass(frozen=True)
class Voice:
    id: str  # tên mô hình Piper, tên giọng edge-tts, hoặc đường dẫn token SAPI
    label: str
    gender: str  # "Nam" | "Nữ" | "Em bé"
    language: str  # "vi" | "en" | ...
    engine: str = "edge"  # "piper" | "edge" | "sapi"
    pitch: str = "+0Hz"
    rate: str = "+0%"
    # Chỉ dùng cho Piper:
    speaker: int = 0
    slowness: float = 1.1  # lớn hơn 1 là đọc chậm lại
    tone: float = 1.0  # hệ số cao độ: nhỏ hơn 1 là trầm hơn, lớn hơn 1 là cao hơn


_VIET = "Tiếng Việt, offline"
_VIET_NC = "Tiếng Việt, offline, phi thương mại"
PIPER_VOICES = [
    # Một người đọc (nữ), các kiểu còn lại tạo ra bằng cách đổi cao độ và tốc độ.
    Voice("vais1000", f"Nữ - Chuẩn ({_VIET})", "Nữ", "vi", "piper"),
    Voice("vais1000", f"Nữ - Trầm ấm, chậm rãi ({_VIET})", "Nữ", "vi", "piper", tone=0.92, slowness=1.2),
    Voice("vais1000", f"Nữ - Trẻ trung, nhanh ({_VIET})", "Nữ", "vi", "piper", tone=1.08, slowness=1.0),
    Voice("vais1000", f"Nam - Trầm ({_VIET})", "Nam", "vi", "piper", tone=0.72),
    Voice("vais1000", f"Em bé ({_VIET})", "Em bé", "vi", "piper", tone=1.28),
    # Người đọc thật khác nhau; giấy phép CC BY-NC-SA 4.0 không cho dùng thương mại.
    Voice("vivos", f"Nam - Minh Quân ({_VIET_NC})", "Nam", "vi", "piper", speaker=25),
    Voice("vivos", f"Nam - Đức Anh ({_VIET_NC})", "Nam", "vi", "piper", speaker=45),
    Voice("vivos", f"Nữ - Thu Hà ({_VIET_NC})", "Nữ", "vi", "piper", speaker=32),
    Voice("vivos", f"Nữ - Ngọc Lan ({_VIET_NC})", "Nữ", "vi", "piper", speaker=59),
]
DEFAULT_VOICE = PIPER_VOICES[0]

EDGE_VOICES = [
    Voice("en-US-JennyNeural", "Nữ - Jenny (English US)", "Nữ", "en"),
    Voice("en-US-AriaNeural", "Nữ - Aria (English US)", "Nữ", "en"),
    Voice("en-US-GuyNeural", "Nam - Guy (English US)", "Nam", "en"),
    Voice("en-US-ChristopherNeural", "Nam - Christopher (English US)", "Nam", "en"),
    Voice("en-US-AnaNeural", "Em bé - Ana (English US)", "Em bé", "en"),
]

_SAPI_KEYS = (r"SOFTWARE\Microsoft\Speech_OneCore\Voices", r"SOFTWARE\Microsoft\Speech\Voices")
_LANGUAGES = {0x2A: "vi", 0x09: "en"}


def offline_voices() -> list[Voice]:
    """Các giọng dùng được ngay khi không có mạng."""
    return [v for v in PIPER_VOICES if offline_voice.is_installed(v.id)] + _windows_voices()


def _windows_voices() -> list[Voice]:
    """Các giọng đã cài trong Windows (SAPI và OneCore)."""
    if sys.platform != "win32":
        return []
    import winreg

    voices: list[Voice] = []
    seen: set[str] = set()
    for category in _SAPI_KEYS:
        try:
            root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, category + r"\Tokens")
        except OSError:
            continue
        with root:
            for index in range(winreg.QueryInfoKey(root)[0]):
                token = winreg.EnumKey(root, index)
                try:
                    with winreg.OpenKey(root, token + r"\Attributes") as attributes:
                        def value(name: str) -> str:
                            return str(winreg.QueryValueEx(attributes, name)[0])

                        name = value("Name").replace(" Desktop", "")
                        code = int(value("Language").split(";")[0], 16)
                        gender = "Nam" if value("Gender").lower() == "male" else "Nữ"
                except (OSError, ValueError):
                    continue
                if name in seen:
                    continue
                seen.add(name)
                language = _LANGUAGES.get(code & 0x3FF, f"{code:04x}")
                voices.append(Voice(
                    rf"HKEY_LOCAL_MACHINE\{category}\Tokens\{token}",
                    f"{gender} - {name} (offline, {language})", gender, language, engine="sapi",
                ))
    return voices


def available_voices() -> list[Voice]:
    return PIPER_VOICES + EDGE_VOICES + _windows_voices()


def pick_fallback(voice: Voice, installed: list[Voice]) -> Voice | None:
    """Giọng offline cùng ngôn ngữ, ưu tiên cùng giới tính. Không bao giờ trả về khác ngôn ngữ."""
    same = [v for v in installed if v.language == voice.language]
    wanted = "Nam" if voice.gender == "Nam" else "Nữ"
    return next((v for v in same if v.gender == wanted), same[0] if same else None)


def looks_vietnamese(text: str) -> bool:
    sample = text[:4000].lower()
    marks = len(re.findall(r"[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủứừửữựỳỵỷỹ]", sample))
    return marks >= 3 and marks > len(sample) * 0.02


def split_text(text: str, limit: int = CHUNK_CHARS) -> list[str]:
    """Chia theo đoạn/câu thành các khúc không quá ``limit`` ký tự; bỏ khúc không có chữ."""
    pieces: list[str] = []
    for paragraph in text.splitlines():
        for sentence in re.split(r"(?<=[.!?…;:])\s+", paragraph.strip()):
            while len(sentence) > limit:
                cut = sentence.rfind(" ", 1, limit)
                cut = cut if cut > 0 else limit
                pieces.append(sentence[:cut])
                sentence = sentence[cut:].strip()
            if sentence:
                pieces.append(sentence)
        if pieces and not pieces[-1].endswith("\n"):
            pieces[-1] += "\n"

    chunks: list[str] = []
    current = ""
    for piece in pieces:
        if current and len(current) + len(piece) + 1 > limit:
            chunks.append(current)
            current = ""
        current += piece if piece.endswith("\n") else piece + " "
    chunks.append(current)
    return [c.strip() for c in chunks if any(ch.isalnum() for ch in c)]


# -------------------------------------------------------------- tổng hợp giọng


class _LinkedCancel(threading.Event):
    """Bật khi người dùng dừng Job, hoặc khi một khúc hỏng hẳn và các khúc còn lại nên dừng theo."""

    def __init__(self, parent: threading.Event):
        super().__init__()
        self._parent = parent

    def is_set(self) -> bool:
        return super().is_set() or self._parent.is_set()

    def wait(self, timeout: float) -> bool:
        end = time.monotonic() + timeout
        while not self.is_set() and time.monotonic() < end:
            super().wait(0.2)
        return self.is_set()


def _check_complete(text: str, spoken: str) -> None:
    """Máy chủ có thể ngắt giữa chừng mà không báo lỗi: so số chữ đã đọc với văn bản gốc."""
    expected = sum(ch.isalnum() for ch in text)
    actual = sum(ch.isalnum() for ch in html.unescape(spoken))
    if spoken and actual < expected * MIN_SPOKEN:
        raise TTSError(f"âm thanh bị thiếu, mới đọc {actual}/{expected} chữ cái")


async def _edge_stream(text: str, voice: Voice, target: Path, cancel: threading.Event) -> None:
    """Tải âm thanh; bỏ cuộc khi kết nối treo và dừng ngay khi người dùng huỷ."""
    import edge_tts

    last_data = time.monotonic()
    spoken: list[str] = []

    async def download() -> None:
        nonlocal last_data
        speech = edge_tts.Communicate(text, voice.id, rate=voice.rate, pitch=voice.pitch)
        with open(target, "wb") as output:
            async for message in speech.stream():
                last_data = time.monotonic()
                if message["type"] == "audio":
                    output.write(message["data"])
                else:  # SentenceBoundary: câu vừa đọc xong
                    spoken.append(message.get("text", ""))

    task = asyncio.ensure_future(download())
    try:
        while not task.done():
            await asyncio.wait({task}, timeout=0.25)
            check_cancel(cancel)
            if not task.done() and time.monotonic() - last_data > EDGE_IDLE_SECONDS:
                raise TTSError(f"máy chủ không phản hồi trong {EDGE_IDLE_SECONDS} giây")
        task.result()
        _check_complete(text, "".join(spoken))
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


def _short(error: Exception) -> str:
    if isinstance(error, TTSError):
        return str(error)
    if type(error).__name__ in ("ConnectionClosedBeforeAudio", "NoAudioReceived"):
        return "máy chủ ngắt kết nối khi chưa gửi âm thanh"
    return f"{type(error).__name__}: {str(error)[:150]}"


def _edge_to_file(
    text: str, voice: Voice, target: Path, cancel: threading.Event, on_retry: Callable[[str], None]
) -> None:
    from aiohttp import ClientConnectorError

    attempt, limit = 0, EDGE_ATTEMPTS
    while True:
        attempt += 1
        check_cancel(cancel)
        try:
            asyncio.run(_edge_stream(text, voice, target, cancel))
            if target.stat().st_size > 0:
                return
            error: Exception = TTSError("không nhận được âm thanh")
        except Cancelled:
            raise
        except Exception as exc:
            error = exc
        limit = min(EDGE_ATTEMPTS, EDGE_OFFLINE_ATTEMPTS) if isinstance(error, ClientConnectorError) else EDGE_ATTEMPTS
        if attempt >= limit:
            raise TTSError(f"edge-tts lỗi sau {attempt} lần thử ({_short(error)})")
        on_retry(f"edge-tts: {_short(error)}, thử lại lần {attempt + 1}/{limit}")
        if cancel.wait(min(2.0 ** attempt, EDGE_MAX_WAIT)):
            raise Cancelled()


# Tham số đi qua biến môi trường nên nội dung tài liệu không bao giờ thành mã lệnh.
_SAPI_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$text = [IO.File]::ReadAllText($env:D2V_TEXT, [Text.Encoding]::UTF8)
$token = New-Object -ComObject SAPI.SpObjectToken
$token.SetId($env:D2V_TOKEN)
$stream = New-Object -ComObject SAPI.SpFileStream
$stream.Format.Type = 22
$stream.Open($env:D2V_WAV, 3, $false)
$voice = New-Object -ComObject SAPI.SpVoice
$voice.Voice = $token
$voice.AllowAudioOutputFormatChangesOnNextSet = $false
$voice.AudioOutputStream = $stream
[void]$voice.Speak($text, 16)
$stream.Close()
"""


def _sapi_to_file(
    text: str, voice: Voice, target: Path, cancel: threading.Event, on_retry: Callable[[str], None]
) -> None:
    check_cancel(cancel)
    text_file = target.with_suffix(".txt")
    text_file.write_text(text, encoding="utf-8")
    env = dict(os.environ, D2V_TEXT=str(text_file), D2V_TOKEN=voice.id, D2V_WAV=str(target))
    encoded = base64.b64encode(_SAPI_SCRIPT.encode("utf-16-le")).decode("ascii")
    result = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
        env=env, capture_output=True, timeout=300, creationflags=NO_WINDOW,
    )
    if result.returncode != 0 or not target.is_file():
        detail = result.stderr.decode("utf-8", errors="replace").strip()[-300:]
        raise TTSError(f"Giọng offline '{voice.label}' lỗi: {detail}")


def _piper_to_file(
    text: str, voice: Voice, target: Path, cancel: threading.Event, on_retry: Callable[[str], None]
) -> None:
    try:
        offline_voice.speak(text, target, cancel, voice.id, voice.speaker, voice.slowness * voice.tone)
    except (OSError, RuntimeError) as exc:
        raise TTSError(f"Giọng offline lỗi: {exc}") from exc


def cache_folder() -> Path:
    return Path(tempfile.gettempdir()) / "doc2video_cache"


def _cache_file(text: str, voice: Voice) -> Path:
    key = f"{voice!r}\0{text}"
    return cache_folder() / (hashlib.sha256(key.encode("utf-8")).hexdigest() + ".pcm")


def _load_cached(cached: Path, target: Path) -> bool:
    try:
        shutil.copyfile(cached, target)
        return True
    except OSError:
        return False


def _save_cached(pcm: Path, cached: Path) -> None:
    """Bộ nhớ đệm chỉ để tiết kiệm thời gian: ghi không được thì bỏ qua."""
    partial = cached.with_suffix(f".{os.getpid()}_{threading.get_ident()}.tmp")
    try:
        cached.parent.mkdir(exist_ok=True)
        shutil.copyfile(pcm, partial)
        partial.replace(cached)
    except OSError:
        partial.unlink(missing_ok=True)


def _clean_cache(finished: list[Path]) -> None:
    """Xoá các khúc của lần đọc vừa thành công và các khúc đã quá hạn."""
    oldest = time.time() - CACHE_DAYS * 86400
    for path in {*finished, *cache_folder().glob("*")}:
        try:
            if path in finished or path.stat().st_mtime < oldest:
                path.unlink()
        except OSError:
            pass


def _chunk_to_pcm(
    text: str, voice: Voice, folder: Path, name: str, cancel: threading.Event, on_retry: Callable[[str], None]
) -> Path:
    audio = folder / f"{name}.{'mp3' if voice.engine == 'edge' else 'wav'}"
    pcm = folder / f"{name}.pcm"
    cached = _cache_file(text, voice)
    if _load_cached(cached, pcm):
        return pcm
    speak = {"edge": _edge_to_file, "piper": _piper_to_file, "sapi": _sapi_to_file}[voice.engine]
    speak(text, voice, audio, cancel, on_retry)
    # Đổi cao độ kéo theo tốc độ; phần tốc độ đã được bù trước bằng ``slowness * tone`` khi đọc.
    shift = ["-af", f"aresample=48000,asetrate={round(48000 * voice.tone)}"] if voice.tone != 1.0 else []
    run_ffmpeg(["-i", str(audio), *shift, "-f", "s16le", "-ar", str(SAMPLE_RATE), "-ac", "1", str(pcm)], cancel)
    audio.unlink()
    _save_cached(pcm, cached)
    return pcm


def synthesize(
    documents: list[tuple[str, str]],
    voice: Voice,
    target: Path,
    cancel: threading.Event,
    on_document: Callable[[int, str], None] = lambda index, name: None,
    on_progress: Callable[[float], None] = lambda fraction: None,
    on_retry: Callable[[str], None] = lambda message: None,
    gap_seconds: float = 0.8,
) -> float:
    """Đọc lần lượt các (tên, văn bản) vào một file PCM liền mạch; trả về thời lượng (giây)."""
    jobs = [(index, chunk) for index, (_, text) in enumerate(documents) for chunk in split_text(text)]
    if not jobs:
        raise TTSError("Không có nội dung để đọc")
    total = sum(len(chunk) for _, chunk in jobs)
    stop = _LinkedCancel(cancel)
    silence = b"\0\0" * int(SAMPLE_RATE * gap_seconds)
    spoken = 0
    current = -1

    with tempfile.TemporaryDirectory(prefix="doc2video_tts_") as tmp, \
            ThreadPoolExecutor(PARALLEL_CHUNKS) as pool, open(target, "wb") as output:
        futures = [
            pool.submit(_chunk_to_pcm, chunk, voice, Path(tmp), f"{number:05d}", stop, on_retry)
            for number, (_, chunk) in enumerate(jobs)
        ]
        try:
            for (index, chunk), future in zip(jobs, futures):
                if index != current:
                    if current >= 0:
                        output.write(silence)
                    current = index
                    on_document(index, documents[index][0])
                pcm = future.result()
                output.write(pcm.read_bytes())
                pcm.unlink()
                spoken += len(chunk)
                on_progress(spoken / total)
                check_cancel(cancel)
        except BaseException:
            stop.set()
            pool.shutdown(wait=True, cancel_futures=True)
            raise
        output.write(silence)
    _clean_cache([_cache_file(chunk, voice) for _, chunk in jobs])
    return target.stat().st_size / BYTES_PER_SECOND
