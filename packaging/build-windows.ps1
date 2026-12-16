# Build the Windows Lite EXE. Run ON WINDOWS (PowerShell), from repo root:
#   powershell -ExecutionPolicy Bypass -File packaging\build-windows.ps1
# UNVERIFIED until someone runs this on Windows and launches the EXE.
$ErrorActionPreference = "Stop"
python -m pip install --upgrade pyinstaller   # free, one-time
python -m PyInstaller --clean --noconfirm packaging\higgsfield-connector.spec
Write-Host "Built: dist\higgsfield-connector.exe"
Write-Host "Verify: run it, open http://127.0.0.1:8765/ , check /api/health"
