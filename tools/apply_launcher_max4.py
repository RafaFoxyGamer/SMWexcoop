#!/usr/bin/env python3
"""SMW EXCOOP beta (v149): rooms hold at most 4 players. The Max Players list still shows 5..8 but greyed out (prepared for later).
Run AFTER apply_launcher_fixedserver.py. Idempotent (SMW_EXCOOP_MAX4)."""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_MAX4"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_max4: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
def rep(a, b):
    global g
    assert g.count(a) == 1, a[:70]
    g = g.replace(a, b, 1)
rep("    if (n > sync_max) n = sync_max;\n    m->netplay_host_max_players = n;",
    "    if (n > sync_max) n = sync_max;\n    if (n > 4) n = 4;   // " + MARK + ": beta = 4 players\n    m->netplay_host_max_players = n;")
rep("for (int n = 2; n <= sync_max; ++n) {", "for (int n = 2; n <= sync_max && n <= 8; ++n) {")
rep("                    if (ImGui::Selectable(label, selected))\n                    {",
    "                    if (ImGui::Selectable(label, selected, n > 4 ? ImGuiSelectableFlags_Disabled : 0) && n <= 4)\n                    {")
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_max4: applied.")
