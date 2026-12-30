using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Threading;

namespace ConvertTextToVideo
{
    /// <summary>Text -> scenes -> speech + picture -> MP4. Call it from a background thread.</summary>
    public static class VideoBuilder
    {
        private const int PauseFrames = 10; // 0.4 s of quiet between scenes

        public static void Build(VideoOptions options, Action<int, string> report, CancellationToken cancel)
        {
            List<string> scenes = SceneSplitter.Split(options.Text);
            if (scenes.Count == 0) throw new InvalidOperationException("Chưa có nội dung văn bản.");

            // Write beside the target and swap at the end, so a failed or cancelled run
            // never damages a video that already exists.
            string temp = Path.Combine(Path.GetDirectoryName(Path.GetFullPath(options.OutputPath)),
                "~" + Guid.NewGuid().ToString("N") + ".mp4");
            try
            {
                using (var renderer = new SceneRenderer(options))
                using (var speech = options.Voice == null ? null : new SpeechEngine(options.Voice, options.Rate))
                using (var writer = new Mp4Writer(temp, options.Width, options.Height))
                {
                    for (int i = 0; i < scenes.Count; i++)
                    {
                        cancel.ThrowIfCancellationRequested();
                        report(i * 100 / scenes.Count, string.Format("Đang tạo cảnh {0}/{1}...", i + 1, scenes.Count));
                        WriteScene(scenes[i], renderer, speech, writer, cancel);
                    }
                    report(99, "Đang hoàn tất file...");
                    writer.Complete();
                }
                if (File.Exists(options.OutputPath)) File.Delete(options.OutputPath);
                File.Move(temp, options.OutputPath);
                report(100, "Hoàn tất");
            }
            finally
            {
                if (File.Exists(temp)) File.Delete(temp);
            }
        }

        private static void WriteScene(string text, SceneRenderer renderer, SpeechEngine speech,
            Mp4Writer writer, CancellationToken cancel)
        {
            byte[] pcm = speech == null ? new byte[0] : speech.Speak(text);
            int frames = speech == null
                ? ReadingFrames(text)
                : (pcm.Length + Mp4Writer.AudioBytesPerFrame - 1) / Mp4Writer.AudioBytesPerFrame;
            frames += PauseFrames;

            byte[] pixels;
            using (Bitmap picture = renderer.Render(text)) pixels = Mp4Writer.GetPixels(picture);

            for (int f = 0; f < frames; f++)
            {
                cancel.ThrowIfCancellationRequested();
                writer.WriteFrame(pixels, pcm, f * Mp4Writer.AudioBytesPerFrame);
            }
        }

        /// <summary>Without narration, show each scene long enough to read: 0.35 s a word, 2 s or more.</summary>
        private static int ReadingFrames(string text)
        {
            int words = text.Split((char[])null, StringSplitOptions.RemoveEmptyEntries).Length;
            return (int)(Math.Max(2.0, words * 0.35) * Mp4Writer.FramesPerSecond);
        }
    }
}
