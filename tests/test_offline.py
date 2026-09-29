"""Offline unit tests - no TV or GPU access needed (run: python -m pytest tests)."""

import ctypes
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hdmiharness import edid, profile  # noqa: E402
from hdmiharness.win import ccd  # noqa: E402
from hdmiharness.win.modes import Mode  # noqa: E402

FIX = os.path.join(os.path.dirname(__file__), "fixtures", "samsung_SAM720D_2022.bin")


@pytest.fixture(scope="module")
def e():
    return edid.parse(open(FIX, "rb").read())


# driver mode list as NVIDIA offered it for this TV (subset)
DRIVER_MODES = [Mode(*m) for m in [
    (4096, 2160, 60), (3840, 2160, 60), (3840, 2160, 59), (3840, 2160, 50), (3840, 2160, 30),
    (3840, 2160, 29), (3840, 2160, 24), (2560, 1600, 30), (2560, 1440, 60), (2560, 1440, 59),
    (1920, 1200, 60), (1920, 1080, 60), (1920, 1080, 59), (1920, 1080, 50), (1920, 1080, 30),
    (1280, 720, 60)]]


# ---------------- struct layouts must match the Windows SDK exactly
def test_ccd_struct_sizes():
    assert ctypes.sizeof(ccd.PATH_INFO) == 72
    assert ctypes.sizeof(ccd.MODE_INFO) == 64
    assert ctypes.sizeof(ccd.TARGET_DEVICE_NAME) == 420


# ---------------- EDID
def test_identity(e):
    assert e.valid_header and e.checksums_ok == [True, True]
    assert (e.manufacturer, e.name, e.year) == ("SAM", "SAMSUNG", 2022)
    assert e.product_code == 0x720D


def test_native_and_preferred(e):
    assert e.native == (3840, 2160)
    assert (e.preferred.w, e.preferred.h, round(e.preferred.hz)) == (3840, 2160, 30)
    assert e.preferred.pixel_clock_mhz == 297.0


def test_hdmi_blocks(e):
    assert e.is_hdmi
    assert e.hdmi_vsdb["max_tmds_mhz"] == 340
    assert e.hdmi_vsdb["physical_address"] == "1.0.0.0"
    assert set(e.hdmi_vsdb["deep_color"]) == {"30bit", "36bit"}
    assert e.hf_vsdb == {}
    assert e.input_signal_plus is False


def test_y420_and_hdr(e):
    assert set(e.y420_only_vics) == {96, 97, 101, 102}
    assert "PQ/HDR10" in e.hdr["eotf"] and "HLG" in e.hdr["eotf"]


def test_range_limits(e):
    assert e.range_limits["max_pixel_clock_mhz"] == 300
    assert (e.range_limits["v_min_hz"], e.range_limits["v_max_hz"]) == (24, 75)


def test_1440p_dtd(e):
    t = [t for t in e.timings if (t.w, t.h) == (2560, 1440)]
    assert t and t[0].pixel_clock_mhz == 241.5


def test_corrupt_edid_detected():
    raw = bytearray(open(FIX, "rb").read())
    raw[30] ^= 0xFF
    bad = edid.parse(bytes(raw))
    assert not bad.checksums_ok[0] and bad.problems


def test_short_edid():
    assert edid.parse(b"\x00" * 10).problems


# ---------------- profile engine
def test_link_limit(e):
    assert profile.link_limit_mhz(e, 340) == 300
    assert profile.link_limit_mhz(e, 165) == 165


def test_encodings(e):
    ev = {(c.w, c.h, c.hz): c for c in profile.evaluate(e, DRIVER_MODES, 340)}
    assert ev[(3840, 2160, 30)].encoding == "RGB"
    assert ev[(3840, 2160, 60)].encoding == "YCbCr420"
    assert ev[(1920, 1080, 60)].encoding == "RGB"
    assert ev[(2560, 1600, 30)].scaling == "gpu-scaled"


def test_profiles_pick(e):
    pick = lambda p: (lambda c: (c.w, c.h, c.hz))(profile.pick(e, DRIVER_MODES, 340, p))
    assert pick("balanced") == (2560, 1440, 60)
    assert pick("clarity") == (3840, 2160, 30)
    assert pick("speed") == (1920, 1080, 60)
    assert pick("safe") == (1920, 1080, 60)


def test_hdmi_1_0_source_limits_4k(e):
    # a 165 MHz (single-link DVI / HDMI 1.0) source must never get 4K
    c = profile.pick(e, DRIVER_MODES, 165, "clarity")
    assert c.pixel_clock_mhz <= 165


def test_exclude_rejected(e):
    c = profile.pick(e, DRIVER_MODES, 340, "balanced", exclude={(2560, 1440, 60), (2560, 1440, 59)})
    assert (c.w, c.h) != (2560, 1440)


def test_cvt_estimate_reasonable():
    assert 138 < profile.cvt_rb_clock_mhz(1920, 1080, 60) < 150


# ---------------- agent pause file
def test_agent_pause_roundtrip():
    from hdmiharness import agent
    agent.pause(5)
    assert agent.paused()
    agent.resume()
    assert not agent.paused()
