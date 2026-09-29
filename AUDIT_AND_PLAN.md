# HDMI Harness – Inventory, Audit, Plan (2026-09-25)

## 1. Inventory

### Hardware / system (measured, not assumed)
| Item | Value | How verified |
|---|---|---|
| Laptop | Dell Precision 7520, hybrid (Optimus): Intel HD 630 + NVIDIA Quadro M1200 | Win32_VideoController, PnP |
| Internal panel | BOE0713, on **Intel**, 1920x1080@60 | CCD active paths |
| HDMI port | wired to **NVIDIA** (target 4353); reported as output tech "DVI" (DP++ level shifter) | CCD QDC_ALL_PATHS – TV appears only on NVIDIA; all Intel HDMI/DP targets empty |
| NVIDIA driver | 572.76 (32.0.15.7276) | nvidia-smi |
| UAC | ConsentPromptBehaviorAdmin=0 → silent elevation, **no UAC window ever appears** on this PC | registry |
| Desktop | redirected to `C:\Users\<user>\OneDrive\Desktop` | – |
| Network | laptop on `WiFi 2` 10.x.x.x/24, gateway = phone hotspot | Get-NetIPConfiguration |

### TV (Samsung, EDID SAM720D)
| Item | Value | Source |
|---|---|---|
| Model year | 2022 (EDID week 1 / 2022) → **Tizen 6.5**, NOT Android (no ADB) | EDID bytes 16-17 |
| Native | 3840x2160; preferred DTD 3840x2160@30 (297 MHz) | EDID DTD1 |
| Also advertises | 2560x1440@60 (241.5 MHz, DTD2), 1080p60, 4K24/25/30 | EDID |
| Max TMDS | 340 MHz (HDMI-1.4-class EDID) ; range limit 300 MHz, 24-75 Hz | HDMI VSDB / range descriptor |
| 4K50/60 | only as **YCbCr 4:2:0** (VIC 96/97/101/102) | Y420 video data block |
| HDMI 2.0 HF-VSDB | absent → "Input Signal Plus" is **OFF** on this port (correct for an HDMI 1.4 laptop) | EDID |
| DDC/CI | not supported (no reply) | dxva2 probe |
| Network | **not on the network** (SSDP silent, no host on :8001/8002) — matches the TV message "not available due to a network problem" | SSDP + port scan |
| HDMI-CEC | laptop GPUs have no CEC; needs a USB-CEC adapter (Pulse-Eight) | hardware fact |

### Current tool (v5.1, `C:\Users\<user>\Tools\<old tool>.py`)
Capabilities: self-elevation, Intel PnP enable, CCD path activation with SAVE_TO_DATABASE, NVIDIA driver restart on
stuck driver, 1080p60 forcing, 30 s stability hold, EXTEND enforcement, watchdog as elevated logon task, logs.

## 2. Audit – defects found

| # | Severity | Defect | Status |
|---|---|---|---|
| A1 | **Critical** | Watchdog task created with schtasks defaults: *does not start on battery*, *killed when charger is unplugged*, *killed after 72 h*, no restart on crash | **Fixed on live task 2026-09-25**; harness installer sets these explicitly |
| A2 | High | `make_extend()` falls back to `activate_external()`, which skips targets already active → returns None when TV is in Duplicate → triggers a needless **NVIDIA driver restart** | fixed in harness |
| A3 | High | Driver-restart backoff is only 60 s and unbounded → persistent fault = driver restart every minute forever | harness: max 3 restarts/hour |
| A4 | High | Hard-coded 1920x1080@60 based on the wrong claim "HDMI 1.4 can't do 4K". It can: 4K30 RGB (297 MHz) and 4K60 4:2:0. The TV also offers 1440p60 | harness: EDID-driven profile engine |
| A5 | Medium | `force_safe_mode` ignores interlaced modes (DM_INTERLACED) | fixed |
| A6 | Medium | Stability hold checks "active" only, not the enforced topology/mode | fixed |
| A7 | Medium | Intel GPU instance ID hard-coded to this laptop; only NVIDIA restart (no AMD/Intel) – not portable to other laptops | harness discovers adapters |
| A8 | Medium | Legacy fallback `SetDisplayConfig(TOPOLOGY_EXTEND)` returns 87 on this machine – dead path, misleading log | kept only as last resort, logged as such |
| A9 | Low | Output tech "DVI" shown to user for an HDMI port (DP++) – confusing | labelled "HDMI (DP++ / DVI signalling)" |
| A10 | Low | Log overwritten every run; no history, no machine-readable report; exit codes always 0 so the .bat error check is dead | harness: JSON reports + exit codes |
| A11 | Low | Polling every 3 s instead of reacting to hot-plug events | harness agent: WM_DEVICECHANGE / WM_DISPLAYCHANGE + slow poll |
| A12 | Low | No automated tests at all | harness: pytest unit suite + live hardware suite |
| A13 | Info | Earlier chat claims (Desktop path, UAC prompt, "Intel drives HDMI") were wrong — every claim in the harness is now backed by a check that prints its evidence | – |

## 3. Design constraints (facts that shape the plan)
* A real Windows **service cannot change the display topology** (runs in Session 0, no access to the user's desktop).
  "Run as soon as the cable is connected" is therefore an **elevated per-user agent** started at logon by Task Scheduler,
  reacting to monitor hot-plug events. This is how vendor tools (NVIDIA/Intel control panels) do it too.
* The TV can only be *controlled* over LAN (Tizen WebSocket remote API :8001/:8002) or CEC (needs adapter). Over the
  HDMI cable Windows can only *read* the TV (EDID). TV-side diagnostics without network = EDID analysis.
* Samsung TV system settings (Input Signal Plus, picture mode) are not exposed by any API; the harness can only send
  remote keys (SOURCE, HDMI, HOME…), read device info, launch apps, and Wake-on-LAN.

## 4. Plan – components to build (`C:\Users\<user>\Tools\HDMIHarness`)

| Tool / module | Purpose |
|---|---|
| `hdmiharness/win/ccd.py` | Windows CCD API wrapper: query/set paths, topology (extend/clone), target names, save to DB |
| `hdmiharness/win/modes.py` | GDI mode enumeration + apply/test a mode per display |
| `hdmiharness/win/gpu.py` | GPU inventory, PnP problem codes, phantom devices, driver restart (any vendor), nvidia-smi, event-log scan (TDR 4101, nvlddmkm, igfx) |
| `hdmiharness/win/system.py` | elevation/UAC, power settings (PCIe ASPM), scheduled-task audit, environment |
| `hdmiharness/edid.py` | full EDID parser: base block, DTDs, range limits, CEA blocks, HDMI VSDB (max TMDS, deep color), HF-VSDB, Y420 VDB, HDR, model year |
| `hdmiharness/profile.py` | link-budget + scoring engine: picks best mode balancing resolution / refresh / bandwidth / clarity (profiles: balanced, clarity, speed, media, safe) |
| `hdmiharness/tv/samsung.py` | Tizen TV client: SSDP + port discovery, REST device info, pairing token, remote keys, app launch, Wake-on-LAN |
| `hdmiharness/tv/cec.py` | optional CEC backend via libCEC `cec-client` (only if a USB-CEC adapter is present) |
| `hdmiharness/fix.py` | repair engine: activate, enforce topology, stuck-driver recovery with limits, apply profile with verification + rollback |
| `hdmiharness/diag.py` | diagnostic suite: ~25 checks laptop + TV, each with evidence, verdict, explanation, optional auto-fix |
| `hdmiharness/hwtests.py` | live HDMI test suite: detection, EDID, driver modes, activation latency, stability, mode matrix, topology recovery, driver-restart recovery, hot-plug (interactive), agent recovery, TV network |
| `hdmiharness/agent.py` | event-driven background agent (hot-plug + display-change events, slow poll, backoff, rate limits) |
| `hdmiharness/install.py` | installs agent as elevated logon task with correct settings, desktop launchers, uninstall; migrates the old watchdog |
| `hdmiharness/report.py` | text + JSON reports in `reports/` |
| `hdmiharness/cli.py` + `hdmi.py` | one entry point, elevation by default (UAC prompt on PCs where UAC prompts): `diag`, `test`, `fix`, `profile`, `tv`, `agent`, `install`, `uninstall`, `status` |
| `tests/` (pytest) | offline unit tests: EDID parser on the real Samsung EDID, profile engine, struct sizes, agent logic |
| `HDMI_Harness.bat` | double-click launcher (menu) on the real Desktop |

## 5. Status (2026-09-25 08:50)
| Component | Status | Verified by |
|---|---|---|
| ccd / modes / gpu / system | done | live: H01–H07, H10, H11 PASS |
| edid parser | done | 9 unit tests on the real Samsung EDID |
| profile engine | done | unit tests; live mode matrix H12: 1080p60, 1440p60, 4K30 all hold |
| repair engine | done | H10 recovered from laptop-only in 2.7 s; H13 driver restart -> TV back in 7.5 s |
| diagnostics | done (20 checks) | live run: 10 PASS / 6 WARN / 0 FAIL |
| agent + installer | done, installed, old watchdog removed | H14: agent restores EXTEND 2.6 s after a change; hot-plug events logged during H13 |
| Samsung TV LAN client | done, **untested live** | TV not on the network yet (needs Wi-Fi on the TV) |
| CEC backend | done, inactive | needs USB-CEC adapter |
| interactive tests (H20 hot-plug, per-mode confirm) | done, **not run** | need a person at the TV |
| Bugs found during build | task_info always "not installed" (piped if-statement); H14 timing measured 0.0 s | fixed |

## 6. TV Wi-Fi onboarding (added 2026-09-25)
Problem: the TV does not list the owner's phone hotspot (Gorilla). Measured from the laptop radio (Intel AX210):
* **hidden SSID** – BSSID 02:00:5e:00:00:01 (anonymised) beacons an empty name (laptop joins only from its saved profile)
* **WPA3-only (SAE, AKM 00-0f-ac:08)**, no WPA2 fallback – many 2022 Samsung TVs can't list/join it
* band 2.4 GHz ch 1 – fine. (6 GHz: TV can't; the tool flags it, plus DFS / ch 12-13 / emoji names)

| Tool | Purpose | Verified |
|---|---|---|
| `win/wifi.py` | parse netsh, analyse any network "as a TV sees it", list TV-friendly networks | unit tests on real capture; live analysis shows both faults |
| `win/hotspot.ps1` + `win/hotspot.py` | Windows Mobile Hotspot: TV-friendly network **TV-Laptop** (visible, WPA2, 2.4 GHz), digits-only password, power-saving off, client list, client IP | live start/stop OK while the laptop stays on its own network |
| `tv/onboard.py` | orchestration: picture → analyse phone → start hotspot → wait for TV (new client answering Samsung API) → pair → remember | steps 1–3 live; join/pair need the TV |
| `gui/wizard.py` | calm plain-language wizard on the laptop + full-screen card **on the TV** (name + password huge, remote steps) | rendered on both screens |
| agent | keeps the hotspot on while the TV is on the cable (after the TV joined once) | code path; needs TV |
| diag W14/W15 | hotspot capability + phone-hotspot compatibility | live |
| Desktop `Conecteaza TV la Wi-Fi.bat` | one double-click | – |

**Round 2 (after the first attempt failed):**
* Cause of failure: the laptop switched its own Wi-Fi from "Gorilla" to another saved network; Windows stops the Mobile
  Hotspot when its upstream changes, so *TV-Laptop was off* while the user searched → they landed in "Add network"
  (WPS / WPA-PSK / security type). Fixed: the wizard restarts the hotspot while waiting; the agent keeps it on.
* New zero-typing path: **network cable** – `win/ics.ps1` + `win/ics.py` share the laptop's internet on the Ethernet
  port (192.168.137.1, DHCP); TV online as soon as the cable is in; only "Allow" on the TV. Follows the Wi-Fi adapter,
  re-applied by the agent. Verified: sharing enabled, laptop internet unaffected, wizard waits for cable.
* Wizard now starts with two big choices (cable = recommended); TV card for Wi-Fi reduced to 3 lines + a yellow
  "if you see WPS / WPA-PSK / Add network: press BACK" line.
* Storing the Wi-Fi password in .env/.json: not done – it cannot reach the TV (no channel to the TV until it is on a
  network) and the laptop is already connected.

**Round 3 – network cable found, TV diagnosed from the inside (09:45–09:56):**
* TV reached over the cable at 192.168.137.x (ICS, 100 Mbps): **QE65Q60BAUXXU** (Q60B 65", 2022, UK/GB), Tizen,
  board 22_NIKEL_UHD, networkType wired; paired (token stored) – remote control available.
* TV sees *no* networks at all (not even TV-Laptop next to it), yet its **Wi-Fi radio is on the air**: the laptop
  hears its Wi-Fi Direct / screen-mirroring interface (MAC withheld) live (IsPresent=True, signal 54–56).
  → Wi-Fi chip + antenna work; the TV's *network scan* fails = TV software state. Fix order: Reset Network, wall
  power-cycle 2 min, Software Update (now possible over the cable), then Samsung service if still empty.
* New tools: `win/p2p.py` (+ pywinrt) live Wi-Fi Direct presence, `samsung.upnp_caps` (DLNA ProductCap: P2P MAC,
  serial, year), `samsung.wifi_radio_on_air`, `samsung.reboot` (hold POWER), diag **T08**, CLI `tv radio|reboot`,
  `tools/switch_to_wired.py`.

**Round 4 – verdict (10:05–10:15):**
* TV Self Diagnosis: "We've found a problem. Please contact the Samsung Call Centre." – software T-NKLBDEUC-1720.7,
  serial withheld. Reset Network already done by the user.
* samsung.com (read automatically by `tv/support.py`): newest firmware = **1720.7 (30.04.2026)** → TV is up to date;
  no update can fix it.
* Two-way Wi-Fi Direct connect laptop→TV: refused (inconclusive – Samsung TVs only take Miracast sessions).
* Conclusion: TV-side hardware fault (Wi-Fi/Bluetooth module or its connection to the main board) – the TV's own
  diagnosis agrees. Fix = Samsung service. Working path meanwhile = network cable (laptop shares internet, agent
  keeps it). Cold boot (unplug 2 min) is the one step not yet confirmed.
* New: diag **T09** (firmware vs samsung.com), **T10** (both paths every run: cable + Wi-Fi; recognises "TV off" when
  HDMI and LAN drop together), `tv support-report` (English report for Samsung, only confirmed steps listed),
  `tv sw <version>`, `tv done <step>`.

**Round 5 – consolidation / production (10:40–10:56):**
* Desktop reduced to ONE shortcut `Conecteaza TV.lnk` → `pythonw hdmi.py connect` (gui/connect.py): waits for HDMI +
  TV boot, ensure(manual restart allowed), 8 s hold, agent self-check/reinstall, quick tests → report, auto-close.
  Old desktop launchers removed by the installer (user's own files untouched).
* HDMI is the main path; network cable optional (`tv_link` default None; agent never enables sharing, disables it
  5 min after the cable is gone). T05/T10 no longer fail when only the network is absent.
* Bugs found & fixed while consolidating: agent.py indentation error (would crash-loop the task; caught by pyflakes,
  now guarded by `test_every_module_imports`); installer reported failure when the old task was already gone
  (exit code of last command); UnicodeEncodeError printing non-ASCII text to a redirected console; a shortcut name with a non-ASCII letter
  mangled by PowerShell 5; H13 blocked by the agent's budget.
* New regression tests (`tests/test_lessons.py`, 9): module imports, task-setting problems, manual restart bypass,
  steady-TV rule, firmware compare/parse, report honesty, cable not default, pause expiry. Total 30 offline tests.
* **selftest 10:56: PASSED** – offline 30/30, live quick 7 PASS + 1 SKIP (TV network), live full 12 PASS + 1 SKIP,
  diagnostics 17 PASS / 3 WARN (profile not user-confirmed, PCIe ASPM = user decision, 1 old unclean reboot) / 0 FAIL.
  One-click test: from "laptop screen only" → extended in 2 s, stable, 5/5 checks.

**Round 6 – portable backup (11:00–11:30):**
* `START - Conecteaza TV.bat` + `bootstrap.ps1` + `requirements.txt` + `env.py` (`doctor`/`setup`, run before any
  third-party import): admin → Windows check → find Python ≥3.9 (py, registry, PATH minus Store stub) or install it
  (winget machine scope, else python.org 3.12.10 with Authenticode check "Python Software Foundation") → venv in
  **C:\ProgramData\HDMIHarness\venv** → pip -r requirements (3 tries) → 27-point scan → agent + Desktop button → connect.
* Transplant test from a clean copy: fresh venv + all libraries from PyPI in 66 s, SETUP OK, 30/30 + live quick 7/7.
* Found: processes started from the packaged Claude app get **%LOCALAPPDATA% silently redirected** (MSIX) – the first
  venv was invisible to Task Scheduler/Explorer (task error 0x80070002). venv moved to ProgramData (not redirected,
  machine-wide = user-agnostic). Also: pytest -q twice hid the summary; tmp_path broke across admin/non-admin runs.
* Removed dead p2p_scan.ps1 / p2p_present.ps1. New `tests/test_portable.py` (no hard-coded user/machine paths, venv not
  in AppData, requirements cover every checked package, scan, missing-package detection). **36 offline tests.**
* selftest from the ProgramData venv: PASSED. Backup: Desktop\TV HDMI - Samsung\Unealta HDMI (backup portabil),
  83 files, no config/state (rebuilt per computer), own tests 36/36, doctor READY. Layman guide: CITESTE-MA - Ghid complet.html.

Permanent alternative (phone): Hotspot → Security **WPA2-Personal** (or WPA2/WPA3), **Hidden network OFF**, Band 2.4 GHz.
UAC: this PC elevates silently (ConsentPromptBehaviorAdmin=0), so no UAC window can appear; the harness shows its own
plain-language notice first. To get real UAC windows: Control Panel → User Accounts → Change User Account Control
settings → move the slider to the 3rd notch (default) – a security setting the owner changes, not the tool.

### Installed tools
Python packages: samsungtvws, websocket-client, requests, pytest, psutil, pywin32.
Not installed (and why): Tizen Studio/sdb – only deploys apps in developer mode, cannot touch settings; libCEC – useless
without a USB-CEC adapter (supported by `tv/cec.py` automatically once installed); ADB – TV is not Android.
