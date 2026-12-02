#!/usr/bin/env python3
"""SMW EXCOOP: Max Players can be 1 (solo room: the host may press PLAY alone). Idempotent (SMW_EXCOOP_SOLO).
Usage: python tools/apply_launcher_solo.py <recomp-ui>"""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_SOLO"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_solo: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
def rep(a, b):
    global g
    assert g.count(a) == 1, a[:70]
    g = g.replace(a, b, 1)
rep('    int n = m->netplay_host_max_players;\n    if (n < 2) n = 2;', '    int n = m->netplay_host_max_players;\n    if (n < 1) n = 1;   // ' + MARK)
rep('                for (int n = 2; n <= sync_max; ++n) {\n                    char label[8];', '                for (int n = 1; n <= sync_max; ++n) {\n                    char label[8];')
rep('        const bool can_start = s.seated_players >= 2 &&', '        const bool solo_room = m->netplay_host_max_players <= 1;   // ' + MARK + '\n        const bool can_start = (s.seated_players >= 2 || (solo_room && s.seated_players >= 1)) &&')
rep('            s.seated_players < 2\n                ? "Waiting for another player to join"', '            (s.seated_players < 2 && !solo_room)\n                ? "Waiting for another player to join"')
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_solo: applied.")
