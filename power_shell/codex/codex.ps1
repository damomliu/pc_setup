# Codex CLI 0.180.0. Only inject the flag for local interactive commands.
function Test-CodexLocalTui {
    $command = $null
    for ($index = 0; $index -lt $args.Count; $index++) {
        $token = [string]$args[$index]
        if ($token -ceq '--') { break }
        if ($token -cmatch '^--(?:remote|remote-auth-token-env|cloud|env|no-daemon|help|version)(?:=|$)' -or
            $token -cin '-h', '-V') {
            return $false
        }
        if ($token -cmatch '^(?:-[cimpsCa]|--(?:config|enable|disable|image|model|local-provider|profile|sandbox|cd|add-dir|ask-for-approval))$') {
            $index++
            if ($index -ge $args.Count -or [string]$args[$index] -like '-*') { return $false }
            continue
        }
        if ($token -cmatch '^(?:-[cimpsCa].+|--(?:config|enable|disable|image|model|local-provider|profile|sandbox|cd|add-dir|ask-for-approval)=.+)$') {
            continue
        }
        if ($token -cmatch '^--(?:last|all|include-non-interactive|worktree|oss|search|no-alt-screen|strict-config|approve-for-me|dangerously-bypass-approvals-and-sandbox|dangerously-bypass-hook-trust)$') {
            continue
        }
        if ($token.StartsWith('-')) { return $false }
        if ($null -eq $command) {
            $command = $token
            if ($command -cin 'agents', 'tcp-tunnel', 'exec', 'e', 'review', 'login', 'git-credential',
                'logout', 'mcp', 'plugin', 'app-server', 'remote-control', 'app', 'completion', 'update',
                'doctor', 'sandbox', 'debug', 'execpolicy', 'queue', 'archive', 'delete', 'migrate-rollouts',
                'migrate-nfs-db', 'unarchive', 'responses-api-proxy', 'exec-server', 'features', 'help') {
                return $false
            }
        }
    }
    return $true
}

$forward = $args
$cli = Get-Alias codex-daemon -ErrorAction Ignore
if ($cli) {
    $target = $cli.Definition
    if (Test-CodexLocalTui @forward) {
        $forward = @('--no-daemon') + $forward
    }
} else {
    # A child shell can inherit PATH without loading the interactive profile.
    $target = Get-Command codex -All -CommandType ExternalScript,Application |
        Where-Object { $_.Source -ne $PSCommandPath } |
        Select-Object -First 1 -ExpandProperty Source
    if (-not $target) { throw 'Codex CLI was not found on PATH.' }
}
if ($MyInvocation.ExpectingInput) {
    $input | & $target @forward
} else {
    & $target @forward
}
# A script exit propagates both $LASTEXITCODE and $? without closing the shell.
exit $LASTEXITCODE
