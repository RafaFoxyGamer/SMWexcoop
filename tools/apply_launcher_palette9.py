#!/usr/bin/env python3
"""SMW EXCOOP: fix duplicate-ID bug in the Fire/Yoshi preset radios and show the game's own Fire Flower colors
in Default (like the normal palette). Idempotent (SMW_EXCOOP_PAL9). Run AFTER apply_launcher_palette8.py."""
import re, sys
from pathlib import Path
MARK = "SMW_EXCOOP_PAL9"
root = Path(sys.argv[1])
def rd(p): return p.read_bytes().decode("utf-8", "surrogateescape")
bc, bh, gi = root/"src/common/launcher_binds.c", root/"src/common/launcher_binds.h", root/"src/common/backends/imgui/launcher_imgui.cpp"
c, h, g = rd(bc), rd(bh), rd(gi)
if MARK in c:
    print("apply_launcher_palette9: nothing to change."); raise SystemExit(0)
cl, hl, gl = [x.count("\r\n") > x.count("\n") / 2 for x in (c, h, g)]
c, h, g = [x.replace("\r\n", "\n") for x in (c, h, g)]
def rep(s, a, b):
    assert s.count(a) == 1, a[:70]
    return s.replace(a, b, 1)
c += '''
/* SMW_EXCOOP_PAL9: Fire Flower original colors observed in game (palette_ref.ini, FireRefN). */
void launcher_fire_ref_load(int ref[15]) {
    char path[1024];
    for (int i = 0; i < 15; ++i) ref[i] = -1;
    if (!smw_ini_path2("palette_ref.ini", path, sizeof(path))) return;
    FILE* f = fopen(path, "rb");
    if (!f) return;
    char line[128];
    while (fgets(line, sizeof(line), f)) {
        if (smw_strnicmp(line, "FireRef", 7) != 0) continue;
        int idx = atoi(line + 7) - 1;
        char* eq = strchr(line, '=');
        if (!eq || idx < 0 || idx >= 15) continue;
        char* end = NULL;
        unsigned long x = strtoul(eq + 1, &end, 16);
        if (end != eq + 1) ref[idx] = (int)(x & 0xFFFFFFu);
    }
    fclose(f);
}
'''
m = list(re.finditer(r"int  launcher_pal3_save\([^;]*\);\n", h)); assert len(m) == 1
h = h[:m[0].end()] + "void launcher_fire_ref_load(int ref[15]);   /* SMW_EXCOOP_PAL9 */\n" + h[m[0].end():]
a = g.find('        eyebrow("FIRE FLOWER PALETTES");')
b = g.find('        ImGui::Dummy(ImVec2(0, px(6)));\n        eyebrow("YOSHI PALETTES");')
assert 0 < a < b
NEW = '''        eyebrow("FIRE FLOWER PALETTES");   // SMW_EXCOOP_PAL9
        ImGui::PushID("fire_sec");
        static int s5_fref[15];
        static bool s5_fref_ok = false;
        if (!s5_fref_ok || ImGui::GetFrameCount() % 120 == 0) { launcher_fire_ref_load(s5_fref); s5_fref_ok = true; }
        bool fany = false;
        for (int i5 = 0; i5 < 15; ++i5) if (s5_fire[s_pl][i5] >= 0) fany = true;
        auto seed_custom = [&]() {
            static const int kSeed[7][2] = { {7, 0xB8B8B8}, {12, 0xF8F8F8}, {8, 0xFFFFFF}, {9, 0xA81800}, {10, 0xE83820}, {11, 0xF86850}, {-1, 0} };
            bool got = false;
            for (int i5 = 0; i5 < 15; ++i5) if (s5_fref[i5] >= 0) { s5_fire[s_pl][i5] = s5_fref[i5]; got = true; }
            if (!got) for (int i5 = 0; kSeed[i5][0] >= 0; ++i5) s5_fire[s_pl][kSeed[i5][0]] = kSeed[i5][1];
            ch5 = true; fany = true;
        };
        ImGui::TextColored(col(th.text), "Preset");
        ImGui::SameLine();
        if (ImGui::RadioButton("Default", !fany) && fany) {
            for (int i5 = 0; i5 < 15; ++i5) s5_fire[s_pl][i5] = -1;
            ch5 = true; fany = false;
        }
        ImGui::SameLine();
        if (ImGui::RadioButton("Custom", fany) && !fany) seed_custom();
        ImGui::TextColored(col(th.text_muted),
            "Default = the game's own Fire Flower colors (shown after you play once with the flower). Custom = your colors while this player has the Fire Flower (x = game color).");
        if (ImGui::BeginTable("##smw_fire", 5)) {
            ImGui::TableSetupColumn("##g", ImGuiTableColumnFlags_WidthFixed, px(200));
            for (int c5 = 0; c5 < 4; ++c5) ImGui::TableSetupColumn("##x");
            for (const SmwPalGroup& grp : kSmwPalGroups) {
                ImGui::TableNextRow();
                ImGui::TableSetColumnIndex(0);
                ImGui::AlignTextToFramePadding();
                ImGui::TextColored(col(th.text), "%s", grp.name);
                for (int k = 0; k < grp.n; ++k) {
                    ImGui::TableSetColumnIndex(1 + k);
                    const int slot = grp.p[k].slot;
                    int& v = s5_fire[s_pl][slot];
                    ImGui::PushID(1000 + slot);
                    if (v < 0) {
                        const int rc = s5_fref[slot];
                        const ImVec4 rv = rc >= 0 ? ImVec4(((rc >> 16) & 255) / 255.0f, ((rc >> 8) & 255) / 255.0f, (rc & 255) / 255.0f, 1.0f)
                                                  : ImVec4(0.25f, 0.25f, 0.25f, 1.0f);
                        if (ImGui::ColorButton("##fr", rv, ImGuiColorEditFlags_NoTooltip | ImGuiColorEditFlags_NoAlpha, ImVec2(px(44), px(28)))) {
                            if (!fany) seed_custom(); else { v = rc >= 0 ? rc : 0xFFFFFF; ch5 = true; }
                        }
                    } else {
                        float c3[3] = { ((v >> 16) & 255) / 255.0f, ((v >> 8) & 255) / 255.0f, (v & 255) / 255.0f };
                        if (ImGui::ColorEdit3("##fc", c3, ImGuiColorEditFlags_NoInputs | ImGuiColorEditFlags_NoLabel)) {
                            v = ((int)(c3[0] * 255.0f + 0.5f) << 16) | ((int)(c3[1] * 255.0f + 0.5f) << 8) | (int)(c3[2] * 255.0f + 0.5f);
                            ch5 = true;
                        }
                        ImGui::SameLine();
                        if (ImGui::SmallButton("x")) { v = -1; ch5 = true; }
                    }
                    ImGui::TextColored(col(th.text), "%s", grp.p[k].shade);
                    ImGui::PopID();
                }
            }
            ImGui::EndTable();
        }
        ImGui::PopID();
'''
g = g[:a] + NEW + g[b:]
g = rep(g, '        {   // SMW_EXCOOP_PAL7: only your own Yoshi color', '        {   ImGui::PushID("yoshi_sel");   // SMW_EXCOOP_PAL7: only your own Yoshi color')
g = rep(g, '        }\n        if (ch5) launcher_pal3_save', '            ImGui::PopID();\n        }\n        if (ch5) launcher_pal3_save')
if cl: c = c.replace("\n", "\r\n")
if hl: h = h.replace("\n", "\r\n")
if gl: g = g.replace("\n", "\r\n")
bc.write_bytes(c.encode("utf-8", "surrogateescape")); bh.write_bytes(h.encode("utf-8", "surrogateescape")); gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_palette9: applied.")
