"""Dev tool: render the TV cards + wizard and screenshot ONLY the TV area and the wizard window."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import ImageGrab  # noqa: E402

from hdmiharness.gui import wizard  # noqa: E402
from hdmiharness.win import hotspot  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "."
w = wizard.Wizard()
ssid, pw = hotspot.credentials()
x, y, tw, th = wizard.tv_rect()


def tv_box():
    return (x, y, x + tw, y + th)


def win_box():
    w.root.update()
    return (w.root.winfo_rootx(), w.root.winfo_rooty(),
            w.root.winfo_rootx() + w.root.winfo_width(), w.root.winfo_rooty() + w.root.winfo_height())


def step1():
    ImageGrab.grab(win_box(), all_screens=True).save(os.path.join(OUT, "pv_laptop.png"))
    w.card.show_wired()
    w.root.after(900, step2)


def step2():
    ImageGrab.grab(tv_box(), all_screens=True).save(os.path.join(OUT, "pv_tv_wired.png"))
    w.card.show_wifi(ssid, pw)
    w.root.after(900, step3)


def step3():
    ImageGrab.grab(tv_box(), all_screens=True).save(os.path.join(OUT, "pv_tv_wifi.png"))
    w.quit()


w.root.after(1200, step1)
w.run()
