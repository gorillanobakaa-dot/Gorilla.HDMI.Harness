#!/bin/sh
# HDMI Harness on macOS / Linux: the HDMI control parts use Windows display drivers and
# cannot run here. This shows the environment scan (what would be needed on Windows).
cd "$(dirname "$0")"
PY=$(command -v python3 || command -v python)
if [ -z "$PY" ]; then echo "Install Python 3 first (https://www.python.org/downloads/)"; exit 1; fi
"$PY" hdmi.py doctor
echo
echo "HDMI Harness needs Windows 10/11 to control the TV connection."
