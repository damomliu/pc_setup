param(
    [string]$DefaultPath = '',
    [ValidateSet('split', 'tab')][string]$Target = 'split'
)
# Herdr popup: 在右側 split(-Target tab 則為新 tab)開 Yazi. focused pane 正在 ssh 時以 ssh -t 直接執行遠端 yazi
# (起點為 -DefaultPath, 遠端不存在則 home; 遠端沒有 yazi 時顯示訊息), 否則開本機 cwd.
# 部署至 %APPDATA%\herdr\herdr-yazi.ps1, 與 herdr-ssh-remote.ps1 同目錄; 本機需要 yazi.
# 注意: 必須存成 UTF-8 with BOM, 否則 Windows PowerShell 5.1 會以 cp950 解析而壞掉.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$OutputEncoding = [Console]::OutputEncoding
$binary = $env:HERDR_BIN_PATH
$pane = $env:HERDR_ACTIVE_PANE_ID
$popupTitle = '開啟 Yazi'
$esc = [char]27
$savedControlC = [Console]::TreatControlCAsInput
. (Join-Path $PSScriptRoot 'herdr-ssh-remote.ps1')
. (Join-Path $PSScriptRoot 'herdr-recording-focus.ps1')

function Get-PopupHeader {
    return $esc + '[H' + $esc + '[2J' + $esc + '[1;96m' + (Fit-Line $popupTitle ([Math]::Max(1, [Console]::WindowWidth - 1))) + $esc + '[0m' + "`r`n`r`n"
}
function Invoke-Herdr {
    param([string[]]$Arguments)
    $output = & $binary @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw ($output -join "`n") }
    $data = ($output -join "`n") | ConvertFrom-Json
    if ($data.error) { throw ($data.error | ConvertTo-Json -Compress) }
    return $data.result
}
function Fit-Line {
    param([string]$Text, [int]$Width)
    $Text = [regex]::Replace($Text, '[\x00-\x1f\x7f-\x9f]', ' ')
    $builder = New-Object Text.StringBuilder
    $used = 0
    $elements = [Globalization.StringInfo]::GetTextElementEnumerator($Text)
    while ($elements.MoveNext()) {
        $element = $elements.GetTextElement()
        $code = [char]::ConvertToUtf32($element, 0)
        $size = 1
        if (($code -ge 0x1100 -and $code -le 0x115f) -or ($code -ge 0x2e80 -and $code -le 0xa4cf) -or ($code -ge 0xac00 -and $code -le 0xd7a3) -or ($code -ge 0xf900 -and $code -le 0xfaff) -or ($code -ge 0xfe10 -and $code -le 0xfe6f) -or ($code -ge 0xff01 -and $code -le 0xff60) -or ($code -ge 0xffe0 -and $code -le 0xffe6) -or $code -ge 0x1f000) { $size = 2 }
        if ($used + $size -gt $Width) { break }
        $null = $builder.Append($element)
        $used += $size
    }
    return $builder.ToString()
}
function Get-Width { return [Math]::Max(1, [Console]::WindowWidth - 1) }
function Clear-Popup { [Console]::Write((Get-PopupHeader)) }
# 在右側 split 或新 tab 開 pane, 回傳 pane ID 與錄影狀態
function New-YaziPane {
    if ($Target -eq 'tab') {
        $arguments = @('tab', 'create', '--cwd', $HOME)
        if ($env:HERDR_ACTIVE_WORKSPACE_ID) { $arguments += @('--workspace', $env:HERDR_ACTIVE_WORKSPACE_ID) }
        return (Invoke-HerdrTabCreate $arguments)
    }
    $created = Invoke-Herdr @('pane', 'split', '--pane', $pane, '--direction', 'right', '--cwd', $HOME, '--focus')
    return @{ PaneId = $created.pane.pane_id; Recording = $false }
}
function Invoke-PaneRun {
    param([string]$PaneId, [string]$Command)
    $output = & $binary pane run $PaneId $Command 2>&1
    if ($LASTEXITCODE -ne 0) { throw ($output -join "`n") }
}
# 在新 pane 執行本機 Yazi, 正常退出後關閉該 pane
function Open-Yazi {
    param([string]$Root)
    # herdr server 可能早於 yazi 安裝啟動, 新 pane 的 PATH 不一定有 yazi, 因此用絕對路徑
    $yazi = (Get-Command yazi -ErrorAction SilentlyContinue).Source
    if (!$yazi) { $yazi = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\yazi.exe' }
    if (!(Test-Path $yazi)) { throw '找不到 yazi, 請先安裝: winget install --id sxyazi.yazi -e' }
    # 不用 --cwd Root: 先在 home 開 pane 再 cd
    $newPane = New-YaziPane
    $quote = { param($text) "'" + $text.Replace("'", "''") + "'" }
    # Windows 的 pane cwd 來自 prompt 送出的 OSC 9;9; yazi 在同一行啟動, prompt 不會重畫, 因此先自行送出
    $command = 'Set-Location -LiteralPath ' + (& $quote $Root) + '; if ($?) { [Console]::Write([char]27 + '']9;9;'' + $PWD.ProviderPath + [char]27 + ''\''); & ' + (& $quote $yazi) + '; if ($? -and $LASTEXITCODE -eq 0) { exit } }'
    # Yazi 在 Windows 需要 file.exe 判斷 MIME; herdr server 的環境可能沒有 YAZI_FILE_ONE, 改用 Git for Windows 內附的 file.exe
    $file = Join-Path $env:ProgramFiles 'Git\usr\bin\file.exe'
    if (!$env:YAZI_FILE_ONE -and (Test-Path $file)) { $command = '$env:YAZI_FILE_ONE = ' + (& $quote $file) + '; ' + $command }
    Invoke-PaneRun $newPane.PaneId $command
    if ($newPane.Recording) { Show-HerdrRecordingNotice }
}
function Open-Browser {
    $hostName = Get-SshHost $pane
    if (!$hostName) {
        $cwd = ((Invoke-Herdr @('pane', 'list')).panes | Where-Object { $_.pane_id -eq $pane } | Select-Object -First 1).cwd
        if (!$cwd) { $cwd = $HOME }
        Open-Yazi $cwd
        return
    }
    Clear-Popup
    [Console]::Write("host: $hostName`r`n檢查遠端 ...`r`n")
    $probe = Invoke-RemoteProbe -HostName $hostName -Tool 'yazi' -DefaultPath $DefaultPath
    if (!$probe.Tool) { throw "遠端 $hostName 找不到 yazi" }
    $newPane = New-YaziPane
    Invoke-PaneRun $newPane.PaneId (Get-RemoteRunCommand $hostName $probe.Dir $probe.Tool)
    if ($newPane.Recording) { Show-HerdrRecordingNotice }
}
try {
    [Console]::TreatControlCAsInput = $true
    [Console]::Write($esc + '[?1049h' + $esc + '[?25l')
    if (!$binary -or !$pane) { throw 'Missing Herdr popup context.' }
    Open-Browser
} catch {
    Clear-Popup
    [Console]::WriteLine((Fit-Line ("失敗： $_") (Get-Width)))
    [Console]::Write('按 Esc 或 Enter 關閉。')
    do { $key = [Console]::ReadKey($true) } while ($key.Key -ne 'Escape' -and $key.Key -ne 'Enter')
    exit 1
} finally {
    [Console]::Write($esc + '[0m' + $esc + '[?25h' + $esc + '[?1049l')
    [Console]::TreatControlCAsInput = $savedControlC
}
