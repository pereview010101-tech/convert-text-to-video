using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

namespace ConvertTextToVideo
{
    public sealed class VoiceItem
    {
        public string Id;
        public string Category;
        public string Name;

        /// <summary>Hex language id as Windows stores it: "409" English, "42A" Vietnamese.</summary>
        public string Language;

        public bool IsVietnamese
        {
            get { return (Language ?? "").IndexOf("42A", StringComparison.OrdinalIgnoreCase) >= 0; }
        }

        public override string ToString() { return Name; }
    }

    /// <summary>
    /// Text to speech through Windows SAPI. Also lists the newer "OneCore" voices, which is
    /// where Windows 10/11 puts the Vietnamese voice once it is installed.
    /// </summary>
    public sealed class SpeechEngine : IDisposable
    {
        public const int SampleRate = 44100;

        private const int Format44kHz16BitMono = 34;
        private const int SpeakIsNotXml = 16;

        private static readonly string[] Categories =
        {
            @"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech_OneCore\Voices",
            @"HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Speech\Voices"
        };

        private readonly dynamic voice;

        public SpeechEngine(VoiceItem item, int rate)
        {
            voice = Create("SAPI.SpVoice");
            dynamic token = FindToken(item);
            if (token == null) throw new InvalidOperationException("Không tìm thấy giọng đọc: " + item.Name);
            voice.Voice = token;
            voice.Rate = rate;
        }

        /// <summary>Returns raw 44.1 kHz, 16-bit, mono PCM.</summary>
        public byte[] Speak(string text)
        {
            dynamic stream = Create("SAPI.SpMemoryStream");
            try
            {
                stream.Format.Type = Format44kHz16BitMono;
                voice.AllowAudioOutputFormatChangesOnNextSet = false;
                voice.AudioOutputStream = stream;
                voice.Speak(text, SpeakIsNotXml);
                return (stream.GetData() as byte[]) ?? new byte[0];
            }
            finally
            {
                Marshal.ReleaseComObject(stream);
            }
        }

        public static List<VoiceItem> GetVoices()
        {
            var voices = new List<VoiceItem>();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach (string category in Categories)
            {
                try
                {
                    foreach (dynamic token in EnumerateTokens(category))
                    {
                        string name = ((string)token.GetDescription(0)).Replace(" Desktop", "");
                        if (!seen.Add(name)) continue; // same voice registered in both places
                        voices.Add(new VoiceItem
                        {
                            Id = (string)token.Id,
                            Category = category,
                            Name = name,
                            Language = (string)token.GetAttribute("Language")
                        });
                    }
                }
                catch (COMException)
                {
                    // This Windows edition does not have the category.
                }
            }
            return voices;
        }

        private static dynamic FindToken(VoiceItem item)
        {
            foreach (dynamic token in EnumerateTokens(item.Category))
            {
                if ((string)token.Id == item.Id) return token;
            }
            return null;
        }

        private static IEnumerable<object> EnumerateTokens(string categoryId)
        {
            dynamic category = Create("SAPI.SpObjectTokenCategory");
            category.SetId(categoryId, false);
            dynamic tokens = category.EnumerateTokens("", "");
            int count = tokens.Count;
            for (int i = 0; i < count; i++) yield return tokens.Item(i);
        }

        private static object Create(string progId)
        {
            return Activator.CreateInstance(Type.GetTypeFromProgID(progId, true));
        }

        public void Dispose()
        {
            Marshal.ReleaseComObject(voice);
        }
    }
}
