# Gorilla HDMI Harness

**Plug a Windows laptop into a TV with an HDMI cable, and it just works - and keeps working.**

One button on the Desktop. It waits for the TV, turns it on as a second screen,
repairs a stuck graphics driver if it has to, checks the picture stays, and
closes by itself. After that a small background helper reconnects the TV on its
own every time the cable goes in or the TV is switched on.

Built and verified on a Dell Precision 7520 (Intel HD 630 + NVIDIA Quadro M1200)
and a Samsung QE65Q60B (Q60B, 2022, Tizen). The display and repair parts work
with any Windows 10/11 laptop and any HDMI TV; the network remote control is
Samsung-only for now.

---

## What it does (Layman Track)

**Desktop → `Connect TV`.** One click:

1. waits for the TV on the HDMI cable (and for it to finish starting up),
2. shows the laptop on the TV as an extended screen, restarting a stuck graphics
   driver if needed,
3. checks the picture stays, and makes sure the background helper is running,
4. runs the quick safety checks (report in `reports/`), shows "✓ Done" and closes.

You normally don't even need the button: the helper starts when you log in and
reconnects by itself whenever the HDMI cable is plugged in or the TV is switched on.

**First time on a computer:** double-click `START - Connect TV.bat`. It checks the
computer, installs what is missing (Python from the official source, with its
signature checked; the libraries into their own folder), sets up the helper and
the Desktop button, then connects the TV. Safe to run again at any time.

**Giving the TV internet (optional):** `tv wifi` opens a calm step-by-step
wizard. The easiest way is a network cable from the laptop to the TV: nothing to
type on the TV. The other way is a Wi-Fi network made by the laptop. The wizard
then puts the network name and password in huge letters on the TV itself,
together with what to ignore (WPS, WPA-PSK, "Add Network").

Nothing can break: every change is checked, and the repair steps are limited so
they can never loop.

## Technical Definition (Developer Track)

Python 3.9+ on Windows 10/11. `HDMI_Harness.bat <command>` or `python hdmi.py <command>`.

| Command | What it does |
|---|---|
| `connect` | the Desktop button |
| `selftest` | everything: offline tests, live quick and full suites, diagnostics (the screen blinks) |
| `fix` | connect now, console output |
| `diag [--fix] [--area laptop\|tv]` | about 25 checks on the laptop and the TV, each with evidence and advice |
| `test quick\|full\|interactive [--only H01,H07]` | live HDMI suites (interactive = hot-plug latency, picture confirmation) |
| `profile list\|apply [balanced\|clarity\|speed\|media\|safe]\|reset` | best HDMI mode from the EDID; `apply` asks you to confirm the picture |
| `status`, `config [key value]` | state and settings |
| `install` / `uninstall` | the helper task and the Desktop shortcut |
| `tv wifi [wifi\|wired]` | optional: give the TV internet (laptop hotspot "TV-Laptop" or a network cable) |
| `tv info\|pair\|radio\|reboot\|key KEY\|support-report\|sw VER\|done STEP` | Samsung TV over the network, when reachable |
| `tv wifi-report [SSID]`, `hotspot …`, `share status\|enable\|disable` | Wi-Fi analysis as a TV sees it, laptop hotspot, cable sharing |

**Inside:**
- **Display control:** the Windows CCD API (`win/ccd.py`: paths, extend or clone,
  save to the database).
- **EDID and modes:** a full EDID/CTA-861 parser (`edid.py`: modes, TMDS limit,
  4:2:0, HDR, model year) and a link-budget mode chooser (`profile.py`).
- **Repair:** a repair engine with a rationed, vendor-neutral driver restart
  (`fix.py`).
- **Background helper:** an event-driven agent reacting to hot-plug and
  display-change events (`agent.py`), and an installer that sets the scheduled
  task correctly (`install.py`).
- **Samsung TV:** a Tizen client (`tv/samsung.py`: SSDP, REST, pairing, keys,
  Wake-on-LAN), a firmware check (`tv/support.py`), and a CEC back end for a
  USB-CEC adapter (`tv/cec.py`).
- **Wi-Fi:** analysis as a TV sees it, hotspot and cable sharing
  (`win/wifi.py`, `win/hotspot.*`, `win/ics.*`).

**Tests:** `python -m pytest` runs 36 offline tests, including the parser on a
real Samsung EDID and the lessons below. `hdmi.py selftest` adds the live suites
on real hardware.

### Rules learned the hard way (each enforced in code and tests)

- **Stuck NVIDIA driver** (TV detected, 0 modes, SetDisplayConfig error 1610):
  `pnputil /restart-device` fixes it.
- **A TV that has just appeared is still starting up.** The helper restarts the
  driver only after 20 s of steady HDMI, and at most 3 times an hour. A click or
  a test is never limited.
- **Save the topology** to Windows' database (SetDisplayConfig
  SAVE_TO_DATABASE), or Windows reverts it.
- **Scheduled-task defaults are wrong:** the helper task must be allowed to run
  on battery, have no time limit and restart on failure.
- **Cable sharing** is switched on only by a person, and switched off
  automatically 5 minutes after the cable is gone.
- **Phone hotspots that many 2022 TVs cannot join:** hidden SSIDs, WPA3-only
  networks and 6 GHz networks. The Wi-Fi analysis flags each one.
- **Evidence for every claim:** each diagnostic prints what it measured. Earlier
  guesses about this machine were wrong, and that is why.

### Files

- `config.json`
- `logs/` (agent and connect logs)
- `reports/` (text and JSON)
- `state/` (confirmed modes, restart history, TV address and token)
- `AUDIT_AND_PLAN.md`: inventory, audit, plan and history, with the
  investigation of a TV whose Wi-Fi was faulty
- `tests/`

`config.json`, `logs/`, `reports/` and `state/` are created on the machine and
never committed.

## Licence

AGPL-3.0, like the other Gorilla projects.
