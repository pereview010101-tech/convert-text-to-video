@echo off
rem First run creates .venv and installs the packages; later runs just start the app.
cd /d "%~dp0"
if not exist .venv\installed.txt (
    python -m venv .venv || exit /b 1
    .venv\Scripts\python -m pip install -r requirements.txt || exit /b 1
    echo ok> .venv\installed.txt
)
rem Downloads any missing offline voice (about 113 MB in total, once). Does nothing when all are present.
.venv\Scripts\python -X utf8 offline_voice.py
start "" .venv\Scripts\pythonw main.py
