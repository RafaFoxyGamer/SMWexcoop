#!/usr/bin/env python3
"""SMW EXCOOP base: single Netplay entry (LAN / Online / Local 2 Controller).

Usage:  python tools/apply_launcher_netmodes.py <path-to-recomp-ui> [--check]
Run AFTER apply_launcher_netjoin.py. Idempotent (marker SMW_PC_PORT_NETMODES).

 * Removes the top "Host Game" / "Join Game" buttons (the NETPLAY button beside PLAY,
   with LAN / Direct IP and Online, is the only netplay entry).
 * Adds a third mode card "Local 2 Controller": two players on this PC, then starts
   the game normally (no network).
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_NETMODES"

LOCAL_CARD = r'''
    // SMW_PC_PORT_NETMODES: local 2-controller co-op (no network).
    ImGui::SetCursorScreenPos(ImVec2(row.x, row.y + px(215)));
    if (np_mode_card(th, "local2p", "Local 2 Controller",
                     "Two players on this PC, each with a controller (or keyboard). "
                     "Set Player 2's controls under Settings > Controller and Player 2's "
                     "colors under Player > Palette. Pick 2 Player in the save menu.",
                     card_w, false)) {
        if (launcher_model_can_launch(m)) m->action = LNG_ACTION_LAUNCH;
        else std::snprintf(m->netplay_status, sizeof(m->netplay_status),
                           "Cannot start: select your ROM first.");
    }
    if (m->netplay_status[0]) {
        ImGui::TextColored(col(th.warn), "%s", m->netplay_status);
    }
'''


def read(p): return p.read_bytes().decode("utf-8")
def write(p, s): p.write_bytes(s.encode("utf-8"))
def eol_of(t): return "\r\n" if t.count("\r\n") > t.count("\n") / 2 else "\n"
def fx(s, text): return s.replace("\r\n", "\n").replace("\n", eol_of(text))


def patch(root, check_only=False):
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not imgui.is_file():
        raise SystemExit("apply_launcher_netmodes: missing file: %s" % imgui)
    g = read(imgui)
    if MARK in g:
        print("apply_launcher_netmodes: already applied.")
        return 0
    if "SMW_PC_PORT_NETJOIN" not in g:
        raise SystemExit("apply_launcher_netmodes: run tools/apply_launcher_netjoin.py first.")

    pat = (r"            if \(g_launcher_character_supported\) \{\r?\n"
           r"                ImGui::SameLine\(0, gap\);\r?\n"
           r"                if \(ImGui::Button\(ui_text\(\"Host Game\"\).*?\r?\n            \}\r?\n")
    ms = list(re.finditer(pat, g, re.S))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_netmodes: Host/Join buttons anchor matched %d times." % len(ms))
    g = g[:ms[0].start()] + g[ms[0].end():]

    n = g.count("(g_launcher_character_supported ? 4 : 0)")
    if n != 1:
        raise SystemExit("apply_launcher_netmodes: nav count anchor matched %d times." % n)
    g = g.replace("(g_launcher_character_supported ? 4 : 0)", "(g_launcher_character_supported ? 2 : 0)")

    anchor = r"(    ImGui::SetCursorScreenPos\(ImVec2\(row\.x, row\.y \+ px\(190\)\)\);\r?\n    if \(offered && acct == RECOMP_LAUNCHER_ACCOUNT_SIGNED_IN\) \{)"
    ms = list(re.finditer(anchor, g))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_netmodes: mode page anchor matched %d times." % len(ms))
    g = g[:ms[0].start()] + fx(LOCAL_CARD, g).lstrip("\r\n") + eol_of(g) + g[ms[0].start():]

    if check_only:
        print("apply_launcher_netmodes: all anchors found (no files written).")
        return 0
    write(imgui, g)
    print("apply_launcher_netmodes: applied (Netplay modes, Host/Join tabs removed).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
