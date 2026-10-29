#!/usr/bin/env bash
# OpenTrace Local — Local Tool Dependency Installer
# Installs pinned versions of ExifTool, Sherlock, and Maigret safely.
set -euo pipefail

echo "======================================================================"
echo "OpenTrace Local — Installing Local OSINT Tool Binaries"
echo "======================================================================"

OS="$(uname -s)"

# 1. Install ExifTool
if ! command -v exiftool &>/dev/null; then
    echo "[+] Installing ExifTool..."
    case "$OS" in
        Darwin*)
            if command -v brew &>/dev/null; then
                brew install exiftool
            else
                echo "[!] Homebrew not found. Please install ExifTool manually: https://exiftool.org"
            fi
            ;;
        Linux*)
            if command -v apt-get &>/dev/null; then
                sudo apt-get update && sudo apt-get install -y libimage-exiftool-perl
            elif command -v dnf &>/dev/null; then
                sudo dnf install -y perl-Image-ExifTool
            elif command -v pacman &>/dev/null; then
                sudo pacman -S --noconfirm perl-image-exiftool
            else
                echo "[!] Unsupported package manager. Please install ExifTool manually."
            fi
            ;;
        *)
            echo "[!] On Windows, download ExifTool from https://exiftool.org and add it to PATH."
            ;;
    esac
else
    echo "[✓] ExifTool is already installed: $(which exiftool) ($(exiftool -ver))"
fi

# 2. Install Sherlock (Pinned version)
if ! command -v sherlock &>/dev/null; then
    echo "[+] Installing Sherlock (sherlock-project==0.15.0)..."
    if command -v pipx &>/dev/null; then
        pipx install sherlock-project==0.15.0
    else
        pip install --user sherlock-project==0.15.0
    fi
else
    echo "[✓] Sherlock is already installed: $(which sherlock)"
fi

# 3. Install Maigret (Pinned version)
if ! command -v maigret &>/dev/null; then
    echo "[+] Installing Maigret (maigret==0.4.4)..."
    if command -v pipx &>/dev/null; then
        pipx install maigret==0.4.4
    else
        pip install --user maigret==0.4.4
    fi
else
    echo "[✓] Maigret is already installed: $(which maigret)"
fi

echo ""
echo "======================================================================"
echo "Verifying installed dependencies..."
python3 "$(dirname "$0")/check_dependencies.py"
echo "======================================================================"
