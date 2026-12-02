#!/usr/bin/env python3
"""SMW EXCOOP: online only. The LAN / Direct IP mode card is removed; Online cards move to the left column.
Usage: python tools/apply_launcher_onlineonly.py <path-to-recomp-ui>   (run after apply_launcher_oneplayer.py; idempotent)
"""
import re
import sys
from pathlib import Path


def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_onlineonly: missing file: %s" % f)
    raw = f.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    before = g
    m = re.search(r'    if \(np_mode_card\(th, "lan", "LAN / Direct IP",\n.*?np_enter_netplay\(m, 1\);\n    \}\n\n', g, re.S)
    if m:
        g = g[:m.start()] + "    // SMW_EXCOOP_ONLINE_ONLY: no LAN / Direct IP card\n" + g[m.end():]
        g = g.replace("    ImGui::SetCursorScreenPos(ImVec2(row.x + card_w + px(24), row.y));\n    const bool offered",
                      "    ImGui::SetCursorScreenPos(ImVec2(row.x, row.y));\n    const bool offered", 1)
        g = g.replace("ImGui::SetCursorScreenPos(ImVec2(row.x + card_w + px(24), row.y + px(215)));\n    {\n        char ourl",
                      "ImGui::SetCursorScreenPos(ImVec2(row.x, row.y + px(215)));\n    {\n        char ourl", 1)
    g = g.replace("    ImGui::SetCursorScreenPos(ImVec2(row.x, row.y + px(215)));\n    // SMW_PC_PORT_ONEPLAYER: Local 2 Controller removed\n",
                  "    ImGui::SetCursorScreenPos(ImVec2(row.x, row.y + px(440)));\n    // SMW_PC_PORT_ONEPLAYER: Local 2 Controller removed\n", 1)
    if g == before:
        print("apply_launcher_onlineonly: nothing to change.")
        return
    f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8"))
    print("apply_launcher_onlineonly: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
