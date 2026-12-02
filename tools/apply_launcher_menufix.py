#!/usr/bin/env python3
"""SMW EXCOOP: launcher menu fixes, safe to run on every build (idempotent).
 1. Only ONE "Player" button in the top bar (older patches could leave two -> ImGui ID conflict).
 2. Palette presets are only "Default" and "Custom".
Usage: python tools/apply_launcher_menufix.py <path-to-recomp-ui>
"""
import re
import sys
from pathlib import Path

BTN = re.compile(
    r'(?:[ \t]*ImGui::SameLine\(0, gap\);[^\n]*\n)?'
    r'[ \t]*if \(ImGui::Button\(ui_text\("(?:Player|Palette)"\), ImVec2\(w, px\(34\)\)\)\)\n'
    r'[ \t]*launcher_model_set_view\(m, LNG_VIEW_PLAYER\);\n')


def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_menufix: missing file: %s" % f)
    raw = f.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    # 1. one Player button
    ms = list(BTN.finditer(g))
    if len(ms) > 1:
        for m in reversed(ms[1:]):
            g = g[:m.start()] + g[m.end():]
        print("apply_launcher_menufix: removed %d duplicate Player button(s)." % (len(ms) - 1))
    g = g.replace('ui_text("Palette")', 'ui_text("Player")')
    # 2. presets: Default + Custom only
    loop = "    for (int p = 0; p < 6; ++p) {\n        ImGui::SameLine();\n        if (ImGui::RadioButton(kSmwPresetNames[p]"
    if loop in g:
        g = g.replace(loop, "    for (int p : {0, 5}) {  // SMW_PC_PORT_MENUFIX: Default + Custom only\n        ImGui::SameLine();\n        if (ImGui::RadioButton(kSmwPresetNames[p]", 1)
    old = "        launcher_palette_ref_load(s_ref);\n        s_loaded = true;\n"
    if old in g and "SMW_PC_PORT_MENUFIX: old presets" not in g:
        g = g.replace(old, "        launcher_palette_ref_load(s_ref);\n"
                      "        for (int pl = 0; pl < 2; ++pl)  // SMW_PC_PORT_MENUFIX: old presets 1..4 count as Custom\n"
                      "            if (s_presetv[pl] >= 1 && s_presetv[pl] <= 4) s_presetv[pl] = 5;\n"
                      "        s_loaded = true;\n", 1)
    if crlf:
        g = g.replace("\n", "\r\n")
    if g != raw.replace("\r\n", "\n") if not crlf else g != raw:
        f.write_bytes(g.encode("utf-8"))
        print("apply_launcher_menufix: applied.")
    else:
        print("apply_launcher_menufix: nothing to change.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
