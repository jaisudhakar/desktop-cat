# Build Desktop Cat (or the Desktop Lion edition) for Windows: PyInstaller
# bundle, portable zip and (if Inno Setup is installed) an installer.  Run from anywhere:
#   powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1
#   powershell -ExecutionPolicy Bypass -File packaging\windows\build.ps1 -Edition lion
param([ValidateSet("cat", "lion")][string]$Edition = "cat")
$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $Root

$env:DESKTOP_PET_EDITION = $Edition
$App = if ($Edition -eq "lion") { "desktop-lion" } else { "desktop-cat" }
$Setup = if ($Edition -eq "lion") { "DesktopLion" } else { "DesktopCat" }

$Python = if ($env:PYTHON) { $env:PYTHON } else { "python" }
$Version = (& $Python -c "import desktop_cat; print(desktop_cat.__version__)").Trim()
Write-Host "==> $App $Version"

& $Python tools\version_info.py
if ($LASTEXITCODE -ne 0) { throw "version_info failed" }

& $Python -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller-$Edition packaging\desktop-cat.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

$Zip = "dist\${App}_${Version}_windows_x64.zip"
if (Test-Path $Zip) { Remove-Item $Zip }
Compress-Archive -Path dist\$App -DestinationPath $Zip
Write-Host "==> $Zip"

$Iscc = (Get-Command iscc.exe -ErrorAction SilentlyContinue).Source
if (-not $Iscc) {
  foreach ($p in @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe", "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe")) {
    if (Test-Path $p) { $Iscc = $p; break }
  }
}
if ($Iscc) {
  & $Iscc "/DAppVersion=$Version" "packaging\windows\$App.iss"
  if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed" }
  Write-Host "==> dist\$Setup-Setup-$Version.exe"
} else {
  Write-Warning "Inno Setup not found; skipped the installer (install it from https://jrsoftware.org/isinfo.php)."
}
