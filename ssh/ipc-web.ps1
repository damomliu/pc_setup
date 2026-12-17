# IPC 設備網頁 SSH tunnel: 選機種 -> 主機名 -> 設備 IP -> 背景 ssh -N -> 開預設 browser.
# MCM-204: 1690X -> <ip>:80, 另轉 6166 -> <ip>:6166 (登入 API 固定打 127.0.0.1:6166, 同時只能一台).
# Edge-3 : 1700X -> <ip>:443.
# 相容 PowerShell 7 與 Windows PowerShell 5.1.

$ErrorActionPreference = 'Stop'

$Models = @{
    '1' = @{ Name = 'MCM-204'; Base = 16900; Remote = 80;  Scheme = 'http';  IpPrefix = '169.254.1.'; ApiPort = 6166 }
    '2' = @{ Name = 'Edge-3';  Base = 17000; Remote = 443; Scheme = 'https'; IpPrefix = '192.168.1.'; ApiPort = $null }
}
$ReadyTimeoutSec = 30

$conns = New-Object System.Collections.ArrayList
$pending = $null

function Test-PortListening([int]$Port, [int]$OwnerPid = 0) {
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    if ($OwnerPid -eq 0) { return ($listeners.Count -gt 0) }
    return (@($listeners | Where-Object { $_.OwningProcess -eq $OwnerPid }).Count -gt 0)
}

function Stop-Tunnel($Process) {
    if ($null -eq $Process) { return }
    try {
        if (-not $Process.HasExited) {
            Stop-Process -Id $Process.Id -Force -ErrorAction SilentlyContinue
            $null = $Process.WaitForExit(5000)
        }
    } catch { }
}

function Get-FreePort([int]$Base) {
    $used = @($conns | ForEach-Object { $_.Port })
    for ($x = 1; $x -le 9; $x++) {
        $p = $Base + $x
        if ($used -contains $p) { continue }
        if (Test-PortListening $p) { continue }
        return $p
    }
    return $null
}

# 回傳 $true (帶 forwarding) / $false / $null (查詢失敗).
function Test-HostHasForwarding([string]$HostName) {
    # PS 5.1 在 Stop 模式下 native stderr 會變成 terminating error, 這裡改為 Continue
    $ErrorActionPreference = 'Continue'
    $cfg = & ssh -G -T $HostName 2>$null
    if ($LASTEXITCODE -ne 0) { return $null }
    return (@($cfg | Where-Object { $_ -match '^(localforward|remoteforward|dynamicforward) ' }).Count -gt 0)
}

function Resolve-Ip([string]$Text, [string]$Prefix) {
    $t = $Text.Trim()
    if ($t -match '^\d{1,3}$') { $t = $Prefix + $t }
    $ip = $null
    if ([System.Net.IPAddress]::TryParse($t, [ref]$ip) -and $t -match '^\d{1,3}(\.\d{1,3}){3}$') { return $t }
    return $null
}

function Show-Conns {
    Write-Host ''
    if ($conns.Count -eq 0) {
        Write-Host '  (目前沒有連線)' -ForegroundColor DarkGray
        return
    }
    for ($i = 0; $i -lt $conns.Count; $i++) {
        $c = $conns[$i]
        $extra = ''
        if ($c.ApiPort) { $extra = " (+$($c.ApiPort))" }
        Write-Host ("  [{0}] {1,-8} {2,-20} {3,-15} {4}{5}" -f ($i + 1), $c.Model, $c.Host, $c.Ip, $c.Url, $extra)
    }
}

function Remove-DeadConns {
    foreach ($c in @($conns)) {
        if ($c.Process.HasExited) {
            Write-Host ("  [斷線] {0} {1} {2} 已結束, 移除" -f $c.Model, $c.Host, $c.Ip) -ForegroundColor Yellow
            $conns.Remove($c)
        }
    }
}

# 編號為清單位置 (1 起算); 沒給編號時, 只有一個連線就直接用它, 否則再詢問.
function Resolve-Conn([string]$Num, [string]$Action) {
    if ($conns.Count -eq 0) { Write-Host '  沒有連線' -ForegroundColor Yellow; return $null }
    if (-not $Num) {
        if ($conns.Count -eq 1) { return $conns[0] }
        $Num = (Read-Host "  要$Action 哪一個編號").Trim()
    }
    $n = 0
    if ([int]::TryParse($Num, [ref]$n) -and $n -ge 1 -and $n -le $conns.Count) { return $conns[$n - 1] }
    Write-Host "  編號 $Num 不存在" -ForegroundColor Yellow
    return $null
}

# 讀主選單指令: Ctrl+N / Ctrl+Q 按下即生效 (回傳 'new' / 'quit'), 其他文字按 Enter 送出.
function Read-MenuCommand([string]$Prompt) {
    Write-Host -NoNewline $Prompt
    if ([Console]::IsInputRedirected) {
        # 測試用: piped 輸入以 ^N / ^Q 代表 Ctrl+N / Ctrl+Q
        $line = Read-Host
        if ($null -eq $line) { return 'quit' }
        $line = $line.Trim()
        if ($line -eq '^N') { return 'new' }
        if ($line -eq '^Q') { return 'quit' }
        return $line.ToLower()
    }
    $buf = ''
    while ($true) {
        $k = [Console]::ReadKey($true)
        if ($k.Modifiers -band [ConsoleModifiers]::Control) {
            if ($k.Key -eq [ConsoleKey]::N) { Write-Host '^N'; return 'new' }
            if ($k.Key -eq [ConsoleKey]::Q) { Write-Host '^Q'; return 'quit' }
            continue
        }
        if ($k.Key -eq [ConsoleKey]::Enter) { Write-Host ''; return $buf.Trim().ToLower() }
        if ($k.Key -eq [ConsoleKey]::Backspace) {
            if ($buf.Length -gt 0) { $buf = $buf.Substring(0, $buf.Length - 1); Write-Host -NoNewline "`b `b" }
            continue
        }
        if ($k.KeyChar -and -not [char]::IsControl($k.KeyChar)) {
            $buf += $k.KeyChar
            Write-Host -NoNewline $k.KeyChar
        }
    }
}

function New-Conn {
    Write-Host '  機種: 1) MCM-204  2) Edge-3'
    $m = $Models[(Read-Host '  選擇').Trim()]
    if ($null -eq $m) { Write-Host '  無效的機種' -ForegroundColor Yellow; return }

    $hostName = (Read-Host '  遠端主機名 (如 ctsp-acd-2610)').Trim()
    if (-not $hostName) { Write-Host '  主機名不可空白' -ForegroundColor Yellow; return }
    $fwd = Test-HostHasForwarding $hostName
    if ($null -eq $fwd) { Write-Host "  ssh -G $hostName 查詢設定失敗" -ForegroundColor Yellow; return }
    if ($fwd) {
        Write-Host "  '$hostName' 的 ssh config 帶有 forwarding, 會和腳本的轉發疊加; 請改用沒有 forwarding 的 alias (如 adlink) 或實際主機名" -ForegroundColor Yellow
        return
    }

    $ip = Resolve-Ip (Read-Host "  設備 IP ($($m.IpPrefix)X, 可只輸入最後一碼)") $m.IpPrefix
    if (-not $ip) { Write-Host '  無效的 IP' -ForegroundColor Yellow; return }

    if ($m.ApiPort) {
        $old = $conns | Where-Object { $_.ApiPort -eq $m.ApiPort } | Select-Object -First 1
        if ($old) {
            $ans = Read-Host "  本機 $($m.ApiPort) 已被 $($old.Host) $($old.Ip) 使用, 先中斷舊的再建立? [y/N]"
            if ($ans.Trim() -notmatch '^[yY]') { return }
            Stop-Tunnel $old.Process
            $conns.Remove($old)
        }
        if (Test-PortListening $m.ApiPort) {
            Write-Host "  本機 $($m.ApiPort) 已被其他程式占用 (例如手動跑的 ssh adlink-web), 請先關閉" -ForegroundColor Yellow
            return
        }
    }

    $port = Get-FreePort $m.Base
    if (-not $port) { Write-Host "  $($m.Base + 1)~$($m.Base + 9) 都已占用" -ForegroundColor Yellow; return }

    $sshArgs = @('-N', '-o', 'ExitOnForwardFailure=yes', '-o', 'ServerAliveInterval=30',
        '-L', "${port}:${ip}:$($m.Remote)")
    $ports = @($port)
    if ($m.ApiPort) {
        $sshArgs += @('-L', "$($m.ApiPort):${ip}:$($m.ApiPort)")
        $ports += $m.ApiPort
    }
    $sshArgs += $hostName

    Write-Host "  ssh $($sshArgs -join ' ')" -ForegroundColor DarkGray
    $proc = Start-Process ssh -ArgumentList $sshArgs -NoNewWindow -PassThru
    $script:pending = $proc
    $null = $proc.Handle  # 先取 handle, 否則結束後讀不到 ExitCode

    $deadline = (Get-Date).AddSeconds($ReadyTimeoutSec)
    $ready = $false
    while ((Get-Date) -lt $deadline) {
        if ($proc.HasExited) { break }
        $ready = $true
        foreach ($p in $ports) {
            if (-not (Test-PortListening $p $proc.Id)) { $ready = $false; break }
        }
        if ($ready) { break }
        Start-Sleep -Milliseconds 300
    }

    if (-not $ready) {
        if ($proc.HasExited) {
            Write-Host "  ssh 已結束 (exit $($proc.ExitCode)), 連線失敗" -ForegroundColor Red
        } else {
            Write-Host "  等待 $ReadyTimeoutSec 秒仍未就緒, 中斷" -ForegroundColor Red
            Stop-Tunnel $proc
        }
        $script:pending = $null
        return
    }

    $url = "$($m.Scheme)://127.0.0.1:$port"
    $c = [pscustomobject]@{
        Model = $m.Name; Host = $hostName; Ip = $ip
        Port = $port; ApiPort = $m.ApiPort; Process = $proc; Url = $url
    }
    $null = $conns.Add($c)
    $script:pending = $null
    Write-Host "  已連線: $url" -ForegroundColor Green
    Start-Process $url
}

try {
    while ($true) {
        Remove-DeadConns
        Show-Conns
        $cmd = Read-MenuCommand "`n  Ctrl+N 新增  d[x] 中斷  o[x] 開 browser  Ctrl+Q 退出 > "
        if ($cmd -eq 'quit') { return }
        if ($cmd -eq 'new') {
            # 單次新增失敗只回到選單, 不要中止腳本而清掉其他連線
            try { New-Conn } catch {
                Write-Host "  新增失敗: $($_.Exception.Message)" -ForegroundColor Red
                Stop-Tunnel $pending
                $pending = $null
            }
        } elseif ($cmd -match '^([do])\s*(\d*)$') {
            $isOpen = ($Matches[1] -eq 'o')
            $action = '中斷'
            if ($isOpen) { $action = '開啟' }
            $c = Resolve-Conn $Matches[2] $action
            if ($c -and $isOpen) {
                Start-Process $c.Url
            } elseif ($c) {
                Stop-Tunnel $c.Process
                $conns.Remove($c)
                Write-Host "  已中斷 $($c.Model) $($c.Host) $($c.Ip)"
            }
        } elseif ($cmd) {
            Write-Host "  不認得的指令: $cmd" -ForegroundColor Yellow
        }
    }
} finally {
    Stop-Tunnel $pending
    foreach ($c in @($conns)) { Stop-Tunnel $c.Process }
    Write-Host '  已中斷所有連線'
}
