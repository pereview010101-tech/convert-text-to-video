using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;

namespace ConvertTextToVideo
{
    /// <summary>Writes H.264 + AAC to MP4 with Windows Media Foundation (built into Windows).</summary>
    public sealed class Mp4Writer : IDisposable
    {
        public const int FramesPerSecond = 25;
        public const int SamplesPerFrame = SpeechEngine.SampleRate / FramesPerSecond; // 1764, exact
        public const int AudioBytesPerFrame = SamplesPerFrame * 2;
        private const long FrameDuration = 10000000L / FramesPerSecond; // 100 ns units

        private readonly int width;
        private readonly int height;
        private readonly int videoStream;
        private readonly int audioStream;
        private IMFSinkWriter writer;
        private bool started;
        private long frameIndex;

        public Mp4Writer(string path, int width, int height)
        {
            this.width = width;
            this.height = height;
            Check(MFStartup(0x00020070, 0));
            started = true;
            try
            {
                Check(MFCreateSinkWriterFromURL(path, IntPtr.Zero, IntPtr.Zero, out writer));

                IMFMediaType videoOut = NewVideoType(FormatH264);
                videoOut.SetUINT32(ref AvgBitrate, Math.Max(2000000, width * height * 4));
                writer.AddStream(videoOut, out videoStream);
                IMFMediaType videoIn = NewVideoType(FormatRgb32);
                videoIn.SetUINT32(ref DefaultStride, width * 4); // positive: top row first
                writer.SetInputMediaType(videoStream, videoIn, IntPtr.Zero);

                IMFMediaType audioOut = NewAudioType(FormatAac);
                audioOut.SetUINT32(ref AudioAvgBytes, 16000); // 128 kbit/s
                writer.AddStream(audioOut, out audioStream);
                IMFMediaType audioIn = NewAudioType(FormatPcm);
                audioIn.SetUINT32(ref AudioBlockAlign, 2);
                audioIn.SetUINT32(ref AudioAvgBytes, SpeechEngine.SampleRate * 2);
                writer.SetInputMediaType(audioStream, audioIn, IntPtr.Zero);

                writer.BeginWriting();
            }
            catch
            {
                Dispose();
                throw;
            }
        }

        public static byte[] GetPixels(Bitmap frame)
        {
            var pixels = new byte[frame.Width * frame.Height * 4];
            BitmapData data = frame.LockBits(new Rectangle(0, 0, frame.Width, frame.Height),
                ImageLockMode.ReadOnly, PixelFormat.Format32bppRgb);
            try
            {
                Marshal.Copy(data.Scan0, pixels, 0, pixels.Length); // 32bpp rows have no padding
            }
            finally
            {
                frame.UnlockBits(data);
            }
            return pixels;
        }

        /// <summary>
        /// Writes one picture and the 40 ms of sound that go with it. Keeping the two streams in
        /// step stops the sink writer from blocking. Sound past the end of pcm is silence.
        /// </summary>
        public void WriteFrame(byte[] pixels, byte[] pcm, int pcmOffset)
        {
            var sound = new byte[AudioBytesPerFrame];
            int available = Math.Min(sound.Length, pcm.Length - pcmOffset);
            if (available > 0) Buffer.BlockCopy(pcm, pcmOffset, sound, 0, available);

            long time = frameIndex * FrameDuration;
            WriteSample(videoStream, pixels, time);
            WriteSample(audioStream, sound, time);
            frameIndex++;
        }

        public void Complete()
        {
            writer.DoFinalize();
        }

        private void WriteSample(int stream, byte[] bytes, long time)
        {
            IMFMediaBuffer buffer = null;
            IMFSample sample = null;
            try
            {
                Check(MFCreateMemoryBuffer(bytes.Length, out buffer));
                IntPtr target;
                int max, current;
                buffer.Lock(out target, out max, out current);
                Marshal.Copy(bytes, 0, target, bytes.Length);
                buffer.Unlock();
                buffer.SetCurrentLength(bytes.Length);

                Check(MFCreateSample(out sample));
                sample.AddBuffer(buffer);
                sample.SetSampleTime(time);
                sample.SetSampleDuration(FrameDuration);
                writer.WriteSample(stream, sample);
            }
            finally
            {
                if (sample != null) Marshal.ReleaseComObject(sample);
                if (buffer != null) Marshal.ReleaseComObject(buffer);
            }
        }

        private IMFMediaType NewVideoType(Guid subtype)
        {
            IMFMediaType type;
            Check(MFCreateMediaType(out type));
            type.SetGUID(ref MajorType, ref MediaVideo);
            type.SetGUID(ref Subtype, ref subtype);
            type.SetUINT32(ref InterlaceMode, 2); // progressive
            type.SetUINT64(ref FrameSize, Pack(width, height));
            type.SetUINT64(ref FrameRate, Pack(FramesPerSecond, 1));
            type.SetUINT64(ref PixelAspect, Pack(1, 1));
            return type;
        }

        private static IMFMediaType NewAudioType(Guid subtype)
        {
            IMFMediaType type;
            Check(MFCreateMediaType(out type));
            type.SetGUID(ref MajorType, ref MediaAudio);
            type.SetGUID(ref Subtype, ref subtype);
            type.SetUINT32(ref AudioBits, 16);
            type.SetUINT32(ref AudioRate, SpeechEngine.SampleRate);
            type.SetUINT32(ref AudioChannels, 1);
            return type;
        }

        private static long Pack(int high, int low)
        {
            return ((long)high << 32) | (uint)low;
        }

        private static void Check(int hr)
        {
            Marshal.ThrowExceptionForHR(hr);
        }

        public void Dispose()
        {
            if (writer != null)
            {
                Marshal.ReleaseComObject(writer);
                writer = null;
            }
            if (started)
            {
                started = false;
                MFShutdown();
            }
        }

        #region Media Foundation interop

        private static Guid MajorType = new Guid("48eba18e-f8c9-4687-bf11-0a74c9f96a8f");
        private static Guid Subtype = new Guid("f7e34c9a-42e8-4714-b74b-cb29d72c35e5");
        private static Guid AvgBitrate = new Guid("20332624-fb0d-4d9e-bd0d-cbf6786c102e");
        private static Guid InterlaceMode = new Guid("e2724bb8-e676-4806-b4b2-a8d6efb44ccd");
        private static Guid FrameSize = new Guid("1652c33d-d6b2-4012-b834-72030849a37d");
        private static Guid FrameRate = new Guid("c459a2e8-3d2c-4e44-b132-fee5156c7bb0");
        private static Guid PixelAspect = new Guid("c6376a1e-8d0a-4027-be45-6d9a0ad39bb6");
        private static Guid DefaultStride = new Guid("644b4e48-1e02-4516-b0eb-c01ca9d49ac6");
        private static Guid AudioChannels = new Guid("37e48bf5-645e-4c5b-89de-ada9e29b696a");
        private static Guid AudioRate = new Guid("5faeeae7-0290-4c31-9e8a-c534f68d9dba");
        private static Guid AudioAvgBytes = new Guid("1aab75c8-cfef-451c-ab95-ac034b8e1731");
        private static Guid AudioBlockAlign = new Guid("322de230-9eeb-43bd-ab7a-ff412251541d");
        private static Guid AudioBits = new Guid("f2deb57f-40fa-4764-aa33-ed4f2d1ff669");
        private static Guid MediaVideo = new Guid("73646976-0000-0010-8000-00aa00389b71");
        private static Guid MediaAudio = new Guid("73647561-0000-0010-8000-00aa00389b71");
        private static readonly Guid FormatH264 = new Guid("34363248-0000-0010-8000-00aa00389b71");
        private static readonly Guid FormatRgb32 = new Guid("00000016-0000-0010-8000-00aa00389b71");
        private static readonly Guid FormatAac = new Guid("00001610-0000-0010-8000-00aa00389b71");
        private static readonly Guid FormatPcm = new Guid("00000001-0000-0010-8000-00aa00389b71");

        [DllImport("mfplat.dll")]
        private static extern int MFStartup(int version, int flags);

        [DllImport("mfplat.dll")]
        private static extern int MFShutdown();

        [DllImport("mfplat.dll")]
        private static extern int MFCreateMediaType(out IMFMediaType type);

        [DllImport("mfplat.dll")]
        private static extern int MFCreateSample(out IMFSample sample);

        [DllImport("mfplat.dll")]
        private static extern int MFCreateMemoryBuffer(int maxLength, out IMFMediaBuffer buffer);

        [DllImport("mfreadwrite.dll", CharSet = CharSet.Unicode)]
        private static extern int MFCreateSinkWriterFromURL(string url, IntPtr byteStream,
            IntPtr attributes, out IMFSinkWriter writer);

        // COM calls go by position, so unused methods must stay as placeholders (_xx).
        // Never call a placeholder: its parameters are not declared.

        [ComImport, Guid("44ae0fa8-ea31-4109-8d2e-4cae4997c555"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IMFMediaType
        {
            void _00(); void _01(); void _02(); void _03(); void _04(); void _05();
            void _06(); void _07(); void _08(); void _09(); void _10(); void _11();
            void _12(); void _13(); void _14(); void _15(); void _16(); void _17();
            void SetUINT32(ref Guid key, int value);
            void SetUINT64(ref Guid key, long value);
            void _20();
            void SetGUID(ref Guid key, ref Guid value);
        }

        [ComImport, Guid("c40a00f2-b93a-4d80-ae8c-5a1c634f58e4"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IMFSample
        {
            void _00(); void _01(); void _02(); void _03(); void _04(); void _05();
            void _06(); void _07(); void _08(); void _09(); void _10(); void _11();
            void _12(); void _13(); void _14(); void _15(); void _16(); void _17();
            void _18(); void _19(); void _20(); void _21(); void _22(); void _23();
            void _24(); void _25(); void _26(); void _27(); void _28(); void _29();
            void _30(); void _31(); void _32();
            void SetSampleTime(long time);
            void _34();
            void SetSampleDuration(long duration);
            void _36(); void _37(); void _38();
            void AddBuffer(IMFMediaBuffer buffer);
        }

        [ComImport, Guid("045fa593-8799-42b8-bc8d-8968c6453507"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IMFMediaBuffer
        {
            void Lock(out IntPtr data, out int maxLength, out int currentLength);
            void Unlock();
            void _02();
            void SetCurrentLength(int length);
        }

        [ComImport, Guid("3137f1cd-fe5e-4805-a5d8-fb477448cb3d"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
        private interface IMFSinkWriter
        {
            void AddStream(IMFMediaType targetType, out int streamIndex);
            void SetInputMediaType(int streamIndex, IMFMediaType inputType, IntPtr encodingParameters);
            void BeginWriting();
            void WriteSample(int streamIndex, IMFSample sample);
            void _04(); void _05(); void _06(); void _07();
            void DoFinalize();
        }

        #endregion
    }
}
