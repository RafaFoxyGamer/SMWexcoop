#!/usr/bin/env python3
"""SMW EXCOOP base: remove the "Remade Multiplayer" option (the remade multiplayer is always on).

Usage:  python tools/apply_launcher_noexcoop.py <path-to-recomp-ui>
Run AFTER apply_launcher_onlinecmd.py. Idempotent (marker SMW_PC_PORT_NOEXCOOP).
Removes the Settings card call and the Lobby Settings line; leaves the helper functions unused.
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_NOEXCOOP"


def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_noexcoop: missing file: %s" % f)
    raw = f.read_bytes().decode("utf-8")
    if MARK in raw:
        print("apply_launcher_noexcoop: already applied.")
        return
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    g = g.replace("    draw_excoop_panel(m, th);  // SMW_PC_PORT_EXCOOP\n",
                  "    (void)&draw_excoop_panel;  // " + MARK + ": option removed, multiplayer is always on\n")
    out, skip = [], False
    for ln in g.split("\n"):
        if "SMW_PC_PORT_ONLINECMD" in ln and "rm_on" in ln:
            out.append("    // " + MARK)
            skip = True
        elif skip and ("rm_on" in ln or "Always ON in online" in ln):
            skip = "Always ON in online" not in ln
        else:
            skip = False
            out.append(ln)
    g = "\n".join(out)
    if MARK not in g:
        g = g.replace("static void draw_excoop_panel(", "// " + MARK + "\nstatic void draw_excoop_panel(", 1)
    if crlf:
        g = g.replace("\n", "\r\n")
    f.write_bytes(g.encode("utf-8"))
    print("apply_launcher_noexcoop: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
