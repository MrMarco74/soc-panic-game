#!/bin/bash
# Launcher for SOC-PANIC Digital Deployment Manager

# SCRIPT_DIR is tools/ directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_PATH="$SCRIPT_DIR/deploy_gui.py"

# Try to stay in tools dir
cd "$SCRIPT_DIR"

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
NC='\033[0m'

# Silent check except on failure

# Check Python
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}Error: Python 3 is required but not found.${NC}"
    read -p "Press Enter to exit..."
    exit 1
fi

# Virtual Environment Setup
VENV_DIR="$SCRIPT_DIR/.venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment..."
    python3 -m venv "$VENV_DIR"
fi

# Activate
source "$VENV_DIR/bin/activate"

# Check & Install Requirements
if [ -f "$SCRIPT_DIR/requirements.txt" ]; then
    echo "Checking dependencies..."
    pip install -q --upgrade pip
    pip install -q -r "$SCRIPT_DIR/requirements.txt"
else
    # Default requirements if file missing
    pip install -q pyyaml rich google-generativeai PySide6 PySide6-Fluent-Widgets Pillow
fi

# Run
if [ -f "$APP_PATH" ]; then
    # Check for tkinter (can't import it in terminal-less bash easily, but we'll try)
    python3 -c "import tkinter" &> /dev/null
    if [ $? -ne 0 ]; then
        echo -e "${RED}Error: python3-tk (Tkinter) is missing. Installing...${NC}"
        sudo apt-get update && sudo apt-get install -y python3-tk
    fi
    # Launch GUI
    python3 "$APP_PATH"
else
    echo -e "${RED}Error: $APP_PATH not found.${NC}"
    read -p "Press Enter to exit..."
    exit 1
fi
