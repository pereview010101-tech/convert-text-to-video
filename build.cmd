@echo off
rem Builds with the compiler that ships with Windows; no Visual Studio needed.
"%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\MSBuild.exe" "%~dp0src\ConvertTextToVideo.csproj" /nologo /v:minimal /p:Configuration=Release /p:Platform=x64
if errorlevel 1 exit /b 1
echo.
echo OK: %~dp0bin\Release\ConvertTextToVideo.exe
