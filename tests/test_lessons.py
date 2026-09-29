"""Regression tests for everything learned on 2026-09-24/25 (offline, no hardware)."""

import importlib
import os
import pkgutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import hdmiharness  # noqa: E402
from hdmiharness import agent, config, fix, install  # noqa: E402
from hdmiharness.tv import support  # noqa: E402


def test_every_module_imports():
    """A syntax error in the agent crash-loops the logon task (caught by pyflakes on 09-25)."""
    bad = []
    for m in pkgutil.walk_packages(hdmiharness.__path__, "hdmiharness."):
        try:
            importlib.import_module(m.name)
        except Exception as ex:          # noqa: BLE001
            bad.append((m.name, repr(ex)))
    assert not bad, bad


def test_task_problems_detect_schtasks_defaults():
    """schtasks defaults: no start on battery, killed on battery, 72 h limit (bug A1)."""
    ti = {"State": "Running", "RunLevel": "Highest", "NoStartOnBattery": True, "StopOnBattery": True,
          "TimeLimit": "PT72H", "Action": "pythonw.exe Activeaza_TV.py --watch"}
    p = install.problems(ti)
    assert "won't start on battery" in p and "killed on battery" in p
    assert any("time limit" in x for x in p) and "points to another program" in p
    good = {"State": "Running", "RunLevel": "Highest", "NoStartOnBattery": False, "StopOnBattery": False,
            "TimeLimit": "PT0S", "Action": f'pythonw.exe "{os.path.join(hdmiharness.ROOT, "hdmi.py")}" agent'}
    assert install.problems(good) == []
    assert install.problems(None) == ["not installed"]


def test_manual_connect_ignores_restart_budget(monkeypatch):
    """The hourly budget blocked a needed restart at 10:32; a click must always be allowed."""
    calls = []
    monkeypatch.setattr(fix.system, "is_admin", lambda: True)
    monkeypatch.setattr(fix.system, "restart_gpu", lambda iid: (calls.append(iid), (True, ""))[1])
    monkeypatch.setattr(fix, "adapter_instance_id", lambda k: "PCI\\VEN_10DE&DEV_13B6\\X")
    monkeypatch.setattr(fix, "restart_budget_left", lambda cfg: 0)
    monkeypatch.setattr(fix, "_save", lambda *a: None)
    monkeypatch.setattr(fix.time, "sleep", lambda s: None)
    t = type("T", (), {"adapter": (1, 0)})()
    cfg = dict(config.DEFAULTS)
    assert fix.restart_tv_gpu(t, cfg, lambda *_: None) is False           # agent: blocked
    assert fix.restart_tv_gpu(t, cfg, lambda *_: None, manual=True) is True  # click: allowed
    assert len(calls) == 1


def test_agent_waits_for_tv_to_be_steady(monkeypatch):
    """A booting TV flaps HDMI; no driver restart until it has been present 20 s."""
    seen = {}
    a = agent.Agent.__new__(agent.Agent)
    a.cfg = dict(config.DEFAULTS)
    a.retry_at, a.last_state, a.connected_since = 0.0, None, float("inf")
    monkeypatch.setattr(agent.config, "load", lambda: dict(config.DEFAULTS))
    monkeypatch.setattr(a, "_state", lambda: (True, False, None))
    monkeypatch.setattr(a, "cable_cleanup", lambda: None)
    monkeypatch.setattr(agent, "paused", lambda: False)
    monkeypatch.setattr(agent, "alog", lambda *_: None)
    monkeypatch.setattr(agent.ccd, "topology", lambda: "none")

    def fake_ensure(cfg, **kw):
        seen["allow_restart"] = kw.get("allow_restart")
        return {"ok": False}
    monkeypatch.setattr(agent.fix, "ensure", fake_ensure)
    a.evaluate("event")
    assert seen["allow_restart"] is False            # just appeared
    assert a.retry_at <= a.connected_since + 21      # retries right after it is steady
    a.connected_since -= 30
    a.retry_at = 0
    a.evaluate("poll")
    assert seen["allow_restart"] is True


def test_firmware_compare():
    latest = {"version": "1720.7"}
    assert support.compare("T-NKLBDEUC-1720.7", latest) == "up-to-date"
    assert support.compare("T-NKLBDEUC-1650.2", latest) == "update-available"
    assert support.compare(None, latest) == "unknown"


def test_firmware_parser(monkeypatch):
    html = ('..{"description":"Upgrade File(USB type),MAIN","englishDescription":"x","fileName":"T-NKLBDEUC.zip",'
            '"fileModifiedDate":"30.04.2026","fileModifiedDateCalendar":1,"fileVersion":"1720.7","fileSize":"1554.8",'
            '"contentsTypeCode":"FM","filePath":"FM/x","fileID":1,"viewCount":0,"downloadUrl":"https://dl/x.zip"}..')
    monkeypatch.setattr(support.requests, "get", lambda *a, **k: type("R", (), {"text": html})())
    r = support.latest_firmware("QE65Q60BAUXXU")
    assert (r["version"], r["date"], r["file"]) == ("1720.7", "30.04.2026", "T-NKLBDEUC.zip")
    assert "/uk/" in r["page"]


def test_support_report_lists_only_confirmed_steps(monkeypatch):
    # plain tempfile: pytest's tmp_path dir breaks when runs alternate between admin and non-admin
    import tempfile
    monkeypatch.setattr(support.samsung, "load_state", lambda: {"model": "M", "steps_done": []})
    fd, p = tempfile.mkstemp(suffix=".txt")
    os.close(fd)
    path, text = support.support_report(["x"], p)
    os.remove(p)
    assert "power cycle" not in text.lower()
    assert "Reset Network" in text


def test_cable_is_not_the_default():
    """The network cable goes back today - HDMI must not depend on it."""
    assert config.DEFAULTS["tv_link"] is None and config.DEFAULTS["topology"] == "extend"


def test_agent_pause_expires():
    agent.pause(0.2)
    assert agent.paused()
    time.sleep(0.3)
    assert not agent.paused()
