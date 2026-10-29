#!/usr/bin/env bash
# ============================================================
# OpenTrace Local — OSINT Tools Setup Script
# ============================================================
# Installs optional local tools: PhoneInfoga, Social Mapper
# dependencies, and Osintgram.
#
# Behavior:
# - Shows each command BEFORE executing it.
# - Asks for confirmation at each step.
# - Never writes credentials.
# - Never modifies shell profile without confirmation.
# - Fails safely (set -e).
# - Works on macOS (Homebrew). Linux notes included inline.
# ============================================================

set -euo pipefail

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'  # No Color

confirm() {
    local prompt="$1"
    printf "${YELLOW}[?] ${prompt} (y/N): ${NC}"
    read -r reply
    [[ "$reply" =~ ^[Yy]$ ]]
}

run_cmd() {
    local cmd="$*"
    printf "${GREEN}[>] Running: ${cmd}${NC}\n"
    eval "$cmd"
}

echo ""
echo "============================================================"
echo "  OpenTrace Local — OSINT Tools Setup"
echo "============================================================"
echo ""
echo "This script installs optional OSINT tools."
echo "No credentials are written. No shell profiles modified"
echo "without your confirmation."
echo ""

# ── Check OS ─────────────────────────────────────────────────
OS="$(uname -s)"
if [[ "$OS" == "Darwin" ]]; then
    echo "Detected: macOS"
elif [[ "$OS" == "Linux" ]]; then
    echo "Detected: Linux — Homebrew steps may differ."
    echo "For Linux, use your package manager (apt, pacman, etc.) where noted."
else
    echo "Unrecognized OS: $OS — proceeding but compatibility is not guaranteed."
fi
echo ""

# ============================================================
# 1. PhoneInfoga (Go binary via Homebrew)
# ============================================================
echo "------------------------------------------------------------"
echo "  1. PhoneInfoga"
echo "     Repository: https://github.com/sundowndev/phoneinfoga"
echo "     Note: PhoneInfoga v2+ is a Go binary (not Python)."
echo "     Results are public metadata only — not subscriber identity."
echo "------------------------------------------------------------"
echo ""

if command -v phoneinfoga &>/dev/null; then
    echo "PhoneInfoga already installed: $(phoneinfoga version 2>&1 | head -1)"
elif confirm "Install PhoneInfoga via Homebrew?"; then
    if ! command -v brew &>/dev/null; then
        echo "${RED}Homebrew not found. Install from https://brew.sh first.${NC}"
        echo "Linux alternative: Download binary from https://github.com/sundowndev/phoneinfoga/releases"
    else
        run_cmd brew install phoneinfoga
        echo ""
        echo "Verify with: phoneinfoga version"
    fi
else
    echo "Skipping PhoneInfoga."
    echo "Manual install options:"
    echo "  macOS:  brew install phoneinfoga"
    echo "  Docker: docker pull sundowndev/phoneinfoga"
    echo "  Binary: https://github.com/sundowndev/phoneinfoga/releases"
fi
echo ""

# ============================================================
# 2. Social Mapper (Python repo + Firefox + Geckodriver)
# ============================================================
echo "------------------------------------------------------------"
echo "  2. Social Mapper"
echo "     Repository: https://github.com/Greenwolf/social_mapper"
echo "     WARNING: This is an older repository."
echo "     Platform behavior and social-login requirements change."
echo "     Operator credentials are NOT stored by OpenTrace."
echo "     CAPTCHA/2FA challenges will pause the tool."
echo "------------------------------------------------------------"
echo ""

if confirm "Clone Social Mapper repository?"; then
    printf "${YELLOW}[?] Where to clone social_mapper? (default: ~/osint-tools/social_mapper): ${NC}"
    read -r SM_PATH
    SM_PATH="${SM_PATH:-$HOME/osint-tools/social_mapper}"
    mkdir -p "$(dirname "$SM_PATH")"

    if [[ -d "$SM_PATH/.git" ]]; then
        echo "Repository already cloned at $SM_PATH"
    else
        run_cmd git clone https://github.com/Greenwolf/social_mapper.git "$SM_PATH"
    fi
    echo ""
    echo "Set in your .env:"
    echo "  SOCIAL_MAPPER_REPO_PATH=$SM_PATH"
    echo ""

    if confirm "Install Social Mapper Python dependencies in current venv?"; then
        if [[ -f "$SM_PATH/requirements.txt" ]]; then
            run_cmd pip install -r "$SM_PATH/requirements.txt"
        else
            echo "requirements.txt not found — install manually from the repo README."
        fi
    fi
fi

echo ""
echo "Firefox requirement:"
if command -v firefox &>/dev/null; then
    echo "  Firefox: present ($(firefox --version 2>/dev/null | head -1))"
else
    echo "  Firefox: MISSING"
    echo "  Install: https://www.mozilla.org/en-US/firefox/"
    echo "  macOS:   brew install --cask firefox"
fi

echo ""
echo "Geckodriver requirement:"
if command -v geckodriver &>/dev/null; then
    echo "  Geckodriver: present ($(geckodriver --version 2>/dev/null | head -1))"
else
    echo "  Geckodriver: MISSING"
    if confirm "Install geckodriver via Homebrew?"; then
        run_cmd brew install geckodriver
    else
        echo "  Manual: https://github.com/mozilla/geckodriver/releases"
        echo "  macOS:  brew install geckodriver"
        echo "  Linux:  download from GitHub releases and add to PATH"
    fi
fi
echo ""

# ============================================================
# 3. Osintgram (Python repo)
# ============================================================
echo "------------------------------------------------------------"
echo "  3. Osintgram"
echo "     Repository: https://github.com/Datalux/Osintgram"
echo "     WARNING: Default status is DISABLED and terms_restricted."
echo "     Osintgram may use internal Instagram endpoints whose"
echo "     availability and ToS compliance cannot be guaranteed."
echo "     Credentials are NEVER stored in MongoDB or source code."
echo "     CAPTCHA and 2FA challenges will pause the tool."
echo "------------------------------------------------------------"
echo ""
echo "Osintgram will remain DISABLED until you manually configure:"
echo "  OSINTGRAM_ENABLED=true"
echo "  OSINTGRAM_REPO_PATH=/path/to/osintgram"
echo "  OSINTGRAM_USERNAME=your_instagram_username"
echo "  OSINTGRAM_PASSWORD=your_instagram_password"
echo "  OSINTGRAM_ALLOW_AUTHORIZED_SESSION=true"
echo ""

if confirm "Clone Osintgram repository (it will stay DISABLED until you configure it)?"; then
    printf "${YELLOW}[?] Where to clone osintgram? (default: ~/osint-tools/osintgram): ${NC}"
    read -r OG_PATH
    OG_PATH="${OG_PATH:-$HOME/osint-tools/osintgram}"
    mkdir -p "$(dirname "$OG_PATH")"

    if [[ -d "$OG_PATH/.git" ]]; then
        echo "Repository already cloned at $OG_PATH"
    else
        run_cmd git clone https://github.com/Datalux/Osintgram.git "$OG_PATH"
    fi
    echo ""
    echo "Set in your .env (DO NOT set OSINTGRAM_ENABLED=true until you have read"
    echo "the Osintgram README and understand the compliance requirements):"
    echo "  OSINTGRAM_REPO_PATH=$OG_PATH"
    echo ""

    if [[ -f "$OG_PATH/requirements.txt" ]]; then
        if confirm "Install Osintgram Python dependencies?"; then
            run_cmd pip install -r "$OG_PATH/requirements.txt"
        fi
    fi
fi
echo ""

# ============================================================
# Done
# ============================================================
echo "============================================================"
echo "  Setup complete."
echo ""
echo "  Verify status:"
echo "    python tools/check_dependencies.py"
echo ""
echo "  IMPORTANT:"
echo "  - Never commit .env to source control."
echo "  - Credentials (Instagram, API keys) are local-only."
echo "  - Osintgram remains disabled until you explicitly enable it."
echo "  - Social Mapper requires operator manual login via browser."
echo "  - PhoneInfoga scans public metadata only, not subscriber identity."
echo "============================================================"
