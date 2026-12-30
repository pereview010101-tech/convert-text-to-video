using System.Collections.Generic;
using System.Text.RegularExpressions;

namespace ConvertTextToVideo
{
    /// <summary>Splits the input into scenes: one per sentence or line.</summary>
    public static class SceneSplitter
    {
        // Whitespace after . ! ? … (and closing quotes), except after a list number such as "1."
        private static readonly Regex SentenceEnd = new Regex(
            "(?<=[.!?\u2026][\"\u201D')]*)(?<!(^|\\s)\\d{1,2}\\.)\\s+");

        public static List<string> Split(string text)
        {
            var scenes = new List<string>();
            foreach (string line in (text ?? "").Split('\r', '\n'))
            {
                foreach (string part in SentenceEnd.Split(line.Trim()))
                {
                    string scene = part.Trim();
                    if (scene.Length > 0) scenes.Add(scene);
                }
            }
            return scenes;
        }
    }
}
