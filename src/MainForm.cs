using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

namespace ConvertTextToVideo
{
    /// <summary>Form logic. The layout is in MainForm.Designer.cs.</summary>
    public partial class MainForm : Form
    {
        private static readonly Size[] FrameSizes =
        {
            new Size(1280, 720), new Size(1920, 1080), new Size(720, 1280), new Size(1080, 1920), new Size(1080, 1080)
        };

        private CancellationTokenSource cancelSource;
        private bool closeWhenDone;

        public MainForm()
        {
            InitializeComponent();

            cboSize.Items.AddRange(new object[]
            {
                "Ngang 16:9 - 1280 x 720", "Ngang 16:9 - 1920 x 1080",
                "Dọc 9:16 - 720 x 1280", "Dọc 9:16 - 1080 x 1920", "Vuông 1:1 - 1080 x 1080"
            });
            cboSize.SelectedIndex = 0;

            LoadVoices();
            txtOutput.Text = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.MyVideos), "video.mp4");
        }

        private void LoadVoices()
        {
            cboVoice.Items.Add("(Không đọc - chỉ hiện chữ)");
            int selected = 0;
            try
            {
                List<VoiceItem> voices = SpeechEngine.GetVoices();
                foreach (VoiceItem voice in voices)
                {
                    int index = cboVoice.Items.Add(voice);
                    if (voice.IsVietnamese) selected = index;
                }
                if (selected == 0 && voices.Count > 0) selected = 1;
            }
            catch (Exception ex)
            {
                lblStatus.Text = "Không đọc được danh sách giọng: " + ex.Message;
            }
            cboVoice.SelectedIndex = selected;
        }

        private VideoOptions ReadOptions()
        {
            Size size = FrameSizes[cboSize.SelectedIndex];
            return new VideoOptions
            {
                Text = txtContent.Text,
                OutputPath = txtOutput.Text.Trim(),
                Width = size.Width,
                Height = size.Height,
                Voice = cboVoice.SelectedItem as VoiceItem,
                Rate = trkRate.Value,
                FontPercent = (int)numFont.Value,
                TextColor = btnTextColor.BackColor,
                BackColor = btnBackColor.BackColor,
                BackImagePath = txtImage.Text
            };
        }

        /// <summary>The scene the caret is in, so the preview follows what is being edited.</summary>
        private string CurrentScene()
        {
            List<string> all = SceneSplitter.Split(txtContent.Text);
            if (all.Count == 0) return "Nội dung xem trước";
            int before = SceneSplitter.Split(txtContent.Text.Substring(0, txtContent.SelectionStart)).Count;
            return all[Math.Max(0, Math.Min(all.Count, before) - 1)];
        }

        private void UpdatePreview()
        {
            if (cboSize.SelectedIndex < 0) return;
            try
            {
                using (var renderer = new SceneRenderer(ReadOptions()))
                {
                    Image old = picPreview.Image;
                    picPreview.Image = renderer.Render(CurrentScene());
                    if (old != null) old.Dispose();
                }
            }
            catch (Exception ex)
            {
                lblStatus.Text = "Không xem trước được: " + ex.Message;
            }
        }

        // Restarting the timer avoids redrawing on every key press.
        private void SettingChanged(object sender, EventArgs e)
        {
            previewTimer.Stop();
            previewTimer.Start();
        }

        private void previewTimer_Tick(object sender, EventArgs e)
        {
            previewTimer.Stop();
            UpdatePreview();
        }

        private void btnOpenText_Click(object sender, EventArgs e)
        {
            using (var dialog = new OpenFileDialog { Filter = "Văn bản (*.txt)|*.txt|Tất cả|*.*" })
            {
                if (dialog.ShowDialog(this) != DialogResult.OK) return;
                try
                {
                    // A TextBox needs CRLF line breaks.
                    string text = File.ReadAllText(dialog.FileName, Encoding.UTF8);
                    txtContent.Text = text.Replace("\r\n", "\n").Replace("\n", "\r\n");
                }
                catch (Exception ex)
                {
                    ShowError("Không mở được file: " + ex.Message);
                }
            }
        }

        private void ColorButton_Click(object sender, EventArgs e)
        {
            var button = (Button)sender;
            using (var dialog = new ColorDialog { Color = button.BackColor, FullOpen = true })
            {
                if (dialog.ShowDialog(this) != DialogResult.OK) return;
                button.BackColor = dialog.Color;
                SettingChanged(sender, e);
            }
        }

        private void btnImage_Click(object sender, EventArgs e)
        {
            using (var dialog = new OpenFileDialog { Filter = "Hình ảnh|*.jpg;*.jpeg;*.png;*.bmp" })
            {
                if (dialog.ShowDialog(this) == DialogResult.OK) txtImage.Text = dialog.FileName;
            }
        }

        private void btnClearImage_Click(object sender, EventArgs e)
        {
            txtImage.Clear();
        }

        private void btnOutput_Click(object sender, EventArgs e)
        {
            using (var dialog = new SaveFileDialog { Filter = "Video MP4|*.mp4", DefaultExt = "mp4", OverwritePrompt = false })
            {
                try { dialog.FileName = Path.GetFileName(txtOutput.Text); }
                catch (ArgumentException) { }
                if (dialog.ShowDialog(this) == DialogResult.OK) txtOutput.Text = dialog.FileName;
            }
        }

        private async void btnCreate_Click(object sender, EventArgs e)
        {
            VideoOptions options = ReadOptions();
            if (!Confirm(options)) return;

            SetBusy(true);
            cancelSource = new CancellationTokenSource();
            CancellationToken token = cancelSource.Token;
            var progress = new Progress<KeyValuePair<int, string>>(p =>
            {
                if (cancelSource == null) return; // late report after the run ended
                progressBar.Value = p.Key;
                lblStatus.Text = p.Value;
            });
            string status = "Đã xảy ra lỗi";
            try
            {
                await Task.Run(() => VideoBuilder.Build(options,
                    (percent, text) => ((IProgress<KeyValuePair<int, string>>)progress).Report(
                        new KeyValuePair<int, string>(percent, text)), token));
                progressBar.Value = 100;
                status = "Đã tạo: " + options.OutputPath;
            }
            catch (OperationCanceledException)
            {
                status = "Đã hủy";
            }
            catch (Exception ex)
            {
                if (!closeWhenDone) ShowError("Không tạo được video: " + ex.Message);
            }
            cancelSource.Dispose();
            cancelSource = null;
            if (closeWhenDone)
            {
                Close();
                return;
            }
            SetBusy(false);
            lblStatus.Text = status;
        }

        private bool Confirm(VideoOptions options)
        {
            if (SceneSplitter.Split(options.Text).Count == 0)
            {
                ShowError("Bạn chưa nhập nội dung.");
                txtContent.Focus();
                return false;
            }
            try
            {
                string folder = Path.GetDirectoryName(Path.GetFullPath(options.OutputPath));
                if (!Directory.Exists(folder)) throw new DirectoryNotFoundException("Thư mục không tồn tại.");
                if (!options.OutputPath.EndsWith(".mp4", StringComparison.OrdinalIgnoreCase))
                    throw new ArgumentException("Tên file phải có đuôi .mp4.");
            }
            catch (Exception ex)
            {
                ShowError("Đường dẫn lưu không hợp lệ: " + ex.Message);
                return false;
            }
            if (options.Voice != null && !options.Voice.IsVietnamese && LooksVietnamese(options.Text) &&
                !Ask("Giọng đang chọn không phải tiếng Việt nên sẽ đọc sai.\n\n" +
                     "Cài giọng Việt: Settings > Time & Language > Speech > Add voices > Vietnamese, rồi mở lại ứng dụng.\n\n" +
                     "Vẫn tạo video với giọng này?"))
                return false;
            return !File.Exists(options.OutputPath) || Ask("File đã tồn tại. Ghi đè?\n\n" + options.OutputPath);
        }

        private static bool LooksVietnamese(string text)
        {
            const string marks = "ăâđêôơưàảãáạằẳẵắặầẩẫấậèẻẽéẹềểễếệìỉĩíịòỏõóọồổỗốộờởỡớợùủũúụừửữứựỳỷỹýỵ";
            return text.Normalize(NormalizationForm.FormC).ToLowerInvariant().IndexOfAny(marks.ToCharArray()) >= 0;
        }

        private void btnCancel_Click(object sender, EventArgs e)
        {
            if (cancelSource != null) cancelSource.Cancel();
            btnCancel.Enabled = false;
        }

        private void btnOpenFolder_Click(object sender, EventArgs e)
        {
            string path = txtOutput.Text.Trim();
            if (File.Exists(path)) Process.Start("explorer.exe", "/select,\"" + Path.GetFullPath(path) + "\"");
            else ShowError("Chưa có video tại đường dẫn này.");
        }

        private void MainForm_FormClosing(object sender, FormClosingEventArgs e)
        {
            if (cancelSource == null) return;
            // Let the worker stop and remove its temporary file first.
            e.Cancel = true;
            closeWhenDone = true;
            cancelSource.Cancel();
        }

        private void SetBusy(bool busy)
        {
            grpContent.Enabled = grpSettings.Enabled = !busy;
            btnCreate.Enabled = btnOpenFolder.Enabled = !busy;
            btnCancel.Enabled = busy;
            progressBar.Value = 0;
        }

        private bool Ask(string message)
        {
            return MessageBox.Show(this, message, Text, MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes;
        }

        private void ShowError(string message)
        {
            MessageBox.Show(this, message, Text, MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
    }
}
