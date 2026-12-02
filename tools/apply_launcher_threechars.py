#!/usr/bin/env python3
"""SMW EXCOOP beta (v148): only Mario, Luigi and Toad are selectable looks in the launcher (Wario/Waluigi/Yoshi hidden).
Run AFTER apply_launcher_toad.py. Idempotent (SMW_EXCOOP_THREECHARS)."""
import re, sys
from pathlib import Path
MARK = "SMW_EXCOOP_THREECHARS"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_threechars: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
n = 0
g, c = re.subn(r"(for \(int k = 0; k < )\d(; \+\+k\)\n\s+if \(ImGui::Selectable\(kLookNames)", r"\g<1>3\2", g); n += c
g, c = re.subn(r"(kLookNames\[\(s_look\[pl\] >= 0 && s_look\[pl\] < )\d\)", r"\g<1>3)", g); n += c
if n == 0:
    raise SystemExit("apply_launcher_threechars: anchors not found (run after apply_launcher_toad.py)")
g = g.replace("static void draw_settings(", "/* " + MARK + " */\nstatic void draw_settings(", 1) if "static void draw_settings(" in g else g + "\n// " + MARK + "\n"
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_threechars: applied (%d edits)." % n)
