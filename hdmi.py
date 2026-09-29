import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Non-ASCII text must never crash a redirected / cp1252 console
for _s in (sys.stdout, sys.stderr):
    if _s is not None and hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")


def _bare(cmd):
    """doctor / setup must work on a brand-new computer where the Python packages
    are not installed yet, so they run before anything that imports them."""
    from hdmiharness import env
    if cmd == "doctor":
        ok = env.print_scan(env.scan())
        print("\nREADY" if ok else "\nMISSING REQUIRED ITEMS - run START (setup) to install them")
        return 0 if ok else 1
    ok = env.setup()
    print("\nSETUP OK" if ok else "\nSETUP INCOMPLETE")
    return 0 if ok else 1


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args[:1] in (["doctor"], ["setup"]):
        sys.exit(_bare(args[0]))
    if sys.platform != "win32":
        print("HDMI Harness controls Windows display drivers (Windows 10/11 only).\n"
              "On this system you can run: python hdmi.py doctor   and the offline tests (pytest tests).")
        sys.exit(2)
    from hdmiharness.cli import main  # noqa: E402
    sys.exit(main())
