# 確認後關閉同一 Herdr tab 裡的其他 panes。
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$binary = $env:HERDR_BIN_PATH
$workspace = $env:HERDR_ACTIVE_WORKSPACE_ID
$tab = $env:HERDR_ACTIVE_TAB_ID
$keep = $env:HERDR_ACTIVE_PANE_ID

function Invoke-Herdr {
    param([string[]]$Arguments)
    $output = & $binary @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw ($output -join "`n") }
    $data = ($output -join "`n") | ConvertFrom-Json
    if ($data.error) { throw ($data.error.message) }
    if ($null -eq $data.result) { throw 'Herdr 未回傳結果。' }
    return $data.result
}

function Get-TabPanes {
    $result = Invoke-Herdr @('pane', 'list', '--workspace', $workspace)
    $panes = @($result.panes | Where-Object {
        $_.workspace_id -ceq $workspace -and $_.tab_id -ceq $tab
    })
    if ($panes.pane_id -cnotcontains $keep) { throw '無法確認要保留的 pane 仍在原 tab。' }
    return $panes
}

$savedControlC = [Console]::TreatControlCAsInput
$closed = 0
try {
    [Console]::TreatControlCAsInput = $true
    $esc = [char]27
    Write-Host "${esc}[1;96m關閉 herdr tab 的其他 panes${esc}[0m"
    if (!$binary -or !$workspace -or !$tab -or !$keep) { throw '缺少 Herdr popup 的 tab 或 pane 資訊。' }
    $panes = @(Get-TabPanes)
    $expected = @($panes.pane_id)
    $targets = @($expected | Where-Object { $_ -cne $keep } | Sort-Object)
    if (!$targets.Count) {
        Write-Host '沒有其他 panes 可關閉。按任意鍵離開。'
        $null = [Console]::ReadKey($true)
        return
    }

    $name = ([string]($panes | Where-Object pane_id -CEQ $keep).label -replace '[\x00-\x1f\x7f-\x9f]', ' ').Trim()
    $label = if ($name) { " ($name)" } else { '' }
    Write-Host "保留 $keep$label"
    Write-Host ('將關閉 ' + ($targets -join ', '))
    Write-Host '[Y/O] 關閉, 其他鍵取消' -NoNewline
    $key = [Console]::ReadKey($true)
    $disallowed = [ConsoleModifiers]::Control -bor [ConsoleModifiers]::Alt
    if (($key.Modifiers -band $disallowed) -or [string]$key.KeyChar -notin @('y', 'o')) { return }

    foreach ($target in $targets) {
        $live = @((Get-TabPanes).pane_id)
        if ($live.Count -ne $expected.Count -or @($live | Where-Object { $_ -cnotin $expected }).Count) {
            throw 'Pane 清單已變動，請重開 popup。'
        }
        $null = Invoke-Herdr @('pane', 'close', $target)
        $closed++
        $expected = @($expected | Where-Object { $_ -cne $target })
    }
} catch {
    Write-Host "`r${esc}[2K操作已停止。已確認關閉 $closed 個 panes。"
    Write-Host $_.Exception.Message
    Write-Host '按任意鍵離開。'
    $null = [Console]::ReadKey($true)
} finally {
    [Console]::TreatControlCAsInput = $savedControlC
}
