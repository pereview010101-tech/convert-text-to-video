using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Drawing.Text;
using System.IO;

namespace ConvertTextToVideo
{
    /// <summary>Draws one scene. Used for both the preview and the exported video.</summary>
    public sealed class SceneRenderer : IDisposable
    {
        private readonly VideoOptions options;
        private readonly Bitmap background;

        public SceneRenderer(VideoOptions options)
        {
            this.options = options;
            background = CreateBackground(options);
        }

        public Bitmap Render(string text)
        {
            int w = options.Width, h = options.Height;
            var frame = new Bitmap(w, h, PixelFormat.Format32bppRgb);
            using (Graphics g = Graphics.FromImage(frame))
            using (var format = new StringFormat())
            {
                g.DrawImageUnscaled(background, 0, 0);
                g.TextRenderingHint = TextRenderingHint.AntiAliasGridFit;
                format.Alignment = StringAlignment.Center;
                format.LineAlignment = StringAlignment.Center;

                var area = new RectangleF(w * 0.08f, h * 0.08f, w * 0.84f, h * 0.84f);
                using (Font font = FitFont(g, text, area.Size, format))
                using (var shadow = new SolidBrush(Color.FromArgb(150, 0, 0, 0)))
                using (var fill = new SolidBrush(options.TextColor))
                {
                    float offset = Math.Max(1f, font.Size * 0.05f);
                    var shadowArea = area;
                    shadowArea.Offset(offset, offset);
                    g.DrawString(text, font, shadow, shadowArea, format);
                    g.DrawString(text, font, fill, area, format);
                }
            }
            return frame;
        }

        /// <summary>Shrinks the font until the whole text fits in the area.</summary>
        private Font FitFont(Graphics g, string text, SizeF area, StringFormat format)
        {
            float size = Math.Min(options.Width, options.Height) * options.FontPercent / 100f;
            while (true)
            {
                var font = new Font(options.FontName, size, FontStyle.Bold, GraphicsUnit.Pixel);
                SizeF needed = g.MeasureString(text, font, new SizeF(area.Width, 100000f), format);
                if (needed.Height <= area.Height || size <= 8f) return font;
                font.Dispose();
                size *= 0.92f;
            }
        }

        private static Bitmap CreateBackground(VideoOptions o)
        {
            var result = new Bitmap(o.Width, o.Height, PixelFormat.Format32bppRgb);
            using (Graphics g = Graphics.FromImage(result))
            {
                g.Clear(o.BackColor);
                if (string.IsNullOrEmpty(o.BackImagePath)) return result;

                // Read through memory so the user's picture is not locked.
                using (var stream = new MemoryStream(File.ReadAllBytes(o.BackImagePath)))
                using (Image image = Image.FromStream(stream))
                using (var dim = new SolidBrush(Color.FromArgb(90, 0, 0, 0)))
                {
                    float scale = Math.Max((float)o.Width / image.Width, (float)o.Height / image.Height);
                    float w = image.Width * scale, h = image.Height * scale;
                    g.InterpolationMode = InterpolationMode.HighQualityBicubic;
                    g.DrawImage(image, (o.Width - w) / 2f, (o.Height - h) / 2f, w, h);
                    g.FillRectangle(dim, 0, 0, o.Width, o.Height); // keeps captions readable
                }
            }
            return result;
        }

        public void Dispose()
        {
            background.Dispose();
        }
    }
}
