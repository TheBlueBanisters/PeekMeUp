# Build standalone PeekMeUp.exe with embedded custom icon and assets
$ErrorActionPreference = "Stop"
$pyi = if (Test-Path ".\.venv\Scripts\pyinstaller.exe") { ".\.venv\Scripts\pyinstaller.exe" } else { "pyinstaller" }

& $pyi `
  --noconfirm `
  --clean `
  --onefile `
  --windowed `
  --name PeekMeUp `
  --icon "assets\logo.ico" `
  --add-data "assets;assets" `
  main.py

Write-Host "`nBuild complete: dist\PeekMeUp.exe" -ForegroundColor Green
