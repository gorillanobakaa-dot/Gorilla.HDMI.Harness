"""HDMI Harness - diagnostics, tests, repair and auto-connect for HDMI TVs on Windows."""

import os

__version__ = "1.0.0"

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(ROOT, "logs")
REPORT_DIR = os.path.join(ROOT, "reports")
STATE_DIR = os.path.join(ROOT, "state")
CONFIG_PATH = os.path.join(ROOT, "config.json")

for _d in (LOG_DIR, REPORT_DIR, STATE_DIR):
    os.makedirs(_d, exist_ok=True)
