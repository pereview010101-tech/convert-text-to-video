namespace ConvertTextToVideo
{
    partial class MainForm
    {
        private System.ComponentModel.IContainer components = null;

        protected override void Dispose(bool disposing)
        {
            if (disposing && (components != null))
            {
                components.Dispose();
            }
            base.Dispose(disposing);
        }

        #region Windows Form Designer generated code

        private void InitializeComponent()
        {
            this.components = new System.ComponentModel.Container();
            this.previewTimer = new System.Windows.Forms.Timer(this.components);
            this.grpContent = new System.Windows.Forms.GroupBox();
            this.txtContent = new System.Windows.Forms.TextBox();
            this.lblHint = new System.Windows.Forms.Label();
            this.btnOpenText = new System.Windows.Forms.Button();
            this.grpPreview = new System.Windows.Forms.GroupBox();
            this.picPreview = new System.Windows.Forms.PictureBox();
            this.grpSettings = new System.Windows.Forms.GroupBox();
            this.lblSize = new System.Windows.Forms.Label();
            this.cboSize = new System.Windows.Forms.ComboBox();
            this.lblVoice = new System.Windows.Forms.Label();
            this.cboVoice = new System.Windows.Forms.ComboBox();
            this.lblRate = new System.Windows.Forms.Label();
            this.trkRate = new System.Windows.Forms.TrackBar();
            this.lblFont = new System.Windows.Forms.Label();
            this.numFont = new System.Windows.Forms.NumericUpDown();
            this.lblColors = new System.Windows.Forms.Label();
            this.btnTextColor = new System.Windows.Forms.Button();
            this.btnBackColor = new System.Windows.Forms.Button();
            this.lblImage = new System.Windows.Forms.Label();
            this.txtImage = new System.Windows.Forms.TextBox();
            this.btnImage = new System.Windows.Forms.Button();
            this.btnClearImage = new System.Windows.Forms.Button();
            this.lblOutput = new System.Windows.Forms.Label();
            this.txtOutput = new System.Windows.Forms.TextBox();
            this.btnOutput = new System.Windows.Forms.Button();
            this.progressBar = new System.Windows.Forms.ProgressBar();
            this.lblStatus = new System.Windows.Forms.Label();
            this.btnCreate = new System.Windows.Forms.Button();
            this.btnCancel = new System.Windows.Forms.Button();
            this.btnOpenFolder = new System.Windows.Forms.Button();
            this.grpContent.SuspendLayout();
            this.grpPreview.SuspendLayout();
            ((System.ComponentModel.ISupportInitialize)(this.picPreview)).BeginInit();
            this.grpSettings.SuspendLayout();
            ((System.ComponentModel.ISupportInitialize)(this.trkRate)).BeginInit();
            ((System.ComponentModel.ISupportInitialize)(this.numFont)).BeginInit();
            this.SuspendLayout();
            //
            // previewTimer
            //
            this.previewTimer.Interval = 300;
            this.previewTimer.Tick += new System.EventHandler(this.previewTimer_Tick);
            //
            // grpContent
            //
            this.grpContent.Anchor = ((System.Windows.Forms.AnchorStyles)((((System.Windows.Forms.AnchorStyles.Top | System.Windows.Forms.AnchorStyles.Bottom)
            | System.Windows.Forms.AnchorStyles.Left)
            | System.Windows.Forms.AnchorStyles.Right)));
            this.grpContent.Controls.Add(this.txtContent);
            this.grpContent.Controls.Add(this.lblHint);
            this.grpContent.Controls.Add(this.btnOpenText);
            this.grpContent.Location = new System.Drawing.Point(12, 12);
            this.grpContent.Name = "grpContent";
            this.grpContent.Size = new System.Drawing.Size(500, 532);
            this.grpContent.TabIndex = 0;
            this.grpContent.TabStop = false;
            this.grpContent.Text = "Nội dung";
            //
            // txtContent
            //
            this.txtContent.AcceptsReturn = true;
            this.txtContent.Anchor = ((System.Windows.Forms.AnchorStyles)((((System.Windows.Forms.AnchorStyles.Top | System.Windows.Forms.AnchorStyles.Bottom)
            | System.Windows.Forms.AnchorStyles.Left)
            | System.Windows.Forms.AnchorStyles.Right)));
            this.txtContent.Font = new System.Drawing.Font("Segoe UI", 11F);
            this.txtContent.Location = new System.Drawing.Point(12, 26);
            this.txtContent.MaxLength = 0;
            this.txtContent.Multiline = true;
            this.txtContent.Name = "txtContent";
            this.txtContent.ScrollBars = System.Windows.Forms.ScrollBars.Vertical;
            this.txtContent.Size = new System.Drawing.Size(476, 456);
            this.txtContent.TabIndex = 0;
            this.txtContent.TextChanged += new System.EventHandler(this.SettingChanged);
            this.txtContent.Click += new System.EventHandler(this.SettingChanged);
            //
            // lblHint
            //
            this.lblHint.Anchor = ((System.Windows.Forms.AnchorStyles)((System.Windows.Forms.AnchorStyles.Bottom | System.Windows.Forms.AnchorStyles.Left)));
            this.lblHint.AutoSize = true;
            this.lblHint.ForeColor = System.Drawing.SystemColors.GrayText;
            this.lblHint.Location = new System.Drawing.Point(9, 499);
            this.lblHint.Name = "lblHint";
            this.lblHint.TabIndex = 1;
            this.lblHint.Text = "Mỗi câu hoặc mỗi dòng là một cảnh.";
            //
            // btnOpenText
            //
            this.btnOpenText.Anchor = ((System.Windows.Forms.AnchorStyles)((System.Windows.Forms.AnchorStyles.Bottom | System.Windows.Forms.AnchorStyles.Right)));
            this.btnOpenText.Location = new System.Drawing.Point(368, 491);
            this.btnOpenText.Name = "btnOpenText";
            this.btnOpenText.Size = new System.Drawing.Size(120, 30);
            this.btnOpenText.TabIndex = 2;
            this.btnOpenText.Text = "Mở file .txt...";
            this.btnOpenText.UseVisualStyleBackColor = true;
            this.btnOpenText.Click += new System.EventHandler(this.btnOpenText_Click);
            //
            // grpPreview
            //
            this.grpPreview.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Top | System.Windows.Forms.AnchorStyles.Bottom)
            | System.Windows.Forms.AnchorStyles.Right)));
            this.grpPreview.Controls.Add(this.picPreview);
            this.grpPreview.Location = new System.Drawing.Point(524, 12);
            this.grpPreview.Name = "grpPreview";
            this.grpPreview.Padding = new System.Windows.Forms.Padding(8);
            this.grpPreview.Size = new System.Drawing.Size(424, 256);
            this.grpPreview.TabIndex = 1;
            this.grpPreview.TabStop = false;
            this.grpPreview.Text = "Xem trước";
            //
            // picPreview
            //
            this.picPreview.BackColor = System.Drawing.Color.Black;
            this.picPreview.Dock = System.Windows.Forms.DockStyle.Fill;
            this.picPreview.Location = new System.Drawing.Point(8, 24);
            this.picPreview.Name = "picPreview";
            this.picPreview.Size = new System.Drawing.Size(408, 224);
            this.picPreview.SizeMode = System.Windows.Forms.PictureBoxSizeMode.Zoom;
            this.picPreview.TabIndex = 0;
            this.picPreview.TabStop = false;
            //
            // grpSettings
            //
            this.grpSettings.Anchor = ((System.Windows.Forms.AnchorStyles)((System.Windows.Forms.AnchorStyles.Bottom | System.Windows.Forms.AnchorStyles.Right)));
            this.grpSettings.Controls.Add(this.lblSize);
            this.grpSettings.Controls.Add(this.cboSize);
            this.grpSettings.Controls.Add(this.lblVoice);
            this.grpSettings.Controls.Add(this.cboVoice);
            this.grpSettings.Controls.Add(this.lblRate);
            this.grpSettings.Controls.Add(this.trkRate);
            this.grpSettings.Controls.Add(this.lblFont);
            this.grpSettings.Controls.Add(this.numFont);
            this.grpSettings.Controls.Add(this.lblColors);
            this.grpSettings.Controls.Add(this.btnTextColor);
            this.grpSettings.Controls.Add(this.btnBackColor);
            this.grpSettings.Controls.Add(this.lblImage);
            this.grpSettings.Controls.Add(this.txtImage);
            this.grpSettings.Controls.Add(this.btnImage);
            this.grpSettings.Controls.Add(this.btnClearImage);
            this.grpSettings.Controls.Add(this.lblOutput);
            this.grpSettings.Controls.Add(this.txtOutput);
            this.grpSettings.Controls.Add(this.btnOutput);
            this.grpSettings.Location = new System.Drawing.Point(524, 276);
            this.grpSettings.Name = "grpSettings";
            this.grpSettings.Size = new System.Drawing.Size(424, 268);
            this.grpSettings.TabIndex = 2;
            this.grpSettings.TabStop = false;
            this.grpSettings.Text = "Tùy chọn";
            //
            // lblSize
            //
            this.lblSize.AutoSize = true;
            this.lblSize.Location = new System.Drawing.Point(12, 29);
            this.lblSize.Name = "lblSize";
            this.lblSize.TabIndex = 0;
            this.lblSize.Text = "Khung hình";
            //
            // cboSize
            //
            this.cboSize.DropDownStyle = System.Windows.Forms.ComboBoxStyle.DropDownList;
            this.cboSize.Location = new System.Drawing.Point(110, 26);
            this.cboSize.Name = "cboSize";
            this.cboSize.Size = new System.Drawing.Size(302, 23);
            this.cboSize.TabIndex = 1;
            this.cboSize.SelectedIndexChanged += new System.EventHandler(this.SettingChanged);
            //
            // lblVoice
            //
            this.lblVoice.AutoSize = true;
            this.lblVoice.Location = new System.Drawing.Point(12, 62);
            this.lblVoice.Name = "lblVoice";
            this.lblVoice.TabIndex = 2;
            this.lblVoice.Text = "Giọng đọc";
            //
            // cboVoice
            //
            this.cboVoice.DropDownStyle = System.Windows.Forms.ComboBoxStyle.DropDownList;
            this.cboVoice.Location = new System.Drawing.Point(110, 59);
            this.cboVoice.Name = "cboVoice";
            this.cboVoice.Size = new System.Drawing.Size(302, 23);
            this.cboVoice.TabIndex = 3;
            //
            // lblRate
            //
            this.lblRate.AutoSize = true;
            this.lblRate.Location = new System.Drawing.Point(12, 97);
            this.lblRate.Name = "lblRate";
            this.lblRate.TabIndex = 4;
            this.lblRate.Text = "Tốc độ đọc";
            //
            // trkRate
            //
            this.trkRate.AutoSize = false;
            this.trkRate.Location = new System.Drawing.Point(104, 92);
            this.trkRate.Minimum = -10;
            this.trkRate.Name = "trkRate";
            this.trkRate.Size = new System.Drawing.Size(314, 32);
            this.trkRate.TabIndex = 5;
            //
            // lblFont
            //
            this.lblFont.AutoSize = true;
            this.lblFont.Location = new System.Drawing.Point(12, 134);
            this.lblFont.Name = "lblFont";
            this.lblFont.TabIndex = 6;
            this.lblFont.Text = "Cỡ chữ (%)";
            //
            // numFont
            //
            this.numFont.Location = new System.Drawing.Point(110, 132);
            this.numFont.Maximum = new decimal(new int[] { 20, 0, 0, 0 });
            this.numFont.Minimum = new decimal(new int[] { 3, 0, 0, 0 });
            this.numFont.Name = "numFont";
            this.numFont.Size = new System.Drawing.Size(60, 23);
            this.numFont.TabIndex = 7;
            this.numFont.Value = new decimal(new int[] { 8, 0, 0, 0 });
            this.numFont.ValueChanged += new System.EventHandler(this.SettingChanged);
            //
            // lblColors
            //
            this.lblColors.AutoSize = true;
            this.lblColors.Location = new System.Drawing.Point(188, 134);
            this.lblColors.Name = "lblColors";
            this.lblColors.TabIndex = 8;
            this.lblColors.Text = "Màu";
            //
            // btnTextColor
            //
            this.btnTextColor.BackColor = System.Drawing.Color.White;
            this.btnTextColor.FlatStyle = System.Windows.Forms.FlatStyle.Flat;
            this.btnTextColor.ForeColor = System.Drawing.Color.Gray;
            this.btnTextColor.Location = new System.Drawing.Point(226, 129);
            this.btnTextColor.Name = "btnTextColor";
            this.btnTextColor.Size = new System.Drawing.Size(90, 28);
            this.btnTextColor.TabIndex = 9;
            this.btnTextColor.Text = "Chữ";
            this.btnTextColor.UseVisualStyleBackColor = false;
            this.btnTextColor.Click += new System.EventHandler(this.ColorButton_Click);
            //
            // btnBackColor
            //
            this.btnBackColor.BackColor = System.Drawing.Color.FromArgb(((int)(((byte)(24)))), ((int)(((byte)(44)))), ((int)(((byte)(84)))));
            this.btnBackColor.FlatStyle = System.Windows.Forms.FlatStyle.Flat;
            this.btnBackColor.ForeColor = System.Drawing.Color.Gray;
            this.btnBackColor.Location = new System.Drawing.Point(322, 129);
            this.btnBackColor.Name = "btnBackColor";
            this.btnBackColor.Size = new System.Drawing.Size(90, 28);
            this.btnBackColor.TabIndex = 10;
            this.btnBackColor.Text = "Nền";
            this.btnBackColor.UseVisualStyleBackColor = false;
            this.btnBackColor.Click += new System.EventHandler(this.ColorButton_Click);
            //
            // lblImage
            //
            this.lblImage.AutoSize = true;
            this.lblImage.Location = new System.Drawing.Point(12, 175);
            this.lblImage.Name = "lblImage";
            this.lblImage.TabIndex = 11;
            this.lblImage.Text = "Ảnh nền";
            //
            // txtImage
            //
            this.txtImage.Location = new System.Drawing.Point(110, 172);
            this.txtImage.Name = "txtImage";
            this.txtImage.ReadOnly = true;
            this.txtImage.Size = new System.Drawing.Size(184, 23);
            this.txtImage.TabIndex = 12;
            this.txtImage.TextChanged += new System.EventHandler(this.SettingChanged);
            //
            // btnImage
            //
            this.btnImage.Location = new System.Drawing.Point(300, 170);
            this.btnImage.Name = "btnImage";
            this.btnImage.Size = new System.Drawing.Size(60, 27);
            this.btnImage.TabIndex = 13;
            this.btnImage.Text = "Chọn...";
            this.btnImage.UseVisualStyleBackColor = true;
            this.btnImage.Click += new System.EventHandler(this.btnImage_Click);
            //
            // btnClearImage
            //
            this.btnClearImage.Location = new System.Drawing.Point(364, 170);
            this.btnClearImage.Name = "btnClearImage";
            this.btnClearImage.Size = new System.Drawing.Size(48, 27);
            this.btnClearImage.TabIndex = 14;
            this.btnClearImage.Text = "Bỏ";
            this.btnClearImage.UseVisualStyleBackColor = true;
            this.btnClearImage.Click += new System.EventHandler(this.btnClearImage_Click);
            //
            // lblOutput
            //
            this.lblOutput.AutoSize = true;
            this.lblOutput.Location = new System.Drawing.Point(12, 215);
            this.lblOutput.Name = "lblOutput";
            this.lblOutput.TabIndex = 15;
            this.lblOutput.Text = "Lưu vào";
            //
            // txtOutput
            //
            this.txtOutput.Location = new System.Drawing.Point(110, 212);
            this.txtOutput.Name = "txtOutput";
            this.txtOutput.Size = new System.Drawing.Size(234, 23);
            this.txtOutput.TabIndex = 16;
            //
            // btnOutput
            //
            this.btnOutput.Location = new System.Drawing.Point(350, 210);
            this.btnOutput.Name = "btnOutput";
            this.btnOutput.Size = new System.Drawing.Size(62, 27);
            this.btnOutput.TabIndex = 17;
            this.btnOutput.Text = "Chọn...";
            this.btnOutput.UseVisualStyleBackColor = true;
            this.btnOutput.Click += new System.EventHandler(this.btnOutput_Click);
            //
            // progressBar
            //
            this.progressBar.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Bottom | System.Windows.Forms.AnchorStyles.Left)
            | System.Windows.Forms.AnchorStyles.Right)));
            this.progressBar.Location = new System.Drawing.Point(12, 556);
            this.progressBar.Name = "progressBar";
            this.progressBar.Size = new System.Drawing.Size(500, 18);
            this.progressBar.TabIndex = 3;
            //
            // lblStatus
            //
            this.lblStatus.Anchor = ((System.Windows.Forms.AnchorStyles)(((System.Windows.Forms.AnchorStyles.Bottom | System.Windows.Forms.AnchorStyles.Left)
            | System.Windows.Forms.AnchorStyles.Right)));
            this.lblStatus.AutoEllipsis = true;
            this.lblStatus.Location = new System.Drawing.Point(12, 578);
            this.lblStatus.Name = "lblStatus";
            this.lblStatus.Size = new System.Drawing.Size(500, 18);
            this.lblStatus.TabIndex = 4;
            this.lblStatus.Text = "Sẵn sàng";
            //
            // btnCreate
            //
            this.btnCreate.Anchor = ((System.Windows.Forms.AnchorStyles)((System.Windows.Forms.AnchorStyles.Bottom | System.Windows.Forms.AnchorStyles.Right)));
            this.btnCreate.Font = new System.Drawing.Font("Segoe UI", 9F, System.Drawing.FontStyle.Bold);
            this.btnCreate.Location = new System.Drawing.Point(524, 556);
            this.btnCreate.Name = "btnCreate";
            this.btnCreate.Size = new System.Drawing.Size(180, 38);
            this.btnCreate.TabIndex = 5;
            this.btnCreate.Text = "Tạo video";
            this.btnCreate.UseVisualStyleBackColor = true;
            this.btnCreate.Click += new System.EventHandler(this.btnCreate_Click);
            //
            // btnCancel
            //
            this.btnCancel.Anchor = ((System.Windows.Forms.AnchorStyles)((System.Windows.Forms.AnchorStyles.Bottom | System.Windows.Forms.AnchorStyles.Right)));
            this.btnCancel.Enabled = false;
            this.btnCancel.Location = new System.Drawing.Point(712, 556);
            this.btnCancel.Name = "btnCancel";
            this.btnCancel.Size = new System.Drawing.Size(90, 38);
            this.btnCancel.TabIndex = 6;
            this.btnCancel.Text = "Hủy";
            this.btnCancel.UseVisualStyleBackColor = true;
            this.btnCancel.Click += new System.EventHandler(this.btnCancel_Click);
            //
            // btnOpenFolder
            //
            this.btnOpenFolder.Anchor = ((System.Windows.Forms.AnchorStyles)((System.Windows.Forms.AnchorStyles.Bottom | System.Windows.Forms.AnchorStyles.Right)));
            this.btnOpenFolder.Location = new System.Drawing.Point(810, 556);
            this.btnOpenFolder.Name = "btnOpenFolder";
            this.btnOpenFolder.Size = new System.Drawing.Size(138, 38);
            this.btnOpenFolder.TabIndex = 7;
            this.btnOpenFolder.Text = "Mở thư mục";
            this.btnOpenFolder.UseVisualStyleBackColor = true;
            this.btnOpenFolder.Click += new System.EventHandler(this.btnOpenFolder_Click);
            //
            // MainForm
            //
            this.AutoScaleDimensions = new System.Drawing.SizeF(96F, 96F);
            this.AutoScaleMode = System.Windows.Forms.AutoScaleMode.Dpi;
            this.ClientSize = new System.Drawing.Size(960, 606);
            this.Controls.Add(this.grpContent);
            this.Controls.Add(this.grpPreview);
            this.Controls.Add(this.grpSettings);
            this.Controls.Add(this.progressBar);
            this.Controls.Add(this.lblStatus);
            this.Controls.Add(this.btnCreate);
            this.Controls.Add(this.btnCancel);
            this.Controls.Add(this.btnOpenFolder);
            this.Font = new System.Drawing.Font("Segoe UI", 9F);
            this.MinimumSize = new System.Drawing.Size(860, 600);
            this.Name = "MainForm";
            this.StartPosition = System.Windows.Forms.FormStartPosition.CenterScreen;
            this.Text = "Chuyển văn bản thành video";
            this.FormClosing += new System.Windows.Forms.FormClosingEventHandler(this.MainForm_FormClosing);
            this.grpContent.ResumeLayout(false);
            this.grpContent.PerformLayout();
            this.grpPreview.ResumeLayout(false);
            ((System.ComponentModel.ISupportInitialize)(this.picPreview)).EndInit();
            this.grpSettings.ResumeLayout(false);
            this.grpSettings.PerformLayout();
            ((System.ComponentModel.ISupportInitialize)(this.trkRate)).EndInit();
            ((System.ComponentModel.ISupportInitialize)(this.numFont)).EndInit();
            this.ResumeLayout(false);
        }

        #endregion

        private System.Windows.Forms.Timer previewTimer;
        private System.Windows.Forms.GroupBox grpContent;
        private System.Windows.Forms.TextBox txtContent;
        private System.Windows.Forms.Label lblHint;
        private System.Windows.Forms.Button btnOpenText;
        private System.Windows.Forms.GroupBox grpPreview;
        private System.Windows.Forms.PictureBox picPreview;
        private System.Windows.Forms.GroupBox grpSettings;
        private System.Windows.Forms.Label lblSize;
        private System.Windows.Forms.ComboBox cboSize;
        private System.Windows.Forms.Label lblVoice;
        private System.Windows.Forms.ComboBox cboVoice;
        private System.Windows.Forms.Label lblRate;
        private System.Windows.Forms.TrackBar trkRate;
        private System.Windows.Forms.Label lblFont;
        private System.Windows.Forms.NumericUpDown numFont;
        private System.Windows.Forms.Label lblColors;
        private System.Windows.Forms.Button btnTextColor;
        private System.Windows.Forms.Button btnBackColor;
        private System.Windows.Forms.Label lblImage;
        private System.Windows.Forms.TextBox txtImage;
        private System.Windows.Forms.Button btnImage;
        private System.Windows.Forms.Button btnClearImage;
        private System.Windows.Forms.Label lblOutput;
        private System.Windows.Forms.TextBox txtOutput;
        private System.Windows.Forms.Button btnOutput;
        private System.Windows.Forms.ProgressBar progressBar;
        private System.Windows.Forms.Label lblStatus;
        private System.Windows.Forms.Button btnCreate;
        private System.Windows.Forms.Button btnCancel;
        private System.Windows.Forms.Button btnOpenFolder;
    }
}
