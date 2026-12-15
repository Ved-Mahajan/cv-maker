# Build Windows x64 portable .zip and Inno Setup .exe installer.
#   pwsh -File packaging/build_windows.ps1
$ErrorActionPreference = "Stop"

$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $Root

$Py = if ($env:PYTHON) { $env:PYTHON } else { "python" }
$VenvPy = Join-Path $Root ".venv\Scripts\python.exe"
$VenvPip = Join-Path $Root ".venv\Scripts\pip.exe"
$VenvPyInstaller = Join-Path $Root ".venv\Scripts\pyinstaller.exe"

if (-not (Test-Path $VenvPy)) {
    & $Py -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Failed to create virtual environment" }
}

$DistDir = Join-Path $Root "dist\cv-maker"
$ExePath = Join-Path $DistDir "cv-maker.exe"

if (($env:SKIP_PYINSTALLER -ne "1") -or (-not (Test-Path $ExePath))) {
    & $VenvPip install -q --upgrade pip
    & $VenvPip install -q . pyinstaller pillow
    if ($LASTEXITCODE -ne 0) { throw "Failed to install packaging dependencies" }

    $IcoPath = Join-Path $Root "packaging\cv-maker.ico"
    if (-not (Test-Path $IcoPath)) {
        & $VenvPy (Join-Path $Root "packaging\make_icon.py")
        if ($LASTEXITCODE -ne 0) { throw "Failed to generate Windows .ico icon" }
    }

    if (Test-Path (Join-Path $Root "build")) { Remove-Item -Recurse -Force (Join-Path $Root "build") }
    if (Test-Path $DistDir) { Remove-Item -Recurse -Force $DistDir }

    & $VenvPyInstaller --noconfirm --clean --distpath (Join-Path $Root "dist") --workpath (Join-Path $Root "build") (Join-Path $Root "packaging\cv-maker.spec")
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller build failed" }
}

if (-not (Test-Path $ExePath)) {
    throw "Expected Windows executable not found at $ExePath"
}

# Safety: verify no personal data leaked into the bundle.
$LeakPatterns = @("profile.yaml", "settings.json", "secrets.json", "photo.*", "signature.*")
$Leaks = Get-ChildItem -Path $DistDir -Recurse -File -Include $LeakPatterns
if ($Leaks) {
    $LeakList = ($Leaks | ForEach-Object { $_.FullName }) -join "`n"
    throw "ERROR: user data found in bundle:`n$LeakList"
}

# Headless smoke-test (Typst PDF compilation + Qt6/QML load check).
$PrevQpa = $env:QT_QPA_PLATFORM
$env:QT_QPA_PLATFORM = "offscreen"
$SelftestPdf = Join-Path ([System.IO.Path]::GetTempPath()) "selftest_win_$PID.pdf"
try {
    & $ExePath --selftest $SelftestPdf
    if ($LASTEXITCODE -ne 0) {
        throw "Windows binary selftest failed with exit code $LASTEXITCODE"
    }
} finally {
    Remove-Item -Force -ErrorAction SilentlyContinue $SelftestPdf
    $env:QT_QPA_PLATFORM = $PrevQpa
}

$Version = (& $VenvPy -c "import cv_maker; print(cv_maker.__version__)").Trim()

# 1. Portable ZIP bundle
$ZipOut = Join-Path $Root "CV_Maker-$Version-windows-x64.zip"
if (Test-Path $ZipOut) { Remove-Item -Force $ZipOut }
Compress-Archive -Path (Join-Path $DistDir "*") -DestinationPath $ZipOut -Force
Write-Host "Built: $ZipOut"

# 2. Inno Setup installer (.exe)
$Iscc = $null
$IsccCmd = Get-Command "iscc.exe" -ErrorAction SilentlyContinue
if ($IsccCmd) {
    $Iscc = $IsccCmd.Source
} else {
    $Candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:ProgramFiles "Inno Setup 6\ISCC.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Inno Setup 6\ISCC.exe")
    )
    foreach ($Cand in $Candidates) {
        if ($Cand -and (Test-Path $Cand)) {
            $Iscc = $Cand
            break
        }
    }
}

if ($Iscc) {
    $SetupOut = Join-Path $Root "CV_Maker-$Version-windows-x64-setup.exe"
    if (Test-Path $SetupOut) { Remove-Item -Force $SetupOut }
    & $Iscc "/DMyAppVersion=$Version" "/DRepoRoot=$Root" (Join-Path $Root "packaging\windows_installer.iss")
    if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed" }
    Write-Host "Built: $SetupOut"
} elseif ($env:REQUIRE_INNO -eq "1") {
    throw "Inno Setup (iscc.exe) not found, and REQUIRE_INNO=1 was set."
} else {
    Write-Warning "Inno Setup (iscc.exe) not found; skipped .exe installer (portable .zip was built)."
}
