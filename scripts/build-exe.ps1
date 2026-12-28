# 百花通用橋接：打包 Windows 執行檔（免裝 Python）
# 用法（repo 目錄）：powershell -ExecutionPolicy Bypass -File scripts\build-exe.ps1
$ErrorActionPreference = "Stop"
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root
python -m pip install --upgrade pyinstaller
python -m PyInstaller --onefile --clean --name baihua-bridge bridge_exe.py
$Exe = Join-Path $Root "dist\baihua-bridge.exe"
if (-not (Test-Path $Exe)) { throw "打包失敗：找不到 $Exe" }
$Hash = (Get-FileHash $Exe -Algorithm SHA256).Hash.ToLower()
Write-Host "執行檔：$Exe"
Write-Host "SHA256：$Hash"
