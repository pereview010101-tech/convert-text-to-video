# Chuyển văn bản thành video

Ứng dụng WinForms cho Windows 10/11: nhập văn bản, chọn giọng đọc và nền, xuất ra file MP4 (H.264 + AAC).
Chạy hoàn toàn trên máy, không cần internet, ffmpeg hay API key.

## Build và chạy

```
build.cmd
bin\Release\ConvertTextToVideo.exe
```

`build.cmd` dùng trình biên dịch có sẵn trong Windows (.NET Framework 4.8), không cần Visual Studio.

## Giọng tiếng Việt

Ứng dụng dùng các giọng đã cài trong Windows. Để thêm giọng Việt: **Settings > Time & Language > Speech >
Add voices > Vietnamese**, rồi mở lại ứng dụng. Nếu chưa có, chọn "(Không đọc - chỉ hiện chữ)".

## Sửa giao diện

Mở `src\ConvertTextToVideo.csproj` bằng Visual Studio (workload ".NET desktop development") rồi mở
`MainForm.cs` để kéo thả. Bố cục nằm trong `MainForm.Designer.cs`, xử lý nằm trong `MainForm.cs`.

| File | Nhiệm vụ |
| --- | --- |
| `SceneSplitter.cs` | Tách văn bản thành cảnh (mỗi câu hoặc mỗi dòng) |
| `SceneRenderer.cs` | Vẽ hình của từng cảnh, dùng cho cả xem trước và xuất video |
| `SpeechEngine.cs` | Đọc văn bản bằng giọng của Windows (SAPI) |
| `Mp4Writer.cs` | Ghi MP4 bằng Windows Media Foundation |
| `VideoBuilder.cs` | Ghép các bước trên |
