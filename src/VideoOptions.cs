using System.Drawing;

namespace ConvertTextToVideo
{
    /// <summary>Everything the user chooses in the form.</summary>
    public sealed class VideoOptions
    {
        public string Text = "";
        public string OutputPath = "";
        public int Width = 1280;
        public int Height = 720;

        /// <summary>Null means no narration: silent video with captions only.</summary>
        public VoiceItem Voice;

        /// <summary>SAPI rate, -10 (slow) to 10 (fast).</summary>
        public int Rate;

        public string FontName = "Segoe UI";

        /// <summary>Text height as a percentage of the shorter side of the frame.</summary>
        public int FontPercent = 8;

        public Color TextColor = Color.White;
        public Color BackColor = Color.FromArgb(24, 44, 84);

        /// <summary>Optional background picture; empty uses BackColor.</summary>
        public string BackImagePath = "";
    }
}
