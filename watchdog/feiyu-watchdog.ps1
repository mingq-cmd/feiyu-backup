# 大肥鱼看门狗：NapCat 掉线就自动重启，需要扫码就把二维码丢到桌面并弹通知
# 由计划任务 FeiyuWatchdog 每 5 分钟跑一次

$ErrorActionPreference = 'SilentlyContinue'
$root = 'C:\Users\17604\qqbot'
$napcat = Join-Path $root 'napcat2'
$log = Join-Path $root 'watchdog\watchdog.log'
$qrOut = 'C:\Users\17604\Desktop\鱼鱼登录二维码.png'
$py = 'C:\Users\17604\AppData\Local\Programs\DeepSeek Harness\resources\runtime\primary-runtime\dependencies\python\python.exe'

function Log($msg) {
  $line = "$(Get-Date -Format 'MM-dd HH:mm:ss') $msg"
  Add-Content -Path $log -Value $line -Encoding UTF8
}

function Test-Port3001 {
  return [bool](Get-NetTCPConnection -LocalPort 3001 -State Listen -ErrorAction SilentlyContinue)
}

function Start-NapCat {
  Get-Process QQ, NapCatWinBootMain -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
  Start-Sleep -Seconds 3
  $env:NAPCAT_PATCH_PACKAGE = Join-Path $napcat 'qqnt.json'
  $env:NAPCAT_LOAD_PATH = Join-Path $napcat 'loadNapCat.js'
  $env:NAPCAT_INJECT_PATH = Join-Path $napcat 'NapCatWinBootHook.dll'
  $env:NAPCAT_MAIN_PATH = Join-Path $napcat 'napcat.mjs'
  try {
    Start-Process -FilePath (Join-Path $napcat 'NapCatWinBootMain.exe') `
      -ArgumentList '"C:\Program Files\Tencent\QQNT\QQ.exe"', ('"' + (Join-Path $napcat 'NapCatWinBootHook.dll') + '"') `
      -WorkingDirectory $napcat -WindowStyle Hidden -ErrorAction Stop
    Log '已拉起 NapCat'
  } catch {
    Log "拉起失败: $($_.Exception.Message)"
  }
  Start-Sleep -Seconds 35
}

function Get-LoginState {
  try {
    $cfg = Get-Content (Join-Path $napcat 'config\webui.json') -Raw -Encoding UTF8 | ConvertFrom-Json
    $sha = [Security.Cryptography.SHA256]::Create()
    $hash = (($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes("$($cfg.token).napcat"))) | ForEach-Object { $_.ToString('x2') }) -join ''
    $cred = (Invoke-RestMethod 'http://127.0.0.1:6099/api/auth/login' -Method Post -ContentType 'application/json' -Body (@{ hash = $hash } | ConvertTo-Json) -TimeoutSec 8).data.Credential
    $h = @{ Authorization = "Bearer $cred" }
    $st = (Invoke-RestMethod 'http://127.0.0.1:6099/api/QQLogin/CheckLoginStatus' -Method Post -Headers $h -TimeoutSec 8).data
    if (-not $st.isLogin) {
      try { Invoke-RestMethod 'http://127.0.0.1:6099/api/QQLogin/RefreshQRcode' -Method Post -Headers $h -TimeoutSec 12 | Out-Null } catch {}
      Start-Sleep -Seconds 2
      $st = (Invoke-RestMethod 'http://127.0.0.1:6099/api/QQLogin/CheckLoginStatus' -Method Post -Headers $h -TimeoutSec 8).data
    }
    return $st
  } catch {
    return $null
  }
}

function Notify($title, $text) {
  try {
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
    $xml = @"
<toast><visual><binding template="ToastGeneric"><text>$title</text><text>$text</text></visual></toast>
"@
    $doc = New-Object Windows.Data.Xml.Dom.XmlDocument
    $doc.LoadXml($xml)
    $toast = New-Object Windows.UI.Notifications.ToastNotification $doc
    [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('大肥鱼').Show($toast)
  } catch {
    try {
      Add-Type -AssemblyName System.Windows.Forms
      $n = New-Object System.Windows.Forms.NotifyIcon
      $n.Icon = [System.Drawing.SystemIcons]::Information
      $n.Visible = $true
      $n.ShowBalloonTip(8000, $title, $text, [System.Windows.Forms.ToolTipIcon]::Info)
    } catch {}
  }
}

# 1. 端口不通 → 重启
if (-not (Test-Port3001)) {
  Log '3001 不在听，准备重启 NapCat'
  Start-NapCat
  if (Test-Port3001) { Log '重启后 3001 恢复' } else { Log '重启后 3001 仍不通' }
}

# 2. 端口通了但没登录 → 出二维码
if (Test-Port3001) {
  $st = Get-LoginState
  if ($null -ne $st -and -not $st.isLogin) {
    Log "未登录，phase=$($st.loginPhase)"
    if ($st.qrcodeurl) {
      & $py -c "import qrcode,sys;qrcode.make(sys.argv[1]).save(sys.argv[2])" "$($st.qrcodeurl)" "$qrOut" 2>$null
      if (Test-Path $qrOut) {
        Log "二维码已写到 $qrOut"
        Notify '大肥鱼掉线了' '扫码登录：桌面「鱼鱼登录二维码.png」'
      }
    }
  } elseif ($null -ne $st -and $st.isLogin) {
    # 正常，不写日志免得刷屏
  }
}
