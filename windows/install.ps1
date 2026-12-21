# Stream Clipper - Windows installer. Run it with "Install Stream Clipper.bat" (double-click).
# Safe by design: everything comes from official sources only -
#   winget (Microsoft's package manager): uv (Python installer, by Astral) and ffmpeg (Gyan's official build)
#   PyPI: the Python packages, pinned to exact versions (windows\requirements-win.txt)
#   download.pytorch.org: PyTorch for NVIDIA cards (only if you choose "No game music")
#   huggingface.co (official model pages): Whisper and Demucs models
# Nothing is installed system-wide except uv and ffmpeg; Python and every package live in this folder (.venv).
# It never signs in to anything and never changes security settings.

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Links = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links"
$env:PATH = "$Links;$env:USERPROFILE\.local\bin;$env:PATH"
$env:PYTHONUTF8 = "1"

function Step($t) { Write-Host ""; Write-Host "== $t" -ForegroundColor Cyan }
function Fail($t) { Write-Host ""; Write-Host "Setup stopped: $t" -ForegroundColor Red; Read-Host "Press Enter to close"; exit 1 }
function Have($cmd) { return [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }

Write-Host "Stream Clipper setup" -ForegroundColor Green
Write-Host "Folder: $Root"

# 1. winget (comes with Windows 10/11 as "App Installer")
Step "1/6  Checking winget"
if (-not (Have "winget")) { Fail "winget is missing. Install 'App Installer' from the Microsoft Store, then run this again." }

# 2. uv (installs Python inside this folder) and ffmpeg
Step "2/6  Installing uv and ffmpeg (official winget packages)"
if (-not (Have "uv")) {
    winget install --id astral-sh.uv -e --silent --accept-source-agreements --accept-package-agreements
    $env:PATH = "$Links;$env:PATH"
}
if (-not (Have "uv")) { Fail "uv did not install. Restart the computer and run this again." }
if (-not (Have "ffmpeg")) {
    winget install --id Gyan.FFmpeg -e --silent --accept-source-agreements --accept-package-agreements
    $env:PATH = "$Links;$env:PATH"
}
if (-not (Have "ffmpeg")) { Fail "ffmpeg did not install. Restart the computer and run this again." }

# 3. Python 3.13 + the app's packages, all inside .venv
Step "3/6  Setting up Python and the app's packages"
uv python install 3.13
if (-not (Test-Path ".venv\Scripts\python.exe")) { uv venv .venv --python 3.13 }
$Py = Join-Path $Root ".venv\Scripts\python.exe"
uv pip install --python $Py -r windows\requirements-win.txt
if ($LASTEXITCODE -ne 0) { Fail "the Python packages did not install (see the messages above)." }

# 4. Optional: "No game music"
Step "4/6  Optional: 'No game music' switch (about 2 GB)"
$music = Read-Host "Install it? (y/n)"
if ($music -match "^[yY]") {
    $nvidia = Have "nvidia-smi"
    if ($nvidia) {
        Write-Host "NVIDIA graphics card found: installing the GPU version of PyTorch."
        uv pip install --python $Py torch --index-url https://download.pytorch.org/whl/cu128
        if ($LASTEXITCODE -ne 0) { uv pip install --python $Py torch }
    } else {
        uv pip install --python $Py torch
    }
    uv pip install --python $Py -r windows\requirements-music.txt
}

# 5. Models (once, about 2 GB; the hub checks every file's checksum)
Step "5/6  Downloading the AI models (Whisper, and Demucs if chosen)"
& $Py -X utf8 clipper.py models
if ($LASTEXITCODE -ne 0) { Write-Host "Some models didn't download now - they will on first use." -ForegroundColor Yellow }

# 6. Claude Code (you sign in yourself) + shortcuts + health check
Step "6/6  Claude Code, shortcuts and a health check"
if (-not (Have "claude")) {
    Write-Host "Claude Code isn't installed. It picks and edits the clips."
    $c = Read-Host "Install it now from Anthropic's official installer (claude.ai/install.ps1)? (y/n)"
    if ($c -match "^[yY]") {
        Invoke-RestMethod https://claude.ai/install.ps1 | Invoke-Expression
        $env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"
    }
}
if (Have "claude") { Write-Host "Claude Code found. Sign in once in Stream Clipper: Settings > Connect Claude." }
else { Write-Host "Without Claude Code, clips are picked by loudness and chat only. Install it later from claude.com/claude-code." -ForegroundColor Yellow }

# Shortcuts: open the app with NO console window (pythonw), on the Desktop and in the Start menu
$Pyw = Join-Path $Root ".venv\Scripts\pythonw.exe"
$shell = New-Object -ComObject WScript.Shell
foreach ($dir in @([Environment]::GetFolderPath("Desktop"), (Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"))) {
    $lnk = $shell.CreateShortcut((Join-Path $dir "Stream Clipper.lnk"))
    $lnk.TargetPath = $Pyw
    $lnk.Arguments = "-X utf8 `"$Root\clipper.py`" app"
    $lnk.WorkingDirectory = $Root
    $ico = Join-Path $Root "windows\stream-clipper.ico"
    if (Test-Path $ico) { $lnk.IconLocation = $ico }
    $lnk.Description = "Stream Clipper"
    $lnk.Save()
}

# Your own Mac-access shortcut (Desktop only): same app, plus a browser on your Mac on the same home Wi-Fi can use it
# after pairing with the code shown on this computer's dashboard. The first time, Windows Firewall asks: Allow,
# with "Private networks" ticked only.
$lnk = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath("Desktop")) "Stream Clipper (Mac access).lnk"))
$lnk.TargetPath = $Pyw
$lnk.Arguments = "-X utf8 `"$Root\clipper.py`" app --lan"
$lnk.WorkingDirectory = $Root
$lnk.Description = "Stream Clipper - also usable from your Mac on the home Wi-Fi"
$lnk.Save()

& $Py -X utf8 clipper.py check
Write-Host ""
Write-Host "Done! Open 'Stream Clipper' from your Desktop or Start menu." -ForegroundColor Green
Write-Host "It runs in the background (no window) and opens http://localhost:8765 in your browser."
Read-Host "Press Enter to close"
