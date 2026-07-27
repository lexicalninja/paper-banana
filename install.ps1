#Requires -Version 5.1
<#
.SYNOPSIS
    Install Paper Banana MCP server for Claude Code or VS Code on Windows.
#>

$ErrorActionPreference = "Stop"

$RepoUrl = "git+ssh://git@github.com/lexicalninja/paper-banana.git"
$PackageName = "paper-banana-proposals"
$ServerName = "paper-banana"

function Info($msg)  { Write-Host "[+] $msg" -ForegroundColor Green }
function Warn($msg)  { Write-Host "[!] $msg" -ForegroundColor Yellow }
function Fail($msg)  { Write-Host "[x] $msg" -ForegroundColor Red; exit 1 }

# --- Prerequisites ---

if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    Fail "git is not installed. Please install git first."
}

# Check SSH access
$sshResult = ssh -T git@github.com 2>&1 | Out-String
if ($sshResult -notmatch "successfully authenticated") {
    Warn "SSH access to GitHub not detected."
    $useHttps = Read-Host "Use HTTPS with a personal access token instead? [y/N]"
    if ($useHttps -match '^[Yy]$') {
        $token = Read-Host "GitHub personal access token" -AsSecureString
        $plainToken = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
            [Runtime.InteropServices.Marshal]::SecureStringToBSTR($token))
        $RepoUrl = "git+https://${plainToken}@github.com/lexicalninja/paper-banana.git"
    } else {
        Fail "GitHub access is required. Set up SSH keys and try again."
    }
}

# --- Install uv if missing ---

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Info "Installing uv (Python package manager)..."
    irm https://astral.sh/uv/install.ps1 | iex
    # Refresh PATH
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path", "User") + ";" + $env:Path
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
        Fail "uv installation failed. Install manually: https://docs.astral.sh/uv/"
    }
    Info "uv installed."
} else {
    Info "uv found: $(uv --version)"
}

# --- API Key ---

if ($env:GOOGLE_API_KEY) {
    Info "GOOGLE_API_KEY already set in environment."
} else {
    Write-Host ""
    Write-Host "A Google Gemini API key is required."
    Write-Host "Get one at: https://aistudio.google.com/apikey"
    Write-Host ""
    $apiKey = Read-Host "GOOGLE_API_KEY"
    if (-not $apiKey) { Fail "API key cannot be empty." }
    $env:GOOGLE_API_KEY = $apiKey
}

# --- Detect MCP client ---

$hasClaude = [bool](Get-Command claude -ErrorAction SilentlyContinue)
$hasCode = [bool](Get-Command code -ErrorAction SilentlyContinue)

Write-Host ""
Write-Host "Detected MCP clients:"
if ($hasClaude) { Write-Host "  - Claude Code" }
if ($hasCode)   { Write-Host "  - VS Code" }

if (-not $hasClaude -and -not $hasCode) {
    Warn "No MCP client detected. Printing manual instructions."
    Write-Host ""
    Write-Host "For Claude Code:"
    Write-Host "  claude mcp add $ServerName -e GOOGLE_API_KEY=$($env:GOOGLE_API_KEY) -- uvx --from `"$RepoUrl`" $ServerName"
    Write-Host ""
    Write-Host "For VS Code, add to .vscode/mcp.json in your workspace."
    exit 0
}

# Choose client
if ($hasClaude -and $hasCode) {
    Write-Host ""
    Write-Host "Which client would you like to configure?"
    Write-Host "  1) Claude Code"
    Write-Host "  2) VS Code"
    Write-Host "  3) Both"
    $choice = Read-Host "Choice [1/2/3]"
} elseif ($hasClaude) {
    $choice = "1"
} else {
    $choice = "2"
}

# --- Configure Claude Code ---

function Configure-Claude {
    Info "Configuring Claude Code..."
    claude mcp add $ServerName -e "GOOGLE_API_KEY=$($env:GOOGLE_API_KEY)" -- uvx --from $RepoUrl $ServerName
    Info "Claude Code configured. Verify with: claude mcp list"
}

# --- Configure VS Code ---

function Write-McpConfig($mcpFile) {
    $mcpDir = Split-Path $mcpFile -Parent
    if (-not (Test-Path $mcpDir)) { New-Item -ItemType Directory -Path $mcpDir -Force | Out-Null }

    $config = @{
        servers = @{
            $ServerName = @{
                command = "uvx"
                args = @("--from", $RepoUrl, $ServerName)
                env = @{ GOOGLE_API_KEY = $env:GOOGLE_API_KEY }
            }
        }
    }

    if (Test-Path $mcpFile) {
        $existing = Get-Content $mcpFile -Raw | ConvertFrom-Json -AsHashtable
        if (-not $existing.servers) { $existing.servers = @{} }
        $existing.servers[$ServerName] = $config.servers[$ServerName]
        $config = $existing
    }

    $config | ConvertTo-Json -Depth 10 | Set-Content $mcpFile -Encoding UTF8
}

function Configure-VSCode {
    Info "Configuring VS Code..."

    Write-Host ""
    Write-Host "Where should the MCP server be registered?"
    Write-Host ""
    Write-Host "  1) User-level  - available in every VS Code workspace."
    Write-Host "     Writes to: %APPDATA%\Code\User\mcp.json"
    Write-Host ""
    Write-Host "  2) Workspace-level - only available in the current project."
    Write-Host "     Writes to: .vscode\mcp.json in the current directory."
    Write-Host "     (Safe to commit so teammates get the server automatically.)"
    Write-Host ""
    $vsLevel = Read-Host "Choice [1/2]"

    switch ($vsLevel) {
        "1" {
            $userMcp = Join-Path $env:APPDATA "Code" "User" "mcp.json"
            Write-McpConfig $userMcp
            Info "VS Code configured at $userMcp (user-level). Reload VS Code to activate."
        }
        "2" {
            $wsMcp = Join-Path ".vscode" "mcp.json"
            Write-McpConfig $wsMcp
            Info "VS Code configured at $wsMcp (workspace-level). Reload VS Code to activate."
        }
        default { Fail "Invalid choice." }
    }
}

switch ($choice) {
    "1" { Configure-Claude }
    "2" { Configure-VSCode }
    "3" { Configure-Claude; Configure-VSCode }
    default { Fail "Invalid choice." }
}

# --- Verify ---

Info "Verifying server can start..."
try {
    uvx --from $RepoUrl $ServerName --help 2>&1 | Out-Null
    Info "Server verified."
} catch {
    Warn "Server did not respond to --help. It may still work in your MCP client."
}

# --- Seed examples (optional) ---

$scriptPath = Join-Path $PSScriptRoot "scripts" "seed_library.py"
if (Test-Path $scriptPath) {
    Write-Host ""
    $seed = Read-Host "Seed the example library with reference images? (improves output quality) [y/N]"
    if ($seed -match '^[Yy]$') {
        Info "Seeding example library..."
        uv run python $scriptPath
        Info "Examples seeded."
    }
}

Write-Host ""
Info "Installation complete."
