# WhisperKey one-shot installer.
#   git clone https://github.com/<you>/whisperkey && cd whisperkey && .\install.ps1
# Optional: .\install.ps1 -AutoStart   (also registers it to start with Windows)
param(
    [switch]$AutoStart
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "== WhisperKey installer ==" -ForegroundColor Cyan

# --- 1. Find Python 3.10+ ---------------------------------------------------
$python = $null
foreach ($candidate in @("py -3.12", "py -3.11", "py -3.10", "python")) {
    try {
        $ver = Invoke-Expression "$candidate --version" 2>$null
        if ($ver -match "Python 3\.(1[0-9])") { $python = $candidate; break }
    } catch {}
}
if (-not $python) {
    Write-Host "Python 3.10+ not found. Install it from https://python.org (check 'Add to PATH')." -ForegroundColor Red
    exit 1
}
Write-Host "Using $((Invoke-Expression "$python --version"))"

# --- 2. Virtual env + dependencies -------------------------------------------
if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..."
    Invoke-Expression "$python -m venv .venv"
}
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip -q

$hasNvidia = $false
try { $null = & nvidia-smi -L 2>$null; if ($LASTEXITCODE -eq 0) { $hasNvidia = $true } } catch {}
if ($hasNvidia) {
    Write-Host "NVIDIA GPU detected - installing with CUDA acceleration (large download, one time)..."
    & ".\.venv\Scripts\pip.exe" install -e ".[cuda]" -q
} else {
    Write-Host "No NVIDIA GPU detected - installing CPU-only (use the 'base' or 'small' model)..."
    & ".\.venv\Scripts\pip.exe" install -e "." -q
}

# --- 3. Ollama (optional but recommended) ------------------------------------
$ollamaUp = $false
try {
    $null = Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -UseBasicParsing -TimeoutSec 3
    $ollamaUp = $true
} catch {}
if ($ollamaUp) {
    Write-Host "Ollama detected - pulling the cleanup model (qwen2.5:3b, ~2 GB, one time)..."
    ollama pull qwen2.5:3b
} else {
    Write-Host "Ollama not running. WhisperKey works without it (raw transcripts, no cleanup)." -ForegroundColor Yellow
    Write-Host "For formatted output: install from https://ollama.com, then run: ollama pull qwen2.5:3b" -ForegroundColor Yellow
}

# --- 4. Optional autostart ----------------------------------------------------
if ($AutoStart) {
    $startup = [Environment]::GetFolderPath("Startup")
    $ws = New-Object -ComObject WScript.Shell
    $s = $ws.CreateShortcut((Join-Path $startup "WhisperKey.lnk"))
    $s.TargetPath = (Resolve-Path ".\.venv\Scripts\pythonw.exe").Path
    $s.Arguments = "-m whisperkey"
    $s.WorkingDirectory = $PSScriptRoot
    $s.Description = "WhisperKey voice dictation"
    $s.Save()
    Write-Host "Registered to start with Windows."
}

Write-Host ""
Write-Host "Done! Start WhisperKey with run.bat (tray icon appears)." -ForegroundColor Green
Write-Host "Hold Right Ctrl, speak, release - text is typed at your cursor."
Write-Host "First dictation downloads the Whisper model (~460 MB, one time)."
