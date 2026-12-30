# Multi-Job Doc-to-Video Studio

Ứng dụng desktop Python (PySide6) chuyển tài liệu `.doc`, `.docx`, `.txt`, `.pdf` thành video MP4, chạy nhiều Job song song.

## Cài đặt và chạy

Cần Python 3.10 trở lên. Trên Windows, chạy `run.cmd` (lần đầu tự tạo `.venv` và cài thư viện). Hoặc làm thủ công:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

**FFmpeg:** ứng dụng dùng `ffmpeg` trong PATH; nếu không có thì dùng bản đi kèm gói `imageio-ffmpeg` (đã nằm trong
`requirements.txt`), nên không bắt buộc cài riêng. Muốn tự cài: `winget install Gyan.FFmpeg` (Windows),
`brew install ffmpeg` (macOS), `sudo apt install ffmpeg` (Ubuntu).

**LibreOffice** chỉ cần khi có file `.doc` cũ: `winget install TheDocumentFoundation.LibreOffice`.

## Thư mục của mỗi Job

| File | Yêu cầu |
| --- | --- |
| `*.doc`, `*.docx`, `*.txt`, `*.pdf` | Tên không chứa `_done`; đọc theo thứ tự tên (`bai2` trước `bai10`), nối thành 1 video |
| `bg-video.png` | Tối thiểu 1280x720 px |
| `logo.png`, `logo-run.png` | Tối thiểu 105x35 px |
| `qr-code.png` | Tối thiểu 250x250 px |
| `bg.mp3` | Nhạc nền, tự lặp, âm lượng bằng 30% giọng đọc |

Kết quả là `<tên thư mục>_<ngày giờ>.mp4` trong chính thư mục đó. Build xong, `bai1.docx` thành `bai1_done.docx`
(nếu tên này đã có thì thành `bai1_2_done.docx`). Build lỗi hoặc bị dừng thì không file nào bị đổi tên.

Ảnh giữ kích thước gốc, chỉ thu nhỏ đúng tỷ lệ khi quá lớn so với khung hình. Các giới hạn nằm ở đầu
`layout_compositor.py`.

## Giọng đọc

Mọi giọng tiếng Việt đều chạy hoàn toàn trên máy, tài liệu không gửi đi đâu. `run.cmd` tự tải một lần (khoảng 113 MB, vào
`voices/`); tải thủ công bằng `.venv\Scripts\python offline_voice.py`. Chỉ hỗ trợ Windows.

| Giọng | Nguồn | Giấy phép |
| --- | --- | --- |
| Nữ - Chuẩn (mặc định), Nữ - Trầm ấm, Nữ - Trẻ trung, Nam - Trầm, Em bé | Một giọng nữ `vais1000`, đổi cao độ và tốc độ | CC BY 4.0: dùng thương mại được, cần ghi nguồn [VAIS-1000](https://ieee-dataport.org/documents/vais-1000-vietnamese-speech-synthesis-corpus) |
| Minh Quân, Đức Anh, Thu Hà, Ngọc Lan (tên do ứng dụng đặt) | Người đọc 25, 45, 32, 59 của bộ [VIVOS](https://ailab.hcmus.edu.vn/vivos/) | CC BY-NC-SA 4.0: **không dùng cho video thương mại hoặc bật kiếm tiền** |

Thêm kiểu giọng hoặc chỉnh cao độ (`tone`), tốc độ (`slowness`) trong `PIPER_VOICES` ở `tts_engine.py`.

Giọng tiếng Anh dùng `edge-tts`: cần Internet và **nội dung tài liệu được gửi tới dịch vụ của Microsoft**. Giọng tiếng Anh
của Windows (có ghi "offline") thì không. Phần mềm đọc: [Piper](https://github.com/rhasspy/piper) (MIT, kèm eSpeak NG giấy
phép GPL-3.0).

## Module và kiểm thử

| File | Nhiệm vụ |
| --- | --- |
| `main.py`, `job_widget.py` | Cửa sổ chính, giao diện từng Job |
| `doc_reader.py` | Quét thư mục, đọc tài liệu, đổi tên `_done` |
| `layout_compositor.py` | Toạ độ bố cục, ghép nền + logo + QR |
| `logo_motion.py` | Quỹ đạo `logo-run.png` tránh vùng QR |
| `tts_engine.py`, `offline_voice.py` | Giọng đọc online và offline |
| `video_builder.py`, `ffmpeg_utils.py` | Quy trình build và xem trước, gọi FFmpeg |

```
.venv\Scripts\python -m unittest discover -s tests -v
```

## Phiên bản C# cũ

Ứng dụng WinForms trước đây (nhập văn bản trực tiếp, chạy offline) vẫn còn trong `src/`, độc lập với bản Python.

Ứng dụng WinForms cho Windows 10/11: nhập văn bản, chọn giọng đọc và nền, xuất ra file MP4 (H.264 + AAC).
Chạy hoàn toàn trên máy, không cần internet, ffmpeg hay API key.

### Build và chạy

```
build.cmd
bin\Release\ConvertTextToVideo.exe
```

`build.cmd` dùng trình biên dịch có sẵn trong Windows (.NET Framework 4.8), không cần Visual Studio.

### Giọng tiếng Việt

Ứng dụng dùng các giọng đã cài trong Windows. Để thêm giọng Việt: **Settings > Time & Language > Speech >
Add voices > Vietnamese**, rồi mở lại ứng dụng. Nếu chưa có, chọn "(Không đọc - chỉ hiện chữ)".

### Sửa giao diện

Mở `src\ConvertTextToVideo.csproj` bằng Visual Studio (workload ".NET desktop development") rồi mở
`MainForm.cs` để kéo thả. Bố cục nằm trong `MainForm.Designer.cs`, xử lý nằm trong `MainForm.cs`.

| File | Nhiệm vụ |
| --- | --- |
| `SceneSplitter.cs` | Tách văn bản thành cảnh (mỗi câu hoặc mỗi dòng) |
| `SceneRenderer.cs` | Vẽ hình của từng cảnh, dùng cho cả xem trước và xuất video |
| `SpeechEngine.cs` | Đọc văn bản bằng giọng của Windows (SAPI) |
| `Mp4Writer.cs` | Ghi MP4 bằng Windows Media Foundation |
| `VideoBuilder.cs` | Ghép các bước trên |
