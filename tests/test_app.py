"""Unit test. Chạy: python -m unittest discover -s tests -v  (không cần Internet)."""

import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import wave
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# Bộ nhớ đệm giọng đọc của test nằm riêng, không lẫn với ứng dụng thật.
_temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
tempfile.tempdir = _temp.name

from PIL import Image

import doc_reader as docs
import offline_voice
import tts_engine
import video_builder
from ffmpeg_utils import Cancelled, find_ffmpeg
from layout_compositor import QUALITIES, Rect, compose_base, compute_layout, cover_crop_box
from logo_motion import MOTIONS, build_path

FPS = 30
EDGE_VOICE = tts_engine.EDGE_VOICES[0]  # test build thay giọng này bằng fake_speech


def make_assets(folder: Path) -> None:
    Image.new("RGB", (1600, 900), (20, 60, 120)).save(folder / docs.BACKGROUND)
    Image.new("RGBA", (210, 70), (255, 0, 0, 255)).save(folder / docs.LOGO)
    Image.new("RGB", (250, 250), (255, 255, 255)).save(folder / docs.QR_CODE)
    Image.new("RGBA", (150, 50), (0, 255, 0, 255)).save(folder / docs.RUN_LOGO)
    subprocess.run(
        [find_ffmpeg(), "-loglevel", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=300:duration=1",
         str(folder / docs.MUSIC)], check=True,
    )


def fake_speech(text, voice, target, cancel, on_retry):
    """Thay edge-tts bằng 2 giây âm thanh để test không cần mạng."""
    with wave.open(str(target.with_suffix(".wav")), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(24000)
        out.writeframes(b"\x00\x10\x00\xf0" * 24000)
    target.with_suffix(".wav").replace(target)


class TempFolderCase(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)


class DocumentTests(TempFolderCase):
    def test_filters_done_and_sorts_naturally(self):
        for name in ("bai10.txt", "bai2.docx", "bai1.PDF", "cu.doc", "x_done.txt", "x_done_2.pdf",
                     "Y_DONE.docx", "~$bai2.docx", "anh.png", "video.mp4"):
            (self.folder / name).write_text("a", encoding="utf-8")
        (self.folder / "thu_muc.txt").mkdir()
        names = [p.name for p in docs.list_documents(self.folder)]
        self.assertEqual(names, ["bai1.PDF", "bai2.docx", "bai10.txt", "cu.doc"])

    def test_mark_done_keeps_extension_and_never_overwrites(self):
        (self.folder / "bai1.docx").write_text("mới")
        self.assertEqual(docs.mark_done(self.folder / "bai1.docx").name, "bai1_done.docx")
        (self.folder / "bai1.docx").write_text("lần hai")
        second = docs.mark_done(self.folder / "bai1.docx")
        self.assertEqual(second.name, "bai1_2_done.docx")
        self.assertEqual((self.folder / "bai1_done.docx").read_text(), "mới")
        self.assertEqual(docs.list_documents(self.folder), [])

    def test_scan_reports_missing_small_and_broken_files(self):
        Image.new("RGB", (640, 360)).save(self.folder / docs.BACKGROUND)
        (self.folder / docs.LOGO).write_text("không phải ảnh")
        Image.new("RGB", (250, 250)).save(self.folder / docs.QR_CODE)
        scan = docs.scan_folder(self.folder)
        self.assertIn("1280x720", scan.errors[docs.BACKGROUND])
        self.assertIn("không phải ảnh", scan.errors[docs.LOGO])
        self.assertIn("Thiếu", scan.errors[docs.RUN_LOGO])
        self.assertIn("Thiếu", scan.errors[docs.MUSIC])
        self.assertNotIn(docs.QR_CODE, scan.errors)
        self.assertFalse(scan.ready)

    def test_reads_txt_encodings(self):
        path = self.folder / "a.txt"
        for encoding in ("utf-8", "utf-8-sig", "utf-16"):
            path.write_text("Tiếng Việt có dấu", encoding=encoding)
            self.assertEqual(docs.read_document(path), "Tiếng Việt có dấu")

    def test_reads_docx_in_order_with_tables(self):
        from docx import Document

        document = Document()
        document.add_paragraph("Đoạn một.")
        table = document.add_table(rows=1, cols=2)
        table.cell(0, 0).text, table.cell(0, 1).text = "Ô trái", "Ô phải"
        document.add_paragraph("Đoạn hai.")
        document.save(self.folder / "a.docx")
        self.assertEqual(docs.read_document(self.folder / "a.docx"), "Đoạn một.\nÔ trái, Ô phải\nĐoạn hai.")

    def test_reads_docx_text_hidden_in_special_containers(self):
        from docx import Document
        from docx.oxml import parse_xml

        w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        mc = 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
        box = "<w:txbxContent><w:p><w:r><w:t>Trong khung.</w:t></w:r></w:p></w:txbxContent>"
        document = Document()
        body = document.element.body
        for index, xml in enumerate((
            f"<w:p {w}><w:r><w:t>Gốc</w:t></w:r><w:ins><w:r><w:t> thêm</w:t></w:r></w:ins>"
            "<w:del><w:r><w:delText> xoá</w:delText></w:r></w:del></w:p>",
            f"<w:sdt {w}><w:sdtContent><w:p><w:r><w:t>Trong control.</w:t></w:r></w:p></w:sdtContent></w:sdt>",
            f"<w:p {w} {mc}><w:r><mc:AlternateContent><mc:Choice Requires='wps'>{box}</mc:Choice>"
            f"<mc:Fallback>{box}</mc:Fallback></mc:AlternateContent></w:r></w:p>",
        )):
            body.insert(index, parse_xml(xml))
        document.save(self.folder / "a.docx")
        self.assertEqual(docs.read_document(self.folder / "a.docx"), "Gốc thêm\nTrong control.\nTrong khung.")

    def test_reads_pdf(self):
        stream = b"BT /F1 12 Tf 50 700 Td (Hello from) Tj 0 -14 Td (a PDF file.) Tj ET"
        objects = [
            b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
            b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream),
            b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        ]
        data, offsets = b"%PDF-1.4\n", []
        for number, body in enumerate(objects, 1):
            offsets.append(len(data))
            data += b"%d 0 obj%s\nendobj\n" % (number, body)
        xref = len(data)
        data += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % o for o in offsets)
        data += b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % xref
        (self.folder / "a.pdf").write_bytes(data)
        self.assertEqual(docs.read_document(self.folder / "a.pdf"), "Hello from a PDF file.")

    def test_clear_errors(self):
        (self.folder / "rong.txt").write_text("  \n ")
        with self.assertRaisesRegex(docs.DocumentError, "rong.txt"):
            docs.read_document(self.folder / "rong.txt")
        (self.folder / "cu.doc").write_bytes(b"x")
        with mock.patch.object(docs, "find_soffice", return_value=None):
            with self.assertRaisesRegex(docs.DocumentError, "LibreOffice"):
                docs.read_document(self.folder / "cu.doc")


class LayoutTests(unittest.TestCase):
    def test_coordinates(self):
        expected = {"SD": (572, 115), "HD": (998, 235), "FHD": (1638, 415)}
        for quality, position in expected.items():
            with self.subTest(quality):
                layout = compute_layout(QUALITIES[quality], (105, 35), (250, 250), (105, 35))
                self.assertEqual(layout.logo, Rect(32, 32, 105, 35))
                self.assertEqual(layout.qr[:2], position)
                self.assertEqual(layout.qr.right, layout.width - 32)

    def test_oversized_images_shrink_with_ratio(self):
        layout = compute_layout((1280, 720), (4000, 1000), (3000, 3000), (3000, 1000))
        self.assertAlmostEqual(layout.logo.w / layout.logo.h, 4, delta=0.05)
        self.assertEqual(layout.qr.w, layout.qr.h)
        self.assertAlmostEqual(layout.run_size[0] / layout.run_size[1], 3, delta=0.05)

    def test_cover_crop_is_centered_and_undistorted(self):
        self.assertEqual(cover_crop_box((2000, 720), (1280, 720)), (360, 0, 1640, 720))
        self.assertEqual(cover_crop_box((1280, 1000), (1280, 720)), (0, 140, 1280, 860))

    def test_composited_pixels(self):
        layout = compute_layout((1280, 720), (105, 35), (250, 250), (105, 35))
        image = compose_base(layout, Image.new("RGBA", (1400, 1400), "blue"),
                             Image.new("RGBA", (105, 35), "red"), Image.new("RGBA", (250, 250), "white"))
        self.assertEqual(image.getpixel((32, 32)), (255, 0, 0))
        self.assertEqual(image.getpixel((31, 32)), (0, 0, 255))
        self.assertEqual(image.getpixel((1247, 360)), (255, 255, 255))
        self.assertEqual(image.getpixel((1248, 360)), (0, 0, 255))
        for corner in ((0, 0), (1279, 0), (0, 719), (1279, 719)):
            self.assertEqual(image.getpixel(corner), (0, 0, 255))


class MotionTests(unittest.TestCase):
    def test_never_touches_qr_zone(self):
        sizes = [((105, 35), (250, 250), (105, 35)), ((800, 200), (900, 900), (900, 900)),
                 ((300, 300), (250, 1000), (1500, 120))]
        for quality, frame in QUALITIES.items():
            for logo, qr, run in sizes:
                layout = compute_layout(frame, logo, qr, run)
                bounds = Rect(0, 0, *frame)
                for motion in MOTIONS:
                    with self.subTest(quality=quality, motion=motion, run=run):
                        path = build_path(layout, motion)
                        self.assertGreater(len({path.position(i / 2) for i in range(200)}),
                                           0 if motion == "static" else 8)
                        for i in range(int(path.period * FPS) + 1):
                            x, y = path.position(i / FPS)
                            # FFmpeg làm tròn xuống toạ độ chẵn (yuv420p).
                            for px, py in ((x, y), (x // 2 * 2, y // 2 * 2)):
                                box = Rect(px, py, *layout.run_size)
                                # Dung sai 2 px cho làm tròn; vẫn cách QR ít nhất 22 px.
                                self.assertFalse(box.intersects(layout.qr_zone.inflate(-2)))
                                self.assertTrue(px >= 0 and py >= 0 and box.right <= bounds.right
                                                and box.bottom <= bounds.bottom)

    def test_expression_is_quotable_and_short(self):
        layout = compute_layout((1920, 1080), (105, 35), (250, 250), (105, 35))
        for motion in MOTIONS:
            x, y = build_path(layout, motion).ffmpeg_exprs()
            self.assertNotIn("'", x + y)
            self.assertLess(len(x) + len(y), 26000)  # giới hạn dòng lệnh Windows là 32767


class SpeechTests(unittest.TestCase):
    def test_default_voice_is_female_and_all_groups_exist(self):
        self.assertEqual(tts_engine.DEFAULT_VOICE.gender, "Nữ")
        self.assertEqual({v.gender for v in tts_engine.PIPER_VOICES}, {"Nam", "Nữ", "Em bé"})

    def test_every_vietnamese_voice_is_offline(self):
        voices = tts_engine.available_voices()
        self.assertEqual(len({v.label for v in voices}), len(voices))
        for voice in voices:
            if voice.language == "vi":
                self.assertNotEqual(voice.engine, "edge", voice.label)

    def test_missing_offline_voice_explains_what_to_do(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaisesRegex(RuntimeError, "run.cmd"):
            offline_voice.speak("a", Path(tmp) / "a.wav", threading.Event(), folder=Path(tmp))

    @unittest.skipUnless(all(map(offline_voice.is_installed, offline_voice.MODELS)), "chưa tải giọng offline")
    def test_every_offline_style_produces_different_speech(self):
        text = [("a", "Xin chào các bạn, hôm nay là thứ hai.")]
        results = set()
        with tempfile.TemporaryDirectory() as tmp:
            for index, voice in enumerate(tts_engine.PIPER_VOICES):
                pcm = Path(tmp) / f"{index}.pcm"
                self.assertGreater(tts_engine.synthesize(text, voice, pcm, threading.Event()), 1.5)
                results.add(pcm.read_bytes())
        self.assertEqual(len(results), len(tts_engine.PIPER_VOICES))

    @unittest.skipUnless(all(map(offline_voice.is_installed, offline_voice.MODELS)), "chưa tải giọng offline")
    def test_offline_voice_reads_without_network(self):
        with tempfile.TemporaryDirectory(prefix="có dấu ") as tmp:
            pcm = Path(tmp) / "a.pcm"
            wav = Path(tmp) / "a.wav"
            unique = f"test{os.getpid()}"
            with mock.patch.object(offline_voice.uuid, "uuid4", return_value=mock.Mock(hex=unique)):
                offline_voice.speak("Giá vàng trong nước hôm nay giảm mạnh theo giá thế giới.", wav,
                                    threading.Event())
            with wave.open(str(wav)) as audio:
                self.assertEqual((audio.getframerate(), audio.getsampwidth()), (22050, 2))
                # Khớp từng byte: phát hiện dữ liệu bị chèn thêm hoặc bị cắt.
                self.assertEqual(wav.stat().st_size, 44 + audio.getnframes() * 2)
            self.assertEqual(list(offline_voice.VOICE_DIR.glob(f"*{unique}*")), [])
            seconds = tts_engine.synthesize(
                [("a", "Xin chào các bạn.\nHôm nay là thứ hai.")], tts_engine.DEFAULT_VOICE, pcm, threading.Event())
            self.assertGreater(seconds, 2)
            self.assertGreater(max(pcm.read_bytes()[1::2]), 0)

    def test_split_keeps_all_words_within_limit(self):
        text = "Câu một. Câu hai!\n***\n" + "từ " * 1000 + "\n" + "x" * 3000
        chunks = tts_engine.split_text(text, 500)
        self.assertTrue(all(len(c) <= 500 for c in chunks))
        self.assertEqual("".join("".join(chunks).split()).replace("*", ""),
                         "".join(text.split()).replace("*", ""))

    def test_fallback_never_changes_language(self):
        zira = tts_engine.Voice("z", "Zira", "Nữ", "en", "sapi")
        david = tts_engine.Voice("d", "David", "Nam", "en", "sapi")
        self.assertIsNone(tts_engine.pick_fallback(tts_engine.DEFAULT_VOICE, [david, zira]))
        jenny = next(v for v in tts_engine.EDGE_VOICES if "Jenny" in v.label)
        self.assertEqual(tts_engine.pick_fallback(jenny, [david, zira]), zira)

    def stalled(self):
        """Giả lập máy chủ nhận kết nối nhưng không bao giờ trả dữ liệu."""
        import asyncio

        class Stalled:
            def __init__(self, *args, **kwargs):
                pass

            async def stream(self):
                await asyncio.sleep(3600)
                yield {}

        return mock.patch("edge_tts.Communicate", Stalled)

    def test_stalled_connection_retries_then_fails(self):
        retries = []
        with tempfile.TemporaryDirectory() as tmp, self.stalled(), \
                mock.patch.object(tts_engine, "EDGE_IDLE_SECONDS", 0.3), \
                mock.patch.multiple(tts_engine, EDGE_ATTEMPTS=3, EDGE_MAX_WAIT=0.1), \
                self.assertRaisesRegex(tts_engine.TTSError, "không phản hồi"):
            tts_engine._edge_to_file("a", EDGE_VOICE, Path(tmp) / "a.mp3",
                                     threading.Event(), retries.append)
        self.assertEqual(len(retries), 2)

    def test_cancel_interrupts_stalled_connection(self):
        cancel = threading.Event()
        threading.Timer(0.5, cancel.set).start()
        started = time.monotonic()
        with tempfile.TemporaryDirectory() as tmp, self.stalled(), self.assertRaises(Cancelled):
            tts_engine._edge_to_file("a", EDGE_VOICE, Path(tmp) / "a.mp3", cancel, print)
        self.assertLess(time.monotonic() - started, 3)

    def test_no_network_gives_up_sooner(self):
        from aiohttp import ClientConnectorError

        error = ClientConnectorError(mock.Mock(ssl=True, host="x", port=1), OSError("mất mạng"))
        retries = []
        with mock.patch.object(tts_engine, "_edge_stream", mock.AsyncMock(side_effect=error)), \
                mock.patch.object(tts_engine, "EDGE_MAX_WAIT", 0.01), self.assertRaises(tts_engine.TTSError):
            tts_engine._edge_to_file("a", EDGE_VOICE, Path("a"), threading.Event(), retries.append)
        self.assertEqual(len(retries), tts_engine.EDGE_OFFLINE_ATTEMPTS - 1)

    def test_truncated_audio_is_retried_until_complete(self):
        text = "Câu một rất dài. Câu hai cũng dài."
        replies = [["Câu một rất dài."], ["Câu một rất dài.", "Câu hai cũng dài."]]

        class Flaky:
            def __init__(self, *args, **kwargs):
                self.sentences = replies.pop(0)

            async def stream(self):
                for sentence in self.sentences:
                    yield {"type": "audio", "data": sentence.encode()}
                    yield {"type": "SentenceBoundary", "text": sentence}

        retries = []
        with tempfile.TemporaryDirectory() as tmp, mock.patch("edge_tts.Communicate", Flaky), \
                mock.patch.object(tts_engine, "EDGE_MAX_WAIT", 0.1):
            target = Path(tmp) / "a.mp3"
            tts_engine._edge_to_file(text, EDGE_VOICE, target, threading.Event(), retries.append)
            self.assertEqual(target.read_bytes().decode(), "Câu một rất dài.Câu hai cũng dài.")
        self.assertEqual(len(retries), 1)
        self.assertIn("thiếu", retries[0])

    def test_music_is_30_percent_of_voice(self):
        graph = video_builder.audio_filter(1.5)
        self.assertIn("volume=1.5000[voice]", graph)
        self.assertIn("volume=0.4500[music]", graph)


@mock.patch.object(tts_engine, "_edge_to_file", side_effect=fake_speech)
class BuildTests(TempFolderCase):
    def setUp(self):
        super().setUp()
        make_assets(self.folder)
        for name in ("bai1.txt", "bai2.txt"):
            (self.folder / name).write_text("Xin chào các bạn.", encoding="utf-8")
        self.logs, self.progress = [], []

    def build(self, cancel=None, **changes):
        options = video_builder.BuildOptions(self.folder, EDGE_VOICE, **changes)
        return video_builder.build_video(
            options, lambda level, text: self.logs.append((level, text)), self.progress.append,
            cancel or threading.Event())

    def names(self):
        return sorted(p.name for p in self.folder.iterdir() if p.suffix in (".txt", ".mp4", ".part"))

    def test_build_all_motions_match_expected_positions(self, _):
        for index, motion in enumerate(MOTIONS):
            with self.subTest(motion):
                (self.folder / f"moi{index}.txt").write_text("Nội dung.", encoding="utf-8")
                result = self.build(quality="SD", motion=motion)
                self.assertEqual(self.progress[-1], 100)
                frame = self.folder / "frame.png"
                subprocess.run([find_ffmpeg(), "-loglevel", "error", "-y", "-ss", "2", "-i", str(result.video),
                                "-frames:v", "1", str(frame)], check=True)
                with Image.open(frame) as opened:
                    image = opened.convert("RGB")
                self.assertEqual(image.size, (854, 480))
                layout = compute_layout((854, 480), (210, 70), (250, 250), (150, 50))
                x, y = build_path(layout, motion).position(2.0)
                r, g, b = image.getpixel((int(x + layout.run_size[0] / 2), int(y + layout.run_size[1] / 2)))
                self.assertTrue(g > 200 and r < 60 and b < 60, (motion, r, g, b))

    def test_success_renames_documents_and_joins_them(self, _):
        result = self.build(quality="SD")
        self.assertEqual(result.video.parent, self.folder)
        self.assertEqual([n for n in self.names() if n.endswith(".txt")], ["bai1_done.txt", "bai2_done.txt"])
        info = subprocess.run([find_ffmpeg(), "-i", str(result.video)], capture_output=True, text=True).stderr
        self.assertIn("Duration: 00:00:05.6", info)  # 2 giây x 2 tài liệu + 2 khoảng nghỉ 0,8 giây
        self.assertIn("Audio: aac", info)

    def test_failure_leaves_folder_untouched(self, _):
        (self.folder / "bai3.docx").write_bytes(b"hong")
        before = self.names()
        with self.assertRaisesRegex(video_builder.BuildError, "bai3.docx"):
            self.build()
        self.assertEqual(self.names(), before)

    def test_cancel_during_render_leaves_folder_untouched(self, _):
        cancel = threading.Event()
        original = video_builder.render

        def cancel_then_render(*args):
            cancel.set()
            return original(*args)

        before = self.names()
        with mock.patch.object(video_builder, "render", cancel_then_render), self.assertRaises(Cancelled):
            self.build(cancel)
        self.assertEqual(self.names(), before)

    def test_same_folder_cannot_build_twice_at_once(self, _):
        with video_builder._claim(self.folder), self.assertRaisesRegex(video_builder.BuildError, "Job khác"):
            self.build()

    def test_rebuild_after_failure_only_reads_missing_parts(self, edge):
        texts = []

        def flaky(text, *rest):
            if text == "Đoạn hai." and texts.count(text) == 0:
                texts.append(text)
                raise tts_engine.TTSError("máy chủ quá tải")
            texts.append(text)
            fake_speech(text, *rest)

        edge.side_effect = flaky
        (self.folder / "bai1.txt").write_text("Đoạn một.", encoding="utf-8")
        (self.folder / "bai2.txt").write_text("Đoạn hai.", encoding="utf-8")
        with mock.patch.object(video_builder, "offline_voices", return_value=[]), \
                self.assertRaisesRegex(video_builder.BuildError, "làm tiếp"):
            self.build(quality="SD")
        self.build(quality="SD")
        self.assertEqual(sorted(texts), ["Đoạn hai.", "Đoạn hai.", "Đoạn một."])
        self.assertEqual(list(tts_engine.cache_folder().glob("*")), [])  # thành công thì dọn sạch

    def test_edge_failure_without_matching_voice_is_reported(self, edge):
        edge.side_effect = tts_engine.TTSError("mất mạng")
        with mock.patch.object(video_builder, "offline_voices", return_value=[]):
            with self.assertRaisesRegex(video_builder.BuildError, "mất mạng"):
                self.build()
        self.assertIn("bai1.txt", self.names())


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from main import MainWindow

        self.window = MainWindow()
        self.addCleanup(self.window.close)

    def wait(self, condition, seconds=60):
        end = time.monotonic() + seconds
        while not condition() and time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(condition())

    def test_defaults_add_and_remove_exact_job(self):
        self.assertEqual(len(self.window.jobs), 1)
        first = self.window.jobs[0]
        self.assertEqual(first.options().quality, "HD")
        self.assertEqual(first.options().voice.gender, "Nữ")
        second, third = self.window.add_job(), self.window.add_job()
        second.remove_button.click()
        self.assertEqual(self.window.jobs, [first, third])

    def test_two_jobs_run_at_the_same_time(self):
        barrier = threading.Barrier(2, timeout=30)  # chỉ qua được khi cả hai Job cùng đang chạy

        def speech(*args):
            barrier.wait()
            fake_speech(*args)

        self.window.add_job()
        with mock.patch.object(tts_engine, "_edge_to_file", side_effect=speech):
            for job in self.window.jobs:
                temp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
                self.addCleanup(temp.cleanup)
                make_assets(Path(temp.name))
                (Path(temp.name) / "bai.txt").write_text("Xin chào.", encoding="utf-8")
                job.set_folder(temp.name)
                job.quality_combo.setCurrentIndex(0)
                job.voice_combo.setCurrentIndex(job.voices.index(EDGE_VOICE))
                job.build_button.click()
            self.wait(lambda: not any(job.is_running() for job in self.window.jobs))
        for job in self.window.jobs:
            self.assertEqual(job.status_label.text(), "Thành công", job.log_view.toPlainText())
            self.assertEqual(job.progress_bar.value(), 100)


if __name__ == "__main__":
    unittest.main()
