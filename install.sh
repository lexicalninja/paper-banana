#!/usr/bin/env bash
set -euo pipefail

REPO_URL="git+ssh://git@github.com/lexicalninja/paper-banana.git"
PACKAGE_NAME="paper-banana-proposals"
SERVER_NAME="paper-banana"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

info()  { echo -e "${GREEN}[+]${NC} $1"; }
warn()  { echo -e "${YELLOW}[!]${NC} $1"; }
fail()  { echo -e "${RED}[x]${NC} $1"; exit 1; }

github_ssh_auth_output() {
    ssh -T git@github.com 2>&1 || true
}

github_ssh_access_ok() {
    github_ssh_auth_output | grep -qi "successfully authenticated"
}

main() {
# --- Prerequisites ---

command -v git >/dev/null 2>&1 || fail "git is not installed. Please install git first."

# Check GitHub SSH access
if ! github_ssh_access_ok; then
    warn "SSH authentication to GitHub not detected."
    echo "    You can set up SSH keys: https://docs.github.com/en/authentication/connecting-to-github-with-ssh"
    echo ""
    read -rp "Use HTTPS with a personal access token instead? [y/N] " use_https
    if [[ "$use_https" =~ ^[Yy]$ ]]; then
        read -rsp "GitHub personal access token: " gh_token
        echo ""
        REPO_URL="git+https://${gh_token}@github.com/lexicalninja/paper-banana.git"
    else
        fail "GitHub access is required. Set up SSH keys and try again."
    fi
fi

# --- Install uv if missing ---

if ! command -v uv >/dev/null 2>&1; then
    info "Installing uv (Python package manager)..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    # Source the env so uv is available in this session
    export PATH="$HOME/.local/bin:$PATH"
    command -v uv >/dev/null 2>&1 || fail "uv installation failed. Please install manually: https://docs.astral.sh/uv/"
    info "uv installed."
else
    info "uv found: $(uv --version)"
fi

# --- API Key ---

if [[ -n "${GOOGLE_API_KEY:-}" ]]; then
    info "GOOGLE_API_KEY already set in environment."
else
    echo ""
    echo "A Google Gemini API key is required."
    echo "Get one at: https://aistudio.google.com/apikey"
    echo ""
    read -rsp "GOOGLE_API_KEY: " api_key
    echo ""
    [[ -z "$api_key" ]] && fail "API key cannot be empty."
    GOOGLE_API_KEY="$api_key"
    export GOOGLE_API_KEY
fi

# --- Detect MCP client ---

detect_client() {
    if command -v claude >/dev/null 2>&1; then
        echo "claude"
    elif command -v code >/dev/null 2>&1; then
        echo "vscode"
    else
        echo "none"
    fi
}

client=$(detect_client)

echo ""
echo "Detected MCP clients:"
command -v claude >/dev/null 2>&1 && echo "  - Claude Code"
command -v code >/dev/null 2>&1 && echo "  - VS Code"
echo ""

if [[ "$client" == "none" ]]; then
    warn "No MCP client detected. Printing manual instructions."
    echo ""
    echo "For Claude Code:"
    echo "  claude mcp add $SERVER_NAME -e GOOGLE_API_KEY=$GOOGLE_API_KEY -- uvx --from \"$REPO_URL\" $SERVER_NAME"
    echo ""
    echo "For VS Code, add to .vscode/mcp.json:"
    echo "  {\"servers\":{\"$SERVER_NAME\":{\"command\":\"uvx\",\"args\":[\"--from\",\"$REPO_URL\",\"$SERVER_NAME\"],\"env\":{\"GOOGLE_API_KEY\":\"$GOOGLE_API_KEY\"}}}}"
    exit 0
fi

# Ask which client to configure
if command -v claude >/dev/null 2>&1 && command -v code >/dev/null 2>&1; then
    echo "Which client would you like to configure?"
    echo "  1) Claude Code"
    echo "  2) VS Code"
    echo "  3) Both"
    read -rp "Choice [1/2/3]: " choice
else
    [[ "$client" == "claude" ]] && choice="1"
    [[ "$client" == "vscode" ]] && choice="2"
fi

# --- Configure Claude Code ---

configure_claude() {
    info "Configuring Claude Code..."
    claude mcp add "$SERVER_NAME" \
        -e "GOOGLE_API_KEY=$GOOGLE_API_KEY" \
        -- uvx --from "$REPO_URL" "$SERVER_NAME"
    info "Claude Code configured. Verify with: claude mcp list"
}

# --- Configure VS Code ---

write_mcp_config() {
    local mcp_file="$1"
    local mcp_dir
    mcp_dir=$(dirname "$mcp_file")

    mkdir -p "$mcp_dir"

    if [[ -f "$mcp_file" ]]; then
        uv run python3 -c "
import json, sys
with open('$mcp_file') as f:
    cfg = json.load(f)
cfg.setdefault('servers', {})
cfg['servers']['$SERVER_NAME'] = {
    'command': 'uvx',
    'args': ['--from', '$REPO_URL', '$SERVER_NAME'],
    'env': {'GOOGLE_API_KEY': '$GOOGLE_API_KEY'}
}
with open('$mcp_file', 'w') as f:
    json.dump(cfg, f, indent=2)
    f.write('\n')
"
    else
        cat > "$mcp_file" <<MCPEOF
{
  "servers": {
    "$SERVER_NAME": {
      "command": "uvx",
      "args": ["--from", "$REPO_URL", "$SERVER_NAME"],
      "env": {
        "GOOGLE_API_KEY": "$GOOGLE_API_KEY"
      }
    }
  }
}
MCPEOF
    fi
}

configure_vscode() {
    info "Configuring VS Code..."

    echo ""
    echo "Where should the MCP server be registered?"
    echo ""
    echo "  1) User-level  — available in every VS Code workspace."
    echo "     Writes to: ~/Library/Application Support/Code/User/mcp.json (macOS)"
    echo "                 ~/.config/Code/User/mcp.json (Linux)"
    echo ""
    echo "  2) Workspace-level — only available in the current project."
    echo "     Writes to: .vscode/mcp.json in the current directory."
    echo "     (Safe to commit so teammates get the server automatically.)"
    echo ""
    read -rp "Choice [1/2]: " vscode_level

    case "$vscode_level" in
        1)
            # Determine user-level mcp.json path
            if [[ "$(uname)" == "Darwin" ]]; then
                local user_mcp="$HOME/Library/Application Support/Code/User/mcp.json"
            else
                local user_mcp="${XDG_CONFIG_HOME:-$HOME/.config}/Code/User/mcp.json"
            fi
            write_mcp_config "$user_mcp"
            info "VS Code configured at $user_mcp (user-level). Reload VS Code to activate."
            ;;
        2)
            local ws_mcp=".vscode/mcp.json"
            write_mcp_config "$ws_mcp"
            info "VS Code configured at $ws_mcp (workspace-level). Reload VS Code to activate."
            ;;
        *)
            fail "Invalid choice."
            ;;
    esac
}

case "$choice" in
    1) configure_claude ;;
    2) configure_vscode ;;
    3) configure_claude; configure_vscode ;;
    *) fail "Invalid choice." ;;
esac

# --- Verify ---

info "Verifying server can start..."
if uvx --from "$REPO_URL" "$SERVER_NAME" --help >/dev/null 2>&1; then
    info "Server verified."
else
    warn "Server did not respond to --help. It may still work — try using it in your MCP client."
fi

# --- Seed examples (optional) ---

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -f "$SCRIPT_DIR/scripts/seed_library.py" ]]; then
    echo ""
    read -rp "Seed the example library with reference images? (improves output quality) [y/N] " seed
    if [[ "$seed" =~ ^[Yy]$ ]]; then
        info "Seeding example library..."
        uv run python "$SCRIPT_DIR/scripts/seed_library.py"
        info "Examples seeded."
    fi
fi

echo ""
info "Installation complete."
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
