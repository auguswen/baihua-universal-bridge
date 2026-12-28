# 百花通用橋接：Windows 永久運行安裝（程式 D:、資料 E:、不占 F:）
# 優先用執行檔 baihua-bridge.exe（免裝 Python）；沒有 exe 才用 python -m bridge
$ErrorActionPreference = "Stop"
$Prog = "D:\AI\baihua-universal-bridge"; $Data = "E:\AI_Data\BridgeData"
New-Item -ItemType Directory -Force $Prog, $Data | Out-Null
Copy-Item -Recurse -Force "$PSScriptRoot\..\bridge" $Prog
if (Test-Path "$PSScriptRoot\..\dist\baihua-bridge.exe") {
  Copy-Item -Force "$PSScriptRoot\..\dist\baihua-bridge.exe" "$Prog\baihua-bridge.exe"
}
if (Test-Path "$PSScriptRoot\..\baihua-bridge.exe") {
  Copy-Item -Force "$PSScriptRoot\..\baihua-bridge.exe" "$Prog\baihua-bridge.exe"
}
Copy-Item -Force "$PSScriptRoot\..\config.example.json" "$Prog\config.example.json"
if (-not (Test-Path "$Prog\config.json")) { Copy-Item "$Prog\config.example.json" "$Prog\config.json" }
if (Test-Path "$Prog\baihua-bridge.exe") {
  $action = New-ScheduledTaskAction -Execute "$Prog\baihua-bridge.exe" -Argument "--data $Data --config $Prog\config.json worker" -WorkingDirectory $Prog
} else {
  $action = New-ScheduledTaskAction -Execute "python" -Argument "-m bridge --data $Data --config $Prog\config.json worker" -WorkingDirectory $Prog
}
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "BaihuaUniversalBridge" -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName "BaihuaUniversalBridge"
Write-Host "已安裝並啟動 BaihuaUniversalBridge；程式 $Prog；資料 $Data；心跳 $Data\heartbeat.json"
