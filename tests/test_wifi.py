"""Wi-Fi analysis tests on real netsh output captured 2026-09-25 (the owner's phone hotspot, renamed Gorilla)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hdmiharness.win import hotspot, wifi  # noqa: E402

FX = os.path.join(os.path.dirname(__file__), "fixtures")


def _read(name):
    raw = open(os.path.join(FX, name), "rb").read()
    for enc in ("utf-8-sig", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1")


def test_parse_interface():
    i = wifi.parse_interfaces(_read("netsh_interfaces_gorilla.txt"))[0]
    assert i["SSID"] == "Gorilla" and i["Authentication"] == "WPA3-Personal" and i["Channel"] == "1"


def test_hidden_and_wpa3_detected():
    text = _read("netsh_networks_gorilla.txt")
    nets = wifi.parse_networks(text)
    conn = wifi.parse_interfaces(_read("netsh_interfaces_gorilla.txt"))[0]
    rep = wifi.analyze("Gorilla", conn, nets, text)
    kinds = " ".join(f[1] for f in rep["findings"])
    assert not rep["visible_by_name"]
    assert "HIDDEN" in kinds and "WPA3-only" in kinds


def test_visible_wpa2_network_is_ok():
    text = ("SSID 1 : Home\n    Network type            : Infrastructure\n"
            "    Authentication          : WPA2-Personal\n    Encryption              : CCMP\n"
            "    BSSID 1                 : aa:bb:cc:dd:ee:ff\n         Signal             : 80%\n"
            "         Band               : 2.4 GHz\n         Channel            : 6\n")
    nets = wifi.parse_networks(text)
    rep = wifi.analyze("Home", conn={}, nets=nets, raw=text)
    assert rep["visible_by_name"] and rep["findings"] == []
    assert [n["ssid"] for n in wifi.tv_friendly(nets)] == ["Home"]


def test_6ghz_and_channel_13_flagged():
    for band, ch, word in (("6 GHz", "37", "6 GHz"), ("2.4 GHz", "13", "channel 13")):
        conn = {"SSID": "X", "AP BSSID": "aa", "Band": band, "Channel": ch, "Authentication": "WPA2-Personal"}
        rep = wifi.analyze("X", conn, nets=[{"ssid": "X", "bssid": "aa"}])
        assert any(word in f[1] for f in rep["findings"]), rep


def test_easy_password():
    for _ in range(200):
        p = hotspot.easy_password()
        assert len(p) == 10 and p.isdigit() and "0" not in p and "1" not in p
        assert not any(p[i] == p[i + 1] == p[i + 2] for i in range(8))
