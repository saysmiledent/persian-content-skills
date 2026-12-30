@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PIP_DISABLE_PIP_VERSION_CHECK=1"
set "V=%LOCALAPPDATA%\SayVoice\runtime312"
if exist "%V%\Scripts\python.exe" goto install
py -3.12 -c "import struct; assert struct.calcsize('P')==8" >nul 2>&1
if errorlevel 1 goto missing
py -3.12 -m venv "%V%" || goto fail
:install
if exist "%V%\sayvoice-v2.ok" goto launch
echo Installing local CPU runtime. Keep this window open.
"%V%\Scripts\python.exe" -m pip install --upgrade pip || goto fail
"%V%\Scripts\python.exe" -m pip install torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cpu || goto fail
"%V%\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
"%V%\Scripts\python.exe" -c "import voice, app; from chatterbox.mtl_tts import ChatterboxMultilingualTTS" || goto fail
echo OK>"%V%\sayvoice-v2.ok"
:launch
"%V%\Scripts\python.exe" app.py
if errorlevel 1 goto fail
exit /b
:missing
echo Install Python 3.12 x64 with the Python Launcher from python.org, then run again.
echo https://www.python.org/downloads/release/python-31210/
pause
exit /b 1
:fail
echo Could not start SayVoice. Review the error above.
pause
exit /b 1
