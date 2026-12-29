param(
    [switch]$Tab,
    [ValidateSet('Fresh', 'TTT')][string]$Editor = 'Fresh'
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$OutputEncoding = [Console]::OutputEncoding
$binary = $env:HERDR_BIN_PATH
$pane = $env:HERDR_ACTIVE_PANE_ID

function Invoke-Herdr {
    param([string[]]$Arguments)
    $output = & $binary @Arguments 2>&1
    if ($LASTEXITCODE -ne 0) { throw ($output -join [Environment]::NewLine) }
    if ($Arguments[0] -eq 'pane' -and $Arguments[1] -eq 'run') { return }
    $data = ($output -join [Environment]::NewLine) | ConvertFrom-Json
    if ($data.error) { throw ($data.error | ConvertTo-Json -Compress) }
    return $data.result
}

try {
    if (!$binary -or !$pane) { throw 'Missing Herdr popup context.' }
    . (Join-Path $PSScriptRoot 'herdr-recording-focus.ps1')
    $source = (Invoke-Herdr @('pane', 'list')).panes | Where-Object pane_id -eq $pane
    if (!$source) { throw "找不到目前的 pane: $pane" }
    $cwd = $source.cwd
    if ($Editor -eq 'TTT') {
        $workspace = (Invoke-Herdr @('workspace', 'list')).workspaces | Where-Object workspace_id -eq $source.workspace_id
        if ($workspace.worktree.checkout_path) { $cwd = $workspace.worktree.checkout_path }
        $executable = Join-Path $HOME 'go\bin\ttt.exe'
    } else {
        $executable = Join-Path $env:LOCALAPPDATA 'Programs\Fresh\fresh.exe'
    }
    if (!$cwd) { $cwd = $HOME }
    if (!(Test-Path -LiteralPath $cwd -PathType Container)) { throw "找不到工作目錄: $cwd" }
    if (!(Test-Path -LiteralPath $executable -PathType Leaf)) {
        $executable = (Get-Command "$Editor.exe" -CommandType Application -ErrorAction SilentlyContinue).Source
        if (!$executable) { throw "找不到 $Editor, 請檢查安裝位置或 PATH" }
    }

    if ($Tab) {
        $target = Invoke-HerdrTabCreate @('tab', 'create', '--workspace', $source.workspace_id, '--cwd', $cwd)
        $id = $target.PaneId
    } else {
        $created = Invoke-Herdr @('pane', 'split', '--pane', $pane, '--direction', 'right', '--cwd', $cwd, '--focus')
        $id = $created.pane.pane_id
    }
    $command = '& ''{0}''; if ($? -and $LASTEXITCODE -eq 0) {{ exit }}' -f $executable.Replace("'", "''")
    Invoke-Herdr @('pane', 'run', $id, $command)
    if ($Tab -and $target.Recording) { Show-HerdrRecordingNotice }
} catch {
    [Console]::WriteLine("開啟 $Editor 失敗: $_")
    if (![Console]::IsInputRedirected) { [Console]::ReadLine() | Out-Null }
    exit 1
}
