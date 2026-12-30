"""Giao diện một Job: cột trái cấu hình, cột phải nhật ký và tiến độ."""

from __future__ import annotations

import html
import os
import shutil
import tempfile
import threading
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QFrame, QHBoxLayout, QLabel, QLineEdit, QMessageBox,
    QProgressBar, QPushButton, QSizePolicy, QSlider, QSpinBox, QTextEdit, QVBoxLayout, QWidget,
)

import doc_reader as docs
from ffmpeg_utils import Cancelled, FFmpegError
from layout_compositor import DEFAULT_QUALITY, QUALITIES
from logo_motion import DEFAULT_MOTION, MOTIONS
from tts_engine import DEFAULT_VOICE, TTSError, available_voices
from video_builder import BuildError, BuildOptions, build_preview, build_video

try:
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PySide6.QtMultimediaWidgets import QVideoWidget
except ImportError:  # chỉ cài PySide6-Essentials: mở bằng trình phát mặc định
    QMediaPlayer = None

COLORS = {"info": "#334155", "ok": "#15803d", "warn": "#b45309", "error": "#b91c1c"}


class ComboBox(QComboBox):
    """Không đổi giá trị khi người dùng chỉ đang cuộn trang."""

    def wheelEvent(self, event):
        event.ignore()


class Slider(QSlider):
    def wheelEvent(self, event):
        event.ignore()


class PreviewDialog(QDialog):
    def __init__(self, video: Path, title: str, parent: QWidget):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(title)
        self.resize(960, 600)
        screen = QVideoWidget()
        replay = QPushButton("Phát lại")
        layout = QVBoxLayout(self)
        layout.addWidget(screen, 1)
        layout.addWidget(replay, 0, Qt.AlignmentFlag.AlignCenter)
        self._audio = QAudioOutput(self)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)
        self._player.setVideoOutput(screen)
        self._player.setSource(QUrl.fromLocalFile(str(video)))
        replay.clicked.connect(self._replay)
        self.finished.connect(lambda _: self._release())
        self._player.play()

    def _replay(self):
        self._player.setPosition(0)
        self._player.play()

    def _release(self):
        self._player.stop()
        self._player.setSource(QUrl())  # nhả file để lần xem trước sau ghi được


class WorkerSignals(QObject):
    log = Signal(str, str)
    progress = Signal(int)
    finished = Signal(str, object)  # (ok | cancelled | error, kết quả)


class JobWidget(QFrame):
    remove_requested = Signal(object)

    def __init__(self, number: int, parent: QWidget | None = None):
        super().__init__(parent)
        self.number = number
        self.setObjectName("job")
        self._thread: threading.Thread | None = None
        self._cancel = threading.Event()
        self._mode = ""
        self._preview_dir: Path | None = None
        self._preview_count = 0
        self._signals = WorkerSignals(self)
        self._signals.log.connect(self.append_log)
        self._signals.progress.connect(self._on_progress)
        self._signals.finished.connect(self._on_finished)

        # Thư mục thay đổi thì quét lại, gộp nhiều sự kiện liên tiếp thành một lần quét.
        self._watcher = QFileSystemWatcher(self)
        self._rescan = QTimer(self, singleShot=True, interval=400)
        self._watcher.directoryChanged.connect(lambda _: self._rescan.start())
        self._rescan.timeout.connect(self.refresh_scan)

        self._build_ui()
        self.refresh_scan()

    # ------------------------------------------------------------- giao diện

    def _build_ui(self):
        title = QLabel(f"Job {self.number}")
        title.setObjectName("jobTitle")
        self.remove_button = QPushButton("Xoá job")
        self.remove_button.setObjectName("danger")
        self.remove_button.clicked.connect(lambda: self.remove_requested.emit(self))
        header = QHBoxLayout()
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.remove_button)

        columns = QHBoxLayout()
        columns.setSpacing(16)
        # Bỏ qua bề rộng gợi ý của nội dung để hai cột luôn bằng nhau ở mọi Job.
        for column, minimum in ((self._build_left(), 480), (self._build_right(), 320)):
            column.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
            column.setMinimumWidth(minimum)
            columns.addWidget(column, 1)

        layout = QVBoxLayout(self)
        layout.addLayout(header)
        layout.addLayout(columns)

    def _build_left(self) -> QWidget:
        self.folder_edit = QLineEdit(placeholderText="Chọn thư mục lưu tài liệu...")
        self.folder_edit.editingFinished.connect(self.refresh_scan)
        browse = QPushButton("Chọn...")
        browse.clicked.connect(self._browse)
        rescan = QPushButton("Quét lại")
        rescan.clicked.connect(self.refresh_scan)
        folder_row = QHBoxLayout()
        folder_row.addWidget(self.folder_edit, 1)
        folder_row.addWidget(browse)
        folder_row.addWidget(rescan)

        self.scan_label = QLabel(wordWrap=True, textFormat=Qt.TextFormat.RichText)
        self.scan_label.setObjectName("scan")
        self.scan_label.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.quality_combo = ComboBox()
        for name, (width, height) in QUALITIES.items():
            self.quality_combo.addItem(f"{name} ({width}x{height})", name)
        self.quality_combo.setCurrentIndex(self.quality_combo.findData(DEFAULT_QUALITY))

        self.volume_slider = Slider(Qt.Orientation.Horizontal, minimum=0, maximum=200, value=100)
        self.volume_spin = QSpinBox(minimum=0, maximum=200, value=100, suffix=" %")
        self.volume_slider.valueChanged.connect(self.volume_spin.setValue)
        self.volume_spin.valueChanged.connect(self.volume_slider.setValue)
        volume_row = QHBoxLayout()
        volume_row.addWidget(self.volume_slider, 1)
        volume_row.addWidget(self.volume_spin)

        self.voice_combo = ComboBox()
        self.voices = available_voices()
        for index, voice in enumerate(self.voices):
            self.voice_combo.addItem(voice.label, index)
        self.voice_combo.setCurrentIndex(self.voices.index(DEFAULT_VOICE))
        self.voice_combo.setToolTip(
            "Giọng không ghi 'offline' dùng edge-tts, cần Internet: nội dung tài liệu được gửi tới dịch vụ của Microsoft."
        )

        self.motion_combo = ComboBox()
        for key, label in MOTIONS.items():
            self.motion_combo.addItem(label, key)
        self.motion_combo.setCurrentIndex(self.motion_combo.findData(DEFAULT_MOTION))

        self.preview_button = QPushButton("Xem trước")
        self.preview_button.clicked.connect(lambda: self._start("preview"))
        self.build_button = QPushButton("Build video")
        self.build_button.setObjectName("primary")
        self.build_button.clicked.connect(lambda: self._start("build"))
        self.stop_button = QPushButton("Dừng", enabled=False)
        self.stop_button.clicked.connect(self.stop)
        actions = QHBoxLayout()
        actions.addWidget(self.preview_button)
        actions.addWidget(self.build_button, 1)
        actions.addWidget(self.stop_button)

        self._config = QWidget()
        form = QFormLayout(self._config)
        form.setContentsMargins(0, 0, 0, 0)
        form.addRow("Thư mục", folder_row)
        form.addRow("File", self.scan_label)
        form.addRow("Chất lượng", self.quality_combo)
        form.addRow("Âm lượng giọng", volume_row)
        form.addRow("Giọng đọc", self.voice_combo)
        form.addRow("Logo chuyển động", self.motion_combo)

        left = QWidget()
        layout = QVBoxLayout(left)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._config)
        layout.addStretch()
        layout.addLayout(actions)
        return left

    def _build_right(self) -> QWidget:
        self.status_label = QLabel("Sẵn sàng")
        self.progress_bar = QProgressBar(minimum=0, maximum=100, value=0)
        self.log_view = QTextEdit(readOnly=True)
        self.log_view.document().setMaximumBlockCount(5000)
        self.log_view.setMinimumHeight(240)
        right = QWidget()
        layout = QVBoxLayout(right)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.status_label)
        layout.addWidget(self.progress_bar)
        layout.addWidget(self.log_view, 1)
        return right

    def append_log(self, level: str, message: str):
        text = html.escape(message).replace("\n", "<br>")
        self.log_view.append(
            f'<span style="color:#94a3b8">{datetime.now():%H:%M:%S}</span> '
            f'<span style="color:{COLORS[level]}">{text}</span>'
        )

    def _set_status(self, level: str, message: str):
        self.status_label.setText(message)
        self.status_label.setStyleSheet(f"color:{COLORS[level]}; font-weight:600")

    # --------------------------------------------------------------- thư mục

    def _browse(self):
        folder = QFileDialog.getExistingDirectory(self, "Chọn thư mục lưu tài liệu", self.folder_edit.text())
        if folder:
            self.set_folder(folder)

    def set_folder(self, folder: str | Path):
        self.folder_edit.setText(os.path.normpath(str(folder)))
        self.refresh_scan()

    def refresh_scan(self):
        if self.is_running():
            return
        text = self.folder_edit.text().strip()
        if self._watcher.directories():
            self._watcher.removePaths(self._watcher.directories())
        if not text:
            self.scan_label.setText("Chưa chọn thư mục")
            return
        try:
            scan = docs.scan_folder(text)
        except OSError as exc:
            self.scan_label.setText(f'<span style="color:{COLORS["error"]}">{html.escape(str(exc))}</span>')
            return
        self._watcher.addPath(text)

        def line(level: str, mark: str, content: str) -> str:
            return f'<span style="color:{COLORS[level]}">{mark} {html.escape(content)}</span>'

        lines = []
        if scan.documents:
            names = [p.name for p in scan.documents]
            shown = ", ".join(names[:8]) + (f" và {len(names) - 8} file khác" if len(names) > 8 else "")
            lines.append(line("ok", "✓", f"{len(names)} tài liệu: {shown}"))
        else:
            lines.append(line("error", "✗", "Không có tài liệu mới (.doc, .docx, .txt, .pdf)"))
        if scan.skipped_done:
            lines.append(line("info", "–", f"Bỏ qua {len(scan.skipped_done)} file đã có _done"))
        for name in (*docs.IMAGE_MIN_SIZES, docs.MUSIC):
            if name in scan.errors:
                lines.append(line("error", "✗", scan.errors[name]))
            else:
                lines.append(line("ok", "✓", f"{name} ({scan.assets[name]})"))
        self.scan_label.setText("<br>".join(lines))

    # ------------------------------------------------------------ chạy nền

    def is_running(self) -> bool:
        return self._mode != ""

    def options(self) -> BuildOptions:
        return BuildOptions(
            folder=Path(self.folder_edit.text().strip()),
            voice=self.voices[self.voice_combo.currentData()],
            quality=self.quality_combo.currentData(),
            voice_volume=self.volume_spin.value() / 100,
            motion=self.motion_combo.currentData(),
        )

    def _start(self, mode: str):
        if self.is_running():
            return
        if not self.folder_edit.text().strip():
            self._set_status("error", "Chưa chọn thư mục lưu tài liệu")
            return
        self._mode = mode
        self._cancel = threading.Event()
        self._set_busy(True)
        self.progress_bar.setValue(0)
        self._set_status("info", "Đang dựng bản xem trước..." if mode == "preview" else "Đang build video...")
        self.append_log("info", "--- Xem trước ---" if mode == "preview" else "--- Build video ---")
        target = None
        if mode == "preview":
            if self._preview_dir is None:
                self._preview_dir = Path(tempfile.mkdtemp(prefix="doc2video_preview_"))
            self._preview_count += 1
            target = self._preview_dir / f"preview_{self._preview_count}.mp4"
        self._thread = threading.Thread(
            target=self._work, args=(self._signals, self.options(), target, self._cancel),
            name=f"job-{self.number}", daemon=True,
        )
        self._thread.start()

    @staticmethod
    def _work(signals: WorkerSignals, options: BuildOptions, target: Path | None, cancel: threading.Event):
        """Chạy trong thread riêng của Job; chỉ giao tiếp với giao diện qua signal."""
        try:
            if target is not None:
                result = build_preview(options, target, signals.log.emit, signals.progress.emit, cancel)
            else:
                result = build_video(options, signals.log.emit, signals.progress.emit, cancel)
            outcome = ("ok", result)
        except Cancelled:
            outcome = ("cancelled", None)
        except (BuildError, FFmpegError, TTSError) as exc:
            outcome = ("error", str(exc))
        except Exception as exc:
            outcome = ("error", f"Lỗi không mong đợi: {type(exc).__name__}: {exc}")
        signals.finished.emit(*outcome)

    def _set_busy(self, busy: bool):
        self._config.setEnabled(not busy)
        self.preview_button.setEnabled(not busy)
        self.build_button.setEnabled(not busy)
        self.stop_button.setEnabled(busy)

    def _on_progress(self, value: int):
        self.progress_bar.setValue(value)
        if self.is_running() and not self._cancel.is_set():
            self._set_status("info", f"{'Đang dựng bản xem trước' if self._mode == 'preview' else 'Đang build video'}: {value}%")

    def _on_finished(self, state: str, result):
        mode, self._mode = self._mode, ""
        self._thread.join()
        self._set_busy(False)
        if state == "cancelled":
            self._set_status("warn", "Đã dừng")
            self.append_log("warn", "Đã dừng theo yêu cầu, tài liệu giữ nguyên")
        elif state == "error":
            self._set_status("error", "Thất bại")
            self.append_log("error", result)
        elif mode == "preview":
            self._set_status("ok", "Bản xem trước đã sẵn sàng")
            self._show_preview(result)
        else:
            note = f" (có {result.warnings} cảnh báo)" if result.warnings else ""
            self._set_status("ok", f"Thành công{note}")
            self.append_log("ok", f"Thành công{note}: {result.video}")
        self.refresh_scan()

    def _show_preview(self, video: Path):
        if QMediaPlayer is None:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(video)))
        else:
            PreviewDialog(video, f"Xem trước (chỉ đoạn đầu) - Job {self.number}", self).show()

    def stop(self):
        if self.is_running():
            self._cancel.set()
            self.stop_button.setEnabled(False)
            self._set_status("warn", "Đang dừng...")

    def shutdown(self, timeout: float = 15.0):
        """Dừng công việc và dọn file xem trước; gọi trước khi huỷ widget."""
        self._cancel.set()
        for dialog in self.findChildren(PreviewDialog):
            dialog.close()
        if self._thread is not None:
            self._thread.join(timeout)
        if self._preview_dir is not None:
            shutil.rmtree(self._preview_dir, ignore_errors=True)
            self._preview_dir = None

    def confirm_stop(self) -> bool:
        if not self.is_running():
            return True
        answer = QMessageBox.question(self, "Job đang chạy", f"Job {self.number} đang chạy. Dừng và xoá Job này?")
        return answer == QMessageBox.StandardButton.Yes
