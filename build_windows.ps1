$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (-not (Test-Path -LiteralPath '.build-venv/Scripts/python.exe')) {
    python -m venv .build-venv
    if ($LASTEXITCODE -ne 0) { throw 'Failed to create build environment' }
}
& './.build-venv/Scripts/python.exe' -m pip install 'pyinstaller==6.22.3'
if ($LASTEXITCODE -ne 0) { throw 'Failed to install PyInstaller' }
& './.build-venv/Scripts/python.exe' -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Failed to install runtime dependencies' }
$env:PYINSTALLER_CONFIG_DIR = Join-Path $PSScriptRoot 'build/pyinstaller-cache'
$taskPackage = Join-Path $PSScriptRoot 'dist/GroqAudio-v0.2-beta'
foreach ($taskTool in @('yt-dlp','ffmpeg','ffprobe','node')) {
    if (-not (Test-Path -LiteralPath (Join-Path $taskPackage ('bin/' + $taskTool + '.exe')))) {
        throw 'Portable tools missing. Run python scripts/prepare_media.py first (see README).'
    }
}
& './.build-venv/Scripts/python.exe' -m PyInstaller --noconfirm --onefile --windowed --collect-data opencc --name GroqAudio --distpath $taskPackage groq_audio.py
if ($LASTEXITCODE -ne 0) { throw 'Build failed' }
Copy-Item -LiteralPath 'V02_LOCAL_TEST.md' -Destination (Join-Path $taskPackage 'READ_ME.md') -Force
Copy-Item -LiteralPath 'THIRD_PARTY.md' -Destination $taskPackage -Force
& './.build-venv/Scripts/python.exe' scripts/prepare_notices.py
if ($LASTEXITCODE -ne 0) { throw 'Third-party notice preparation failed' }
& './.build-venv/Scripts/python.exe' scripts/package_windows.py
if ($LASTEXITCODE -ne 0) { throw 'Packaging failed' }
