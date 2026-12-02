#!/usr/bin/env python3
"""SMW EXCOOP: Fire Flower palettes get Default / Custom presets. Idempotent (marker SMW_EXCOOP_PAL6).
Run AFTER apply_launcher_palette5.py.  Usage: python tools/apply_launcher_palette6.py <recomp-ui>"""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_PAL6"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_palette6: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
a = g.find('        eyebrow("FIRE FLOWER PALETTES");')
b = g.find('        if (ImGui::BeginTable("##smw_fire", 5)) {')
assert a > 0 and b > a, "fire anchors"
new_head = '''        eyebrow("FIRE FLOWER PALETTES");   // SMW_EXCOOP_PAL6
        bool fany = false;
        for (int i5 = 0; i5 < 15; ++i5) if (s5_fire[s_pl][i5] >= 0) fany = true;
        ImGui::TextColored(col(th.text), "Preset");
        ImGui::SameLine();
        if (ImGui::RadioButton("Default##fire", !fany) && fany) {
            for (int i5 = 0; i5 < 15; ++i5) s5_fire[s_pl][i5] = -1;
            ch5 = true; fany = false;
        }
        ImGui::SameLine();
        if (ImGui::RadioButton("Custom##fire", fany) && !fany) {
            static const int kSeed[15][2] = { {7, 0xB8B8B8}, {12, 0xF8F8F8}, {8, 0xFFFFFF}, {9, 0xA81800}, {10, 0xE83820}, {11, 0xF86850}, {-1, 0} };
            for (int i5 = 0; kSeed[i5][0] >= 0; ++i5) s5_fire[s_pl][kSeed[i5][0]] = kSeed[i5][1];
            ch5 = true; fany = true;
        }
        ImGui::TextColored(col(th.text_muted),
            "Default = the game's own Fire Flower colors. Custom = your colors while this player has the Fire Flower (x = game color).");
        if (fany)
'''
g = g[:a] + new_head + g[b:]
g = g.replace('        ImGui::TextColored(col(th.text_muted), "Yoshi color for each player (the Yoshi takes the color of whoever rides it).");',
              '        ImGui::TextColored(col(th.text_muted), "Yoshi color for each player (the Yoshi takes the color of whoever rides it).");   // ' + MARK)
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_palette6: applied.")
