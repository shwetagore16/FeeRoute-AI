@echo off
pushd "%~dp0.."
if not exist ".venv\Scripts\pythonw.exe" (
    echo Install FeeRoute's Python environment before connecting Gmail.
    pause
    popd
    exit /b 1
)
start "FeeRoute Gmail setup" ".venv\Scripts\pythonw.exe" -m scripts.configure_gmail
popd
