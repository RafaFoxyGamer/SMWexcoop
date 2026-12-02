#!/usr/bin/env python3
"""SMW EXCOOP base: hide the palette panel (custom palettes removed for now).

Usage:  python tools/apply_launcher_nopalette.py <path-to-recomp-ui> [--check]
Run AFTER apply_launcher_palette4.py. Idempotent (marker SMW_PC_PORT_NOPALETTE).
To bring the panel back later, stop running this script (and restore recomp-ui).
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_NOPALETTE"


def read(p): return p.read_bytes().decode("utf-8")
def write(p, s): p.write_bytes(s.encode("utf-8"))
def eol_of(t): return "\r\n" if t.count("\r\n") > t.count("\n") / 2 else "\n"


def patch(root, check_only=False):
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not imgui.is_file():
        raise SystemExit("apply_launcher_nopalette: missing file: %s" % imgui)
    g = read(imgui)
    if MARK in g:
        print("apply_launcher_nopalette: already applied.")
        return 0
    pat = r"(void draw_character_panel\(LauncherModel\* m, const LauncherTheme& th\) \{\r?\n)"
    ms = list(re.finditer(pat, g))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_nopalette: draw_character_panel matched %d times (expected 1)." % len(ms))
    nl = eol_of(g)
    ins = ("    (void)m; (void)th;" + nl +
           "    if (true) return;  // " + MARK + ": custom palettes removed for now" + nl)
    g = g[:ms[0].end()] + ins + g[ms[0].end():]
    # the Local 2 Controller card no longer points to a palette page
    g = re.sub(r'"Set Player 2\'s controls under Settings > Controller and Player 2\'s "(\s*)"colors under Player > Palette\. Pick 2 Player in the save menu\."',
               r'"Set Player 2\'s controls under Settings > Controller. "\1"Pick 2 Player in the save menu."', g)
    if check_only:
        print("apply_launcher_nopalette: anchor found (no files written).")
        return 0
    write(imgui, g)
    print("apply_launcher_nopalette: applied (palette panel hidden).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
