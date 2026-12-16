# Fetch the free tool layer on Windows, into a tools directory OUTSIDE the repo.
# Binaries are never committed; this script is how a fresh machine gets them.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File scripts\fetch-tools.ps1 [-Pro] [-Only forma|godot|blender]
#   $env:TOOLS_DIR = "C:\path\to\tools"; .\scripts\fetch-tools.ps1
#
# Lite = Forma/Sculta (npm, ~2 MB) + Godot (official release zip)
# Pro  = Lite + Blender (official Windows zip, ~1.3 GB installed)
# Unity/Unreal are optional user-installed add-ons and are never fetched here.
#
# NOTE: written 2026-12-16 alongside fetch-tools.sh; NOT yet run on Windows.
# Pinned versions verified on Linux that day (see docs/BUNDLES.md).
param(
    [switch]$Pro,
    [ValidateSet("", "forma", "godot", "blender")]
    [string]$Only = ""
)
$ErrorActionPreference = "Stop"

$GodotVersion   = if ($env:GODOT_VERSION)   { $env:GODOT_VERSION }   else { "4.8-stable" }
$FormaPackage   = if ($env:FORMA_PACKAGE)   { $env:FORMA_PACKAGE }   else { "sculta-3d@0.4.7" }
$BlenderVersion = if ($env:BLENDER_VERSION) { $env:BLENDER_VERSION } else { "5.3.1" }
$ToolsDir       = if ($env:TOOLS_DIR)       { $env:TOOLS_DIR }       else { Join-Path $HOME "workspace\tools" }

function Want($Name) { return ($Only -eq "" -or $Only -eq $Name) }

New-Item -ItemType Directory -Force -Path $ToolsDir | Out-Null
Write-Host "tools dir: $ToolsDir (pro: $Pro, only: $Only)"

if (Want "forma") {
    Write-Host "== Forma/Sculta ($FormaPackage) via npm =="
    if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
        throw "npm not found; install Node.js first"
    }
    $FormaDir = Join-Path $ToolsDir "forma"
    New-Item -ItemType Directory -Force -Path $FormaDir | Out-Null
    Push-Location $FormaDir
    try {
        if (-not (Test-Path "package.json")) { npm init -y | Out-Null }
        npm install $FormaPackage
        & ".\node_modules\.bin\sculta-3d.cmd" version
    } finally { Pop-Location }
}

if (Want "godot") {
    Write-Host "== Godot $GodotVersion (official GitHub release) =="
    $GodotDir = Join-Path $ToolsDir "godot"
    New-Item -ItemType Directory -Force -Path $GodotDir | Out-Null
    $Asset = "Godot_v${GodotVersion}_win64.exe.zip"
    $Url = "https://github.com/godotengine/godot/releases/download/$GodotVersion/$Asset"
    $Zip = Join-Path $GodotDir $Asset
    Invoke-WebRequest -Uri $Url -OutFile $Zip
    Expand-Archive -Path $Zip -DestinationPath $GodotDir -Force
    $Bin = Get-ChildItem $GodotDir -Filter "Godot_v*.exe" | Select-Object -First 1
    if ($Bin) { & $Bin.FullName --version }
}

if ($Pro -and (Want "blender")) {
    Write-Host "== Blender $BlenderVersion (Pro desktop, ~1.3 GB installed) =="
    $MajorMinor = ($BlenderVersion -split "\.")[0..1] -join "."
    $Asset = "blender-$BlenderVersion-windows-x64.zip"
    $Url = "https://download.blender.org/release/Blender$MajorMinor/$Asset"
    $Zip = Join-Path $ToolsDir $Asset
    Invoke-WebRequest -Uri $Url -OutFile $Zip
    Expand-Archive -Path $Zip -DestinationPath $ToolsDir -Force
    & (Join-Path $ToolsDir "blender-$BlenderVersion-windows-x64\blender.exe") --version |
        Select-Object -First 1
}

Write-Host "done. Verify with: python -c `"from tools import detect_tools; [print(v.to_dict()) for v in detect_tools().values()]`""
