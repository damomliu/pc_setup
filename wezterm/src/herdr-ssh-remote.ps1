# Herdr popup helper 共用: 找 focused pane 正在 ssh 的 host, 並以 ssh 探測遠端起點目錄與工具路徑.
# 由 herdr-yazi.ps1 與 herdr-git-graph.ps1 以 dot-source 載入; 呼叫端需先定義 Invoke-Herdr.
# 部署至 %APPDATA%\herdr\herdr-ssh-remote.ps1, 與呼叫端同目錄.
# 注意: 必須存成 UTF-8 with BOM, 否則 Windows PowerShell 5.1 會以 cp950 解析而壞掉.

# ssh 需要帶值的 option, 解析 host 時要跳過其值
$sshValueOptions = 'BbcDEeFIiJLlmOoPpQRSWw'

# 遠端 probe: $1 預設路徑, $2 工具名稱, $3 為 git 時另輸出 repo root.
# 預設路徑不存在則用 home; 工具依序找 PATH, ~/.local/bin, ~/.cargo/bin (非互動 ssh 的 PATH 可能沒有).
$remoteProbeScript = @(
    'if [ -z "$1" ] || ! cd -- "$1" 2>/dev/null; then cd || exit 1; fi'
    'printf "dir=%s\n" "$(pwd -P)"'
    'found=$(command -v -- "$2" 2>/dev/null)'
    'for candidate in "$found" "$HOME/.local/bin/$2" "$HOME/.cargo/bin/$2"; do'
    '    if [ -n "$candidate" ] && [ -f "$candidate" ] && [ -x "$candidate" ]; then printf "tool=%s\n" "$candidate"; break; fi'
    'done'
    'if [ "$3" = git ]; then printf "root=%s\n" "$(git rev-parse --show-toplevel 2>/dev/null)"; fi'
) -join "`n"

function Quote-Sh { param([string]$Text) return "'" + $Text.Replace("'", "'\''") + "'" }

# 依 Windows command line 規則 quote 單一參數, 供 ProcessStartInfo.Arguments 使用
function ConvertTo-WindowsArgument {
    param([string]$Text)
    if ($Text -and $Text -notmatch '[\s"]') { return $Text }
    return '"' + ([regex]::Replace($Text, '(\\*)"', '$1$1\"') -replace '(\\+)$', '$1$1') + '"'
}

# 將 Windows command line 拆成 argv(處理雙引號)
function Split-CommandLine {
    param([string]$CommandLine)
    return @([regex]::Matches($CommandLine, '"((?:[^"\\]|\\.)*)"|(\S+)') | ForEach-Object { if ($_.Groups[1].Success) { $_.Groups[1].Value } else { $_.Groups[2].Value } })
}

# 找 pane 的 shell 底下的 ssh.exe, 回傳 host(第一個非 option 參數); Windows 的 foreground process 只看得到 shell
function Get-SshHost {
    param([string]$Pane)
    try { $info = (Invoke-Herdr @('pane', 'process-info', '--pane', $Pane)).process_info } catch { return '' }
    $argvs = @($info.foreground_processes | Where-Object { [IO.Path]::GetFileName([string]$_.name) -eq 'ssh.exe' } | ForEach-Object { , @($_.argv) })
    if (!$argvs.Count -and $info.shell_pid) {
        $argvs = @(Get-CimInstance Win32_Process -Filter "ParentProcessId=$($info.shell_pid) AND Name='ssh.exe'" | ForEach-Object { , (Split-CommandLine $_.CommandLine) })
    }
    foreach ($argv in $argvs) {
        for ($index = 1; $index -lt $argv.Count; $index++) {
            $arg = [string]$argv[$index]
            if ($arg -eq '--') { if ($index + 1 -lt $argv.Count) { return $argv[$index + 1] } else { return '' } }
            if ($arg.StartsWith('-') -and $arg.Length -gt 1) {
                for ($position = 1; $position -lt $arg.Length; $position++) {
                    if ($sshValueOptions.Contains([string]$arg[$position])) {
                        if ($position -eq $arg.Length - 1) { $index++ }
                        break
                    }
                }
                continue
            }
            return ($arg -replace '^ssh://', '')
        }
    }
    return ''
}

# herdr server 可能早於安裝啟動, PATH 不一定是最新的, 因此解析成絕對路徑
function Get-SshPath {
    $ssh = (Get-Command ssh.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source
    if (!$ssh) { $ssh = Join-Path $env:SystemRoot 'System32\OpenSSH\ssh.exe' }
    if (!(Test-Path -LiteralPath $ssh)) { throw '找不到 ssh.exe' }
    return $ssh
}

# 以 ssh 執行 probe, 回傳 @{ Dir; Tool; Root }; Tool/Root 找不到時為空字串.
# script 以 UTF-8 無 BOM、LF 寫入 stdin; 不走 PowerShell pipeline, 避免 PS 5.1 轉碼並加 CRLF.
function Invoke-RemoteProbe {
    param([string]$HostName, [string]$Tool, [string]$DefaultPath, [switch]$GitRoot)
    $remote = 'sh -s -- ' + (Quote-Sh $DefaultPath) + ' ' + (Quote-Sh $Tool) + ' ' + $(if ($GitRoot) { 'git' } else { 'none' })
    $info = New-Object Diagnostics.ProcessStartInfo
    $info.FileName = Get-SshPath
    $info.Arguments = (@('-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5', '--', $HostName, $remote) | ForEach-Object { ConvertTo-WindowsArgument $_ }) -join ' '
    $info.UseShellExecute = $false
    $info.RedirectStandardInput = $true
    $info.RedirectStandardOutput = $true
    $info.RedirectStandardError = $true
    $info.StandardOutputEncoding = New-Object Text.UTF8Encoding($false)
    $info.StandardErrorEncoding = New-Object Text.UTF8Encoding($false)
    $process = [Diagnostics.Process]::Start($info)
    $writer = New-Object IO.StreamWriter($process.StandardInput.BaseStream, (New-Object Text.UTF8Encoding($false)))
    $writer.NewLine = "`n"
    $writer.Write($remoteProbeScript + "`n")
    $writer.Close()
    # stderr 改為非同步讀, 避免兩個 pipe 互相塞滿
    $stderrTask = $process.StandardError.ReadToEndAsync()
    $stdout = $process.StandardOutput.ReadToEnd()
    $process.WaitForExit()
    $stderr = $stderrTask.Result
    $result = @{ Dir = ''; Tool = ''; Root = '' }
    foreach ($line in ($stdout -split "`n")) {
        # PowerShell hashtable 的 key 不分大小寫, dir 會寫入 Dir
        if ($line -match '^(dir|tool|root)=(.*)$') { $result[$Matches[1]] = $Matches[2] }
    }
    if ($process.ExitCode -ne 0 -or !$result.Dir) {
        $message = ($stderr.Trim() -split "`r?`n" | Where-Object { $_ } | Select-Object -Last 1)
        if (!$message) { $message = "exit $($process.ExitCode)" }
        throw "無法連線 $HostName 或探測遠端目錄失敗: $message"
    }
    return $result
}

# 在 pane 以 ssh -t 執行遠端工具; 正常結束 (exit 0) 時關閉 pane.
# -PressKeyOnFailure: 非零結束時顯示訊息, 按任意鍵後關閉 pane (與本機 ggt 一致); 否則留在 shell 供查看錯誤.
function Get-RemoteRunCommand {
    param([string]$HostName, [string]$Start, [string]$ToolPath, [switch]$PressKeyOnFailure)
    $quote = { param($text) "'" + $text.Replace("'", "''") + "'" }
    $remote = 'cd -- ' + (Quote-Sh $Start) + ' && exec ' + (Quote-Sh $ToolPath)
    $command = '& ' + (& $quote (Get-SshPath)) + ' -t -- ' + (& $quote $HostName) + ' ' + (& $quote $remote) + '; if ($LASTEXITCODE -eq 0) { exit }'
    if ($PressKeyOnFailure) {
        $command += '; Write-Host (''' + [IO.Path]::GetFileName($ToolPath).Replace("'", "''") + ' failed (exit '' + $LASTEXITCODE + ''). Press any key to close.''); [void][Console]::ReadKey($true); exit'
    }
    return $command
}
