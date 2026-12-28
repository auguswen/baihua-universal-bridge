# 百花通用橋接：Windows 永久運行安裝（程式 D:、資料 E:、不占 F:）
# 可在 repo 的 scripts\ 執行，也可在部署 zip 解壓根目錄執行（install-windows.ps1 與 exe 同層）
$ErrorActionPreference = "Stop"
$Prog = "D:\AI\baihua-universal-bridge"; $Data = "E:\AI_Data\BridgeData"
$Src = $PSScriptRoot
if (-not (Test-Path "$Src\baihua-bridge.exe") -and (Test-Path "$Src\..\dist\baihua-bridge.exe")) { $Src = "$Src\..\dist" }
if (-not (Test-Path "$Src\baihua-bridge.exe") -and (Test-Path "$Src\..\baihua-bridge.exe")) { $Src = "$Src\.." }
New-Item -ItemType Directory -Force $Prog, $Data | Out-Null
if ((Test-Path "$Src\baihua-bridge.exe") -and ((Resolve-Path $Src).Path -ne $Prog)) { Copy-Item -Force "$Src\baihua-bridge.exe" "$Prog\baihua-bridge.exe" }
if (Test-Path "$PSScriptRoot\..\bridge") { Copy-Item -Recurse -Force "$PSScriptRoot\..\bridge" $Prog }
# config 範本與正式設定：缺 config.json 時由範本建立（白名單不跳過）
foreach ($name in @("config.example.json","config.json")) {
  foreach ($dir in @($Src, $PSScriptRoot, "$PSScriptRoot\..")) {
    if ((Test-Path "$dir\$name") -and -not (Test-Path "$Prog\$name")) { Copy-Item "$dir\$name" "$Prog\$name"; break }
  }
}
if (-not (Test-Path "$Prog\config.json") -and (Test-Path "$Prog\config.example.json")) {
  Copy-Item "$Prog\config.example.json" "$Prog\config.json"
}
if (Test-Path "$Prog\baihua-bridge.exe") {
  $action = New-ScheduledTaskAction -Execute "$Prog\baihua-bridge.exe" -Argument "--data $Data --config $Prog\config.json worker" -WorkingDirectory $Prog
} else {
  $action = New-ScheduledTaskAction -Execute "python" -Argument "-m bridge --data $Data --config $Prog\config.json worker" -WorkingDirectory $Prog
}
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName "BaihuaUniversalBridge" -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName "BaihuaUniversalBridge"
Write-Host "已安裝並啟動 BaihuaUniversalBridge（登入常駐、失敗每分鐘重啟）；程式 $Prog；資料 $Data；心跳 $Data\heartbeat.json"
