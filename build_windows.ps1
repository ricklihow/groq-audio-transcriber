$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.build-venv/Scripts/python.exe')) {
    python -m venv .build-venv
    if ($LASTEXITCODE -ne 0) { throw 'Failed to create build environment' }
}
& './.build-venv/Scripts/python.exe' -m pip install 'pyinstaller==6.22.3'
if ($LASTEXITCODE -ne 0) { throw 'Failed to install PyInstaller' }
$env:PYINSTALLER_CONFIG_DIR = Join-Path $PSScriptRoot 'build/pyinstaller-cache'
& './.build-venv/Scripts/python.exe' -m PyInstaller --noconfirm --onefile --windowed --name GroqAudio groq_audio.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
