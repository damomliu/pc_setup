# Codex CLI 0.180.0. Source from ~/.bash_aliases in interactive Bash.
[[ $- == *i* ]] || return 0

_codex_local_tui() {
    local token command_name=
    while (( $# )); do
        token=$1
        shift
        case $token in
            --) break ;;
            --remote|--remote=*|--remote-auth-token-env|--remote-auth-token-env=*|--cloud|--env|--env=*|--no-daemon|-h|--help|-V|--version)
                return 1 ;;
            -[cimpsCa]|--config|--enable|--disable|--image|--model|--local-provider|--profile|--sandbox|--cd|--add-dir|--ask-for-approval)
                (( $# )) && [[ $1 != -* ]] || return 1
                shift ;;
            -[cimpsCa]?*|--config=?*|--enable=?*|--disable=?*|--image=?*|--model=?*|--local-provider=?*|--profile=?*|--sandbox=?*|--cd=?*|--add-dir=?*|--ask-for-approval=?*)
                ;;
            --last|--all|--include-non-interactive|--worktree|--oss|--search|--no-alt-screen|--strict-config|--approve-for-me|--dangerously-bypass-approvals-and-sandbox|--dangerously-bypass-hook-trust)
                ;;
            -*) return 1 ;;
            *)
                [[ -z $command_name ]] || continue
                command_name=$token
                case $command_name in
                    agents|tcp-tunnel|exec|e|review|login|git-credential|logout|mcp|plugin|app-server|remote-control|app|completion|update|doctor|sandbox|debug|execpolicy|queue|archive|delete|migrate-rollouts|migrate-nfs-db|unarchive|responses-api-proxy|exec-server|features|help)
                        return 1 ;;
                esac ;;
        esac
    done
    return 0
}

codex() {
    if _codex_local_tui "$@"; then
        command codex --no-daemon "$@"
    else
        command codex "$@"
    fi
}

codex-daemon() {
    command codex "$@"
}

alias cx=codex
