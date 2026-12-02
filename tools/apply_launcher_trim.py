#!/usr/bin/env python3
"""SMW EXCOOP base: remove the Player tab, the Chat tab and the PLAY button beside NETPLAY.

Usage:  python tools/apply_launcher_trim.py <path-to-recomp-ui> [--check]
Run AFTER apply_launcher_nopalette.py. Idempotent (marker SMW_PC_PORT_TRIM).
 * "Player" and "Chat" top buttons are removed (the player name lives in Netplay now).
 * On Dashboard/Settings/Controller of a netplay build the PLAY button next to NETPLAY is hidden;
   PLAY stays on every other page and in builds without netplay.
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_TRIM"


def read(p): return p.read_bytes().decode("utf-8")
def write(p, s): p.write_bytes(s.encode("utf-8"))
def eol_of(t): return "\r\n" if t.count("\r\n") > t.count("\n") / 2 else "\n"


def cut_button(g, label):
    pat = (r"            if \(g_launcher_character_supported\) \{\r?\n"
           r"                ImGui::SameLine\(0, gap\);\r?\n"
           r"                if \(ImGui::Button\(ui_text\(\"" + label + r"\"\), ImVec2\(w, px\(34\)\)\)\)\r?\n"
           r"                    launcher_model_set_view\(m, LNG_VIEW_[A-Z_]+\);\r?\n"
           r"            \}\r?\n")
    ms = list(re.finditer(pat, g))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_trim: '%s' button matched %d times (expected 1)." % (label, len(ms)))
    return g[:ms[0].start()] + g[ms[0].end():]


def patch(root, check_only=False):
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not imgui.is_file():
        raise SystemExit("apply_launcher_trim: missing file: %s" % imgui)
    g = read(imgui)
    if MARK in g:
        print("apply_launcher_trim: already applied.")
        return 0
    g = cut_button(g, "Player")
    g = cut_button(g, "Chat")
    n = g.count("(g_launcher_character_supported ? 2 : 0)")
    if n != 1:
        raise SystemExit("apply_launcher_trim: nav count anchor matched %d times." % n)
    g = g.replace("(g_launcher_character_supported ? 2 : 0)", "0")
    pat = r"    if \(m->view == LNG_VIEW_NETPLAY_MODE\) return;\r?\n"
    ms = list(re.finditer(pat, g))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_trim: PLAY anchor matched %d times." % len(ms))
    nl = eol_of(g)
    add = ("    if (m->netplay_supported && !m->in_session &&" + nl +
           "        (m->view == LNG_VIEW_DASHBOARD || m->view == LNG_VIEW_SETTINGS ||" + nl +
           "         m->view == LNG_VIEW_CONTROLLER)) return;  // " + MARK + ": PLAY hidden beside NETPLAY" + nl)
    g = g[:ms[0].end()] + add + g[ms[0].end():]
    if check_only:
        print("apply_launcher_trim: all anchors found (no files written).")
        return 0
    write(imgui, g)
    print("apply_launcher_trim: applied (Player/Chat tabs and PLAY beside NETPLAY removed).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
