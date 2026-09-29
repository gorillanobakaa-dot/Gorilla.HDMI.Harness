"""Portability: the tool must not depend on this computer, this user or this folder."""

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import hdmiharness  # noqa: E402
from hdmiharness import env  # noqa: E402

ROOT = hdmiharness.ROOT
CODE_EXT = (".py", ".ps1", ".bat", ".sh")


def _code_files():
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in ("tests", "__pycache__", ".venv", "state", "logs", "reports")]
        for f in files:
            if f.endswith(CODE_EXT):
                yield os.path.join(d, f)


def test_no_hardcoded_user_or_machine_paths():
    bad = []
    pat = re.compile(r"C:\\\\?Users\\\\?\w+|Python312\\\\|Packages\\\\Claude", re.I)
    for p in _code_files():
        for i, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
            if pat.search(line) and "example" not in line.lower():
                bad.append(f"{os.path.relpath(p, ROOT)}:{i}: {line.strip()[:90]}")
    assert not bad, bad


def test_venv_not_in_appdata():
    """Packaged apps get AppData silently redirected (found 2026-09-25) - venv lives in ProgramData."""
    for f in ("bootstrap.ps1", "START - Connect TV.bat", "HDMI_Harness.bat"):
        txt = open(os.path.join(ROOT, f), encoding="utf-8", errors="replace").read()
        assert "ProgramData" in txt, f
        assert "LOCALAPPDATA%\\HDMIHarness" not in txt and "LOCALAPPDATA 'HDMIHarness'" not in txt, f


def test_requirements_cover_every_package_env_checks():
    req = open(os.path.join(ROOT, "requirements.txt"), encoding="utf-8").read().lower()
    for _mod, spec, _required in env.PACKAGES:
        if spec:
            assert spec.split(">=")[0].lower() in req, spec


def test_scan_reports_everything():
    rows = env.scan()
    items = {r[1] for r in rows}
    assert "Python >= 3.9" in items and "pnputil.exe" in items and "Task Scheduler service" in items
    assert all(len(r) == 5 for r in rows)


def test_missing_packages_detects_absent_module(monkeypatch):
    real = env._has_module
    monkeypatch.setattr(env, "_has_module", lambda m: False if m == "samsungtvws" else real(m))
    assert "samsungtvws>=2.6" in env.missing_packages()


def test_start_files_exist():
    for f in ("START - Connect TV.bat", "bootstrap.ps1", "requirements.txt", "hdmi.py", "start.sh"):
        assert os.path.isfile(os.path.join(ROOT, f)), f
