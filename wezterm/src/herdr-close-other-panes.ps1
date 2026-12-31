# 確認後關閉同一 Herdr tab 裡的其他 panes, 也可同時關閉同 workspace 的其他 tabs。
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$binary = $env:HERDR_BIN_PATH
$workspace = $env:HERDR_ACTIVE_WORKSPACE_ID
$tab = $env:HERDR_ACTIVE_TAB_ID
$keep = $env:HERDR_ACTIVE_PANE_ID
$esc = [char]27
$statusColors = [ordered]@{ blocked = "${esc}[1;91m"; working = "${esc}[1;93m" }

function Invoke-Herdr {
    param([string[]]$Arguments)
    $output = & $binary @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw ($output -join "`n") }
    $data = ($output -join "`n") | ConvertFrom-Json
    if ($data.error) { throw ($data.error.message) }
    if ($null -eq $data.result) { throw 'Herdr 未回傳結果。' }
    return $data.result
}

function Get-WorkspacePanes {
    $result = Invoke-Herdr @('pane', 'list', '--workspace', $workspace)
    $panes = @($result.panes | Where-Object { $_.workspace_id -ceq $workspace })
    if (!@($panes | Where-Object { $_.pane_id -ceq $keep -and $_.tab_id -ceq $tab }).Count) {
        throw '無法確認要保留的 pane 仍在原 tab。'
    }
    return $panes
}

function Get-ElementWidth {
    param([string]$Element)
    $code = [char]::ConvertToUtf32($Element, 0)
    if (($code -ge 0x1100 -and $code -le 0x115f) -or ($code -ge 0x2e80 -and $code -le 0xa4cf) -or ($code -ge 0xac00 -and $code -le 0xd7a3) -or ($code -ge 0xf900 -and $code -le 0xfaff) -or ($code -ge 0xfe10 -and $code -le 0xfe6f) -or ($code -ge 0xff01 -and $code -le 0xff60) -or ($code -ge 0xffe0 -and $code -le 0xffe6) -or $code -ge 0x1f000) { return 2 }
    return 1
}

function Get-TextWidth {
    param([string]$Text)
    $used = 0
    $elements = [Globalization.StringInfo]::GetTextElementEnumerator($Text)
    while ($elements.MoveNext()) { $used += Get-ElementWidth $elements.GetTextElement() }
    return $used
}

function Limit-Text {
    param([string]$Text, [int]$Width)
    $builder = New-Object Text.StringBuilder
    $used = 0
    $elements = [Globalization.StringInfo]::GetTextElementEnumerator($Text)
    while ($elements.MoveNext()) {
        $element = $elements.GetTextElement()
        $used += Get-ElementWidth $element
        if ($used -gt $Width) { break }
        $null = $builder.Append($element)
    }
    return $builder.ToString()
}

function Get-CleanText {
    param([string]$Text)
    return ($Text -replace '[\x00-\x1f\x7f-\x9f]', ' ').Trim()
}

function Format-Status {
    param([string]$Status)
    if ($statusColors.Contains($Status)) { return "$($statusColors[$Status])$Status${esc}[0m" }
    return $Status
}

# 每個 tab 一行, 只截斷 label。
function Format-Tab {
    param($Item, [int]$Width)
    $plain = "$($Item.pane_count) pane$(if ($Item.pane_count -ne 1) { 's' })"
    $suffix = $plain
    $shown = $plain
    $status = [string]$Item.agent_status
    if ($status -and $status -ne 'unknown') {
        $suffix = "$plain, $status"
        $shown = "$plain, $(Format-Status $status)"
    }
    $label = Get-CleanText $Item.label
    if (!$label) { $label = $Item.tab_id }
    $label = Limit-Text $label ([Math]::Max(0, $Width - (Get-TextWidth $suffix) - 5))
    return "  $label ($shown)"
}

# 最多輸出 $Rows 行, 被截斷的執行中 agents 仍列出數目。
function Format-TabList {
    param([object[]]$Items, [int]$Width, [int]$Rows)
    if ($Items.Count -le $Rows) { return @($Items | ForEach-Object { Format-Tab $_ $Width }) }
    $visible = [Math]::Max(0, $Rows - 1)
    $hidden = @($Items | Select-Object -Skip $visible)
    $active = @(foreach ($status in $statusColors.Keys) {
        $count = @($hidden | Where-Object { $_.agent_status -ceq $status }).Count
        if ($count) { "$count $(Format-Status $status)" }
    })
    $note = if ($active.Count) { " ($($active -join ', '))" } else { '' }
    return @($Items | Select-Object -First $visible | ForEach-Object { Format-Tab $_ $Width }) + "  ...另有 $($hidden.Count) 個 tabs$note"
}

$savedControlC = [Console]::TreatControlCAsInput
$closedTabs = 0
$closedPanes = 0
try {
    [Console]::TreatControlCAsInput = $true
    Write-Host "${esc}[1;96m關閉 herdr tab 的其他 panes${esc}[0m"
    if (!$binary -or !$workspace -or !$tab -or !$keep) { throw '缺少 Herdr popup 的 tab 或 pane 資訊。' }
    $panes = @(Get-WorkspacePanes)
    $siblings = @($panes | Where-Object { $_.tab_id -ceq $tab -and $_.pane_id -cne $keep } | Sort-Object pane_id)
    $otherIds = @($panes.tab_id | Where-Object { $_ -cne $tab } | Select-Object -Unique)
    $tabs = @()
    if ($otherIds.Count) {
        $tabs = @((Invoke-Herdr @('tab', 'list', '--workspace', $workspace)).tabs | Where-Object { $_.tab_id -cin $otherIds })
        if ($tabs.Count -ne $otherIds.Count) { throw 'Tab 清單已變動，請重開 popup。' }
    }
    if (!$siblings.Count -and !$tabs.Count) {
        Write-Host '沒有其他 panes 可關閉。按任意鍵離開。'
        $null = [Console]::ReadKey($true)
        return
    }

    $width = [Math]::Max(1, [Console]::WindowWidth - 1)
    $name = Get-CleanText ($panes | Where-Object pane_id -CEQ $keep).label
    $plain = @("保留 $keep$(if ($name) { " ($name)" })")
    $lines = @($plain)
    if ($siblings.Count) {
        $plainIds = @()
        $shownIds = @()
        foreach ($pane in $siblings) {
            $active = $statusColors.Contains([string]$pane.agent_status)
            $plainIds += "$($pane.pane_id)$(if ($active) { " ($($pane.agent_status))" })"
            $shownIds += "$($pane.pane_id)$(if ($active) { " ($(Format-Status $pane.agent_status))" })"
        }
        $plain += '其他 panes: ' + ($plainIds -join ', ')
        $lines += '其他 panes: ' + ($shownIds -join ', ')
    } else {
        $plain += '沒有其他 pane 可關閉'
        $lines += '沒有其他 pane 可關閉'
    }
    $options = @()
    if ($siblings.Count) { $options += '[Y/O] 關閉其他 panes' }
    if ($tabs.Count) { $options += '[A] 同時關閉其他 tabs' }
    $options += '[其他] 取消'
    if ($tabs.Count) {
        # 扣除標題、tabs 標題、選項和會折行的內容, 選項列才不會被捲出畫面。
        $used = 2 + $options.Count
        foreach ($line in $plain) { $used += [int][Math]::Ceiling((Get-TextWidth $line) / $width) }
        $lines += '其他 tabs:'
        $lines += Format-TabList $tabs $width ([Math]::Max(1, [Console]::WindowHeight - $used))
    }
    Write-Host (($lines + $options) -join "`n") -NoNewline

    $key = [Console]::ReadKey($true)
    $disallowed = [ConsoleModifiers]::Control -bor [ConsoleModifiers]::Alt
    if ($key.Modifiers -band $disallowed) { return }
    $char = [string]$key.KeyChar
    if ($siblings.Count -and $char -in @('y', 'o')) { $closeTabs = @() }
    elseif ($tabs.Count -and $char -eq 'a') { $closeTabs = @($tabs.tab_id) }
    else { return }

    # [Y/O] 只比對目前 tab, [A] 比對整個 workspace。
    $wholeWorkspace = $closeTabs.Count -gt 0
    $expected = @($panes | Where-Object { $wholeWorkspace -or $_.tab_id -ceq $tab })
    $steps = @($closeTabs | ForEach-Object { @{ Kind = 'tab'; Id = $_ } }) + @($siblings | ForEach-Object { @{ Kind = 'pane'; Id = $_.pane_id } })
    foreach ($step in $steps) {
        $live = @(Get-WorkspacePanes | Where-Object { $wholeWorkspace -or $_.tab_id -ceq $tab } | ForEach-Object { "$($_.tab_id)|$($_.pane_id)" })
        $known = @($expected | ForEach-Object { "$($_.tab_id)|$($_.pane_id)" })
        if ($live.Count -ne $known.Count -or @($live | Where-Object { $_ -cnotin $known }).Count) {
            throw 'Tab 或 pane 清單已變動，請重開 popup。'
        }
        $null = Invoke-Herdr @($step.Kind, 'close', $step.Id)
        if ($step.Kind -eq 'tab') {
            $closedTabs++
            $expected = @($expected | Where-Object { $_.tab_id -cne $step.Id })
        } else {
            $closedPanes++
            $expected = @($expected | Where-Object { $_.pane_id -cne $step.Id })
        }
    }
} catch {
    Write-Host "`r${esc}[2K操作已停止。已確認關閉 $closedTabs 個 tabs、$closedPanes 個 panes。"
    Write-Host $_.Exception.Message
    Write-Host '按任意鍵離開。'
    $null = [Console]::ReadKey($true)
} finally {
    [Console]::TreatControlCAsInput = $savedControlC
}
