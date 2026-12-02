#!/usr/bin/env python3
"""SMW EXCOOP: launcher shows a clear message when the official server says `banned`. Idempotent."""
import sys
from pathlib import Path
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if "SMW_EXCOOP_BANNED" in g:
    print("apply_launcher_banned: nothing to change."); raise SystemExit(0)
nl = "\r\n" if g.count("\r\n") > g.count("\n") / 2 else "\n"
g = g.replace("\r\n", "\n")
a = '    if (std::strcmp(err, "need_players") == 0)\n'
assert g.count(a) == 1, "anchor"
g = g.replace(a, '    if (std::strcmp(err, "banned") == 0)   // SMW_EXCOOP_BANNED\n        std::snprintf(m->netplay_status, sizeof(m->netplay_status),\n                      "You are banned from the official SMW EXCOOP server.");\n    else if (std::strcmp(err, "need_players") == 0)\n', 1)
if nl == "\r\n": g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_banned: applied.")
