# Share read access with other launchers while excluding a WSL recorder's writable handle.
function Invoke-HerdrTabCreate {
    param([string[]]$Arguments)

    $guard = $null
    $focus = '--focus'
    $recording = $false
    try {
        $path = Join-Path $env:LOCALAPPDATA 'herdr\recording-active.lock'
        $guard = [IO.File]::Open($path, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    } catch [IO.FileNotFoundException], [IO.DirectoryNotFoundException] {
        # Recording is unavailable until the lock file is installed.
    } catch {
        $focus = '--no-focus'
        # ERROR_SHARING_VIOLATION: the recorder has the file open for writing.
        $recording = ($_.Exception.GetBaseException().HResult -band 0xFFFF) -eq 32
    }

    try {
        $tab = Invoke-Herdr ($Arguments + $focus)
        return @{ PaneId = $tab.root_pane.pane_id; Recording = $recording }
    } finally {
        if ($guard) { $guard.Dispose() }
    }
}

function Show-HerdrRecordingNotice {
    $esc = [char]27
    [Console]::Write($esc + '[H' + $esc + '[2J' + "錄影中、請手動跳頁" + [Environment]::NewLine + '按任意鍵繼續')
    $timer = [Diagnostics.Stopwatch]::StartNew()
    while ($timer.ElapsedMilliseconds -lt 2000) {
        if ([Console]::KeyAvailable) {
            $null = [Console]::ReadKey($true)
            return
        }
        Start-Sleep -Milliseconds 20
    }
}
