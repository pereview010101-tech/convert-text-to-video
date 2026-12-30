"""Multi-Job Doc-to-Video Studio: cửa sổ chính quản lý danh sách Job."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from job_widget import JobWidget

STYLE = """
QMainWindow, QScrollArea, #jobList { background: #f1f5f9; }
QWidget { font-size: 13px; color: #1e293b; }
#appTitle { font-size: 18px; font-weight: 700; }
#job { background: white; border: 1px solid #cbd5e1; border-radius: 8px; }
#jobTitle { font-size: 15px; font-weight: 700; }
#scan { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 4px; padding: 6px; }
QPushButton { background: white; border: 1px solid #cbd5e1; border-radius: 5px; padding: 6px 14px; }
QPushButton:hover { background: #f1f5f9; }
QPushButton:disabled { background: #f1f5f9; color: #94a3b8; border-color: #e2e8f0; }
QPushButton#primary { background: #2563eb; color: white; border-color: #2563eb; font-weight: 600; }
QPushButton#primary:hover { background: #1d4ed8; }
QPushButton#primary:disabled { background: #93c5fd; border-color: #93c5fd; }
QPushButton#danger { color: #b91c1c; }
QTextEdit { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 4px; }
QProgressBar { border: 1px solid #cbd5e1; border-radius: 4px; text-align: center; background: white; }
QProgressBar::chunk { background: #86efac; }
"""


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Multi-Job Doc-to-Video Studio")
        self.resize(1180, 760)
        self.jobs: list[JobWidget] = []
        self._next_number = 1

        title = QLabel("Multi-Job Doc-to-Video Studio")
        title.setObjectName("appTitle")
        self.add_button = QPushButton("Thêm job")
        self.add_button.setObjectName("primary")
        self.add_button.clicked.connect(self.add_job)
        header = QHBoxLayout()
        header.addWidget(title)
        header.addStretch()
        header.addWidget(self.add_button)

        container = QWidget()
        container.setObjectName("jobList")
        self._list = QVBoxLayout(container)
        self._list.setSpacing(12)
        self._list.addStretch()
        self._scroll = QScrollArea(widgetResizable=True)
        self._scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        self._scroll.setWidget(container)

        central = QWidget()
        layout = QVBoxLayout(central)
        layout.addLayout(header)
        layout.addWidget(self._scroll, 1)
        self.setCentralWidget(central)
        self.add_job()

    def add_job(self) -> JobWidget:
        job = JobWidget(self._next_number)
        self._next_number += 1
        job.remove_requested.connect(self.remove_job)
        self.jobs.append(job)
        self._list.insertWidget(self._list.count() - 1, job)
        return job

    def remove_job(self, job: JobWidget):
        if not job.confirm_stop():
            return
        job.shutdown()
        self.jobs.remove(job)
        self._list.removeWidget(job)
        job.deleteLater()

    def closeEvent(self, event):
        running = [job for job in self.jobs if job.is_running()]
        if running:
            answer = QMessageBox.question(self, "Thoát", f"Còn {len(running)} Job đang chạy. Dừng tất cả và thoát?")
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        for job in running:
            job.stop()
        for job in self.jobs:
            job.shutdown()
        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
