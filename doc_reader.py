"""Quét thư mục Job, đọc tài liệu và đổi tên hậu tố ``_done``."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

DOC_EXTENSIONS = {".doc", ".docx", ".txt", ".pdf"}
DONE_MARK = "_done"

BACKGROUND = "bg-video.png"
LOGO = "logo.png"
QR_CODE = "qr-code.png"
RUN_LOGO = "logo-run.png"
MUSIC = "bg.mp3"

# Kích thước tối thiểu (rộng, cao) của từng ảnh.
IMAGE_MIN_SIZES = {
    BACKGROUND: (1280, 720),
    LOGO: (105, 35),
    QR_CODE: (250, 250),
    RUN_LOGO: (105, 35),
}

SOFFICE_TIMEOUT = 180


class DocumentError(Exception):
    """Không đọc được tài liệu; nội dung lỗi hiển thị thẳng cho người dùng."""


@dataclass
class FolderScan:
    folder: Path
    documents: list[Path] = field(default_factory=list)
    skipped_done: list[Path] = field(default_factory=list)
    assets: dict[str, str] = field(default_factory=dict)  # tên file -> mô tả khi hợp lệ
    errors: dict[str, str] = field(default_factory=dict)  # tên file -> lỗi

    @property
    def assets_ok(self) -> bool:
        return not self.errors

    @property
    def ready(self) -> bool:
        return self.assets_ok and bool(self.documents)


def natural_key(name: str) -> list:
    """Sắp xếp tự nhiên: bai2 đứng trước bai10."""
    return [(1, int(p)) if p.isdecimal() else (0, p) for p in re.split(r"(\d+)", name.lower()) if p]


def _all_documents(folder: Path) -> list[Path]:
    found = [
        p
        for p in folder.iterdir()
        # "~$" là file khoá tạm do Word tạo ra khi đang mở tài liệu.
        if p.is_file() and p.suffix.lower() in DOC_EXTENSIONS and not p.name.startswith("~$")
    ]
    return sorted(found, key=lambda p: natural_key(p.name))


def is_done(path: Path) -> bool:
    return DONE_MARK in path.stem.lower()


def list_documents(folder: str | Path) -> list[Path]:
    """Các tài liệu cần xử lý: đúng định dạng và tên không chứa ``_done``."""
    return [p for p in _all_documents(Path(folder)) if not is_done(p)]


def check_image(path: Path, min_size: tuple[int, int]) -> tuple[int, int]:
    """Trả về kích thước ảnh, hoặc ném ValueError nếu thiếu/hỏng/quá nhỏ."""
    if not path.is_file():
        raise ValueError(f"Thiếu file {path.name}")
    try:
        with Image.open(path) as image:
            size = image.size
            image.verify()
    except Exception as exc:
        raise ValueError(f"{path.name} không phải ảnh hợp lệ hoặc bị hỏng") from exc
    if size[0] < min_size[0] or size[1] < min_size[1]:
        raise ValueError(
            f"{path.name} là {size[0]}x{size[1]} px, tối thiểu phải là {min_size[0]}x{min_size[1]} px"
        )
    return size


def scan_folder(folder: str | Path) -> FolderScan:
    folder = Path(folder)
    if not folder.is_dir():
        raise NotADirectoryError(f"Thư mục không tồn tại: {folder}")
    scan = FolderScan(folder)
    for path in _all_documents(folder):
        (scan.skipped_done if is_done(path) else scan.documents).append(path)

    for name, min_size in IMAGE_MIN_SIZES.items():
        try:
            width, height = check_image(folder / name, min_size)
            scan.assets[name] = f"{width}x{height} px"
        except ValueError as exc:
            scan.errors[name] = str(exc)

    music = folder / MUSIC
    if not music.is_file():
        scan.errors[MUSIC] = f"Thiếu file {MUSIC}"
    elif music.stat().st_size == 0:
        scan.errors[MUSIC] = f"{MUSIC} rỗng (0 byte)"
    else:
        scan.assets[MUSIC] = f"{music.stat().st_size / 1024 / 1024:.1f} MB"
    return scan


# ---------------------------------------------------------------- đọc tài liệu


def _read_txt(path: Path) -> str:
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1258", errors="replace")  # bảng mã tiếng Việt cũ của Windows


_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_MC_FALLBACK = "{http://schemas.openxmlformats.org/markup-compatibility/2006}Fallback"
# Nội dung đã xoá (track changes), và bản sao text box dành cho Word đời cũ.
_SKIPPED = {_W + "del", _W + "moveFrom", _W + "pPr", _W + "rPr", _MC_FALLBACK}
_BREAKS = {_W + "tab": " ", _W + "br": "\n", _W + "cr": "\n", _W + "noBreakHyphen": "-"}


def _docx_blocks(container):
    """Duyệt XML theo thứ tự: đoạn văn, bảng, text box, content control, chữ thêm bằng track changes."""
    for node in container:
        if node.tag in _SKIPPED:
            continue
        if node.tag == _W + "p":
            parts, boxes = [], []
            _collect_inline(node, parts, boxes)
            text = "".join(parts).strip()
            if text:
                yield text
            for box in boxes:
                yield from _docx_blocks(box)
        elif node.tag == _W + "tr":
            cells = [" ".join(_docx_blocks(cell)) for cell in node.iter(_W + "tc")
                     if next(cell.iterancestors(_W + "tr")) is node]
            if any(cells):
                yield ", ".join(cell for cell in cells if cell)
        else:
            yield from _docx_blocks(node)


def _collect_inline(node, parts: list[str], boxes: list) -> None:
    for child in node:
        if child.tag in _SKIPPED:
            continue
        if child.tag == _W + "t":
            parts.append(child.text or "")
        elif child.tag in _BREAKS:
            parts.append(_BREAKS[child.tag])
        elif child.tag == _W + "txbxContent":
            boxes.append(child)
        else:
            _collect_inline(child, parts, boxes)


def _read_docx(path: Path) -> str:
    from docx import Document

    return "\n".join(_docx_blocks(Document(str(path)).element.body))


def join_wrapped_lines(text: str) -> str:
    """PDF ngắt dòng theo lề trang; nối lại để giọng đọc không ngắt giữa câu."""
    paragraphs: list[str] = []
    fresh = True
    for line in (raw.strip() for raw in text.splitlines()):
        if not line:
            fresh = True
            continue
        if fresh:
            paragraphs.append(line)
        else:
            paragraphs[-1] += " " + line
        fresh = line.endswith((".", "!", "?", ":", ";", "…"))
    return "\n".join(paragraphs)


def _read_pdf(path: Path) -> str:
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    if reader.is_encrypted and not reader.decrypt(""):
        raise DocumentError(f"{path.name}: PDF có mật khẩu, hãy gỡ mật khẩu trước")
    text = join_wrapped_lines("\n".join(page.extract_text() or "" for page in reader.pages))
    if not text.strip():
        raise DocumentError(f"{path.name}: PDF không có lớp văn bản (có thể là bản scan, cần OCR trước)")
    return text


def find_soffice() -> str | None:
    found = shutil.which("soffice")
    if found:
        return found
    candidates = [
        Path(os.environ[var]) / "LibreOffice" / "program" / "soffice.exe"
        for var in ("ProgramFiles", "ProgramFiles(x86)")
        if os.environ.get(var)
    ]
    candidates.append(Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"))
    return next((str(c) for c in candidates if c.is_file()), None)


def _read_doc(path: Path) -> str:
    soffice = find_soffice()
    if not soffice:
        raise DocumentError(
            f"{path.name}: file .doc cũ cần LibreOffice (soffice) để chuyển đổi nhưng máy chưa cài. "
            "Cài LibreOffice, hoặc mở bằng Word và lưu lại thành .docx"
        )
    with tempfile.TemporaryDirectory(prefix="doc2video_", ignore_cleanup_errors=True) as tmp:
        out_dir = Path(tmp) / "out"
        # Hồ sơ riêng cho mỗi lần chạy: các Job song song không tranh khoá của LibreOffice.
        profile = (Path(tmp) / "profile").as_uri()
        command = [
            soffice, f"-env:UserInstallation={profile}", "--headless", "--norestore",
            "--convert-to", "docx", "--outdir", str(out_dir), str(path),
        ]
        try:
            result = subprocess.run(
                command, capture_output=True, timeout=SOFFICE_TIMEOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            raise DocumentError(f"{path.name}: LibreOffice chuyển đổi quá {SOFFICE_TIMEOUT} giây") from exc
        converted = out_dir / (path.stem + ".docx")
        if not converted.is_file():
            detail = result.stderr.decode("utf-8", errors="replace").strip()[-300:]
            raise DocumentError(f"{path.name}: LibreOffice không chuyển đổi được. {detail}".strip())
        return _read_docx(converted)


_READERS = {".txt": _read_txt, ".docx": _read_docx, ".pdf": _read_pdf, ".doc": _read_doc}


def read_document(path: str | Path) -> str:
    """Đọc toàn bộ văn bản của một tài liệu; ném DocumentError nếu lỗi hoặc rỗng."""
    path = Path(path)
    reader = _READERS.get(path.suffix.lower())
    if reader is None:
        raise DocumentError(f"{path.name}: định dạng không hỗ trợ")
    try:
        text = reader(path)
    except DocumentError:
        raise
    except PermissionError as exc:
        raise DocumentError(f"{path.name}: không mở được, file đang bị chương trình khác khoá") from exc
    except Exception as exc:
        raise DocumentError(f"{path.name}: không đọc được ({type(exc).__name__}: {exc})") from exc
    text = unicodedata.normalize("NFC", text).replace("\x00", "").strip()
    if not any(ch.isalnum() for ch in text):
        raise DocumentError(f"{path.name}: tài liệu không có nội dung để đọc")
    return text


# ---------------------------------------------------------------- hậu tố _done


def done_path(path: str | Path) -> Path:
    """bai1.docx -> bai1_done.docx; nếu tên đó đã có thì dùng bai1_2_done.docx, ..."""
    path = Path(path)
    target = path.with_name(f"{path.stem}{DONE_MARK}{path.suffix}")
    number = 2
    while target.exists():
        target = path.with_name(f"{path.stem}_{number}{DONE_MARK}{path.suffix}")
        number += 1
    return target


def mark_done(path: str | Path) -> Path:
    path = Path(path)
    return path.rename(done_path(path))
