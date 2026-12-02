#!/usr/bin/env python3
"""SMW EXCOOP: launcher palette tab gets two more categories under the player palettes:
"Fire Flower palettes" and "Yoshi palettes" (stored in palette_extra.ini). Idempotent (marker SMW_EXCOOP_PAL5).
Usage: python tools/apply_launcher_palette5.py <recomp-ui>   -- run AFTER apply_launcher_palette4.py"""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_PAL5"
root = Path(sys.argv[1])
def rd(p): return p.read_bytes().decode("utf-8", "surrogateescape")
def wr(p, s): p.write_bytes(s.encode("utf-8", "surrogateescape"))
def nl(s, like): return s.replace("\r\n", "\n").replace("\n", "\r\n" if like.count("\r\n") > like.count("\n") / 2 else "\n")
bc, bh, gi = root/"src/common/launcher_binds.c", root/"src/common/launcher_binds.h", root/"src/common/backends/imgui/launcher_imgui.cpp"
c, h, g = rd(bc), rd(bh), rd(gi)
if MARK in c:
    print("apply_launcher_palette5: nothing to change."); raise SystemExit(0)
if "SMW_PC_PORT_PALP2" not in c:
    raise SystemExit("apply_launcher_palette5: run apply_launcher_palette4.py first.")

BINDS = r'''

/* ---- SMW_EXCOOP_PAL5: Fire Flower + Yoshi palettes (palette_extra.ini) ---------- */
int launcher_pal3_load(int fire[2][15], int yoshi[8]) {
    char path[1024];
    for (int p = 0; p < 2; ++p) for (int i = 0; i < 15; ++i) fire[p][i] = -1;
    const int dflt[8] = { 8, 4, 6, 10, 8, 4, 6, 10 };
    for (int i = 0; i < 8; ++i) yoshi[i] = dflt[i];
    if (!smw_ini_path2("palette_extra.ini", path, sizeof(path))) return 0;
    FILE* f = fopen(path, "rb");
    if (!f) return 0;
    char line[256];
    while (fgets(line, sizeof(line), f)) {
        char* eq = strchr(line, '=');
        if (!eq || line[0] == ';') continue;
        *eq = '\0';
        char* v = eq + 1;
        while (*v == ' ') ++v;
        if (smw_strnicmp(line, "YoshiColor", 10) == 0) {
            int k = atoi(line + 10) - 1, x = atoi(v);
            if (k >= 0 && k < 8 && (x == 4 || x == 6 || x == 8 || x == 10)) yoshi[k] = x;
        } else if (smw_strnicmp(line, "Player2FireColor", 16) == 0) {
            int k = atoi(line + 16) - 1;
            if (k >= 0 && k < 15) fire[1][k] = smw_hex6(v);
        } else if (smw_strnicmp(line, "FireColor", 9) == 0) {
            int k = atoi(line + 9) - 1;
            if (k >= 0 && k < 15) fire[0][k] = smw_hex6(v);
        }
    }
    fclose(f);
    return 1;
}

int launcher_pal3_save(const int fire[2][15], const int yoshi[8]) {
    char path[1024];
    if (!smw_ini_path2("palette_extra.ini", path, sizeof(path))) return 0;
    FILE* f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP - Fire Flower and Yoshi palettes. Edited by the launcher.\r\n");
    for (int p = 0; p < 2; ++p)
        for (int i = 0; i < 15; ++i) {
            if (fire[p][i] < 0) fprintf(f, "%sFireColor%d = None\r\n", p ? "Player2" : "", i + 1);
            else fprintf(f, "%sFireColor%d = %06X\r\n", p ? "Player2" : "", i + 1, (unsigned)fire[p][i] & 0xFFFFFFu);
        }
    for (int i = 0; i < 8; ++i) fprintf(f, "YoshiColor%d = %d\r\n", i + 1, yoshi[i]);
    return fclose(f) == 0;
}
'''
HDR = '''int  launcher_pal3_load(int fire[2][15], int yoshi[8]);   /* SMW_EXCOOP_PAL5 */
int  launcher_pal3_save(const int fire[2][15], const int yoshi[8]);
'''
UI = r'''    // SMW_EXCOOP_PAL5: Fire Flower palettes + Yoshi palettes (under the player palettes)
    {
        static bool s5_loaded = false;
        static int s5_fire[2][15], s5_yoshi[8];
        if (!s5_loaded) { launcher_pal3_load(s5_fire, s5_yoshi); s5_loaded = true; }
        bool ch5 = false;
        ImGui::Dummy(ImVec2(0, px(6)));
        eyebrow("FIRE FLOWER PALETTES");
        ImGui::TextColored(col(th.text_muted),
            "Colors used while this player has the Fire Flower (same player as selected above). x = game color.");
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
                        if (ImGui::ColorButton("##fr", ImVec4(0.25f, 0.25f, 0.25f, 1.0f),
                                               ImGuiColorEditFlags_NoTooltip | ImGuiColorEditFlags_NoAlpha, ImVec2(px(44), px(28)))) {
                            v = 0xFFFFFF; ch5 = true;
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
        ImGui::Dummy(ImVec2(0, px(6)));
        eyebrow("YOSHI PALETTES");
        ImGui::TextColored(col(th.text_muted), "Yoshi color for each player (the Yoshi takes the color of whoever rides it).");
        static const char* const kYn[4] = { "Green", "Red", "Blue", "Yellow" };
        static const int kYv[4] = { 4, 6, 8, 10 };
        for (int pl = 0; pl < 8; ++pl) {
            ImGui::PushID(2000 + pl);
            ImGui::AlignTextToFramePadding();
            ImGui::TextColored(col(th.text), "Player %d", pl + 1);
            for (int q = 0; q < 4; ++q) {
                ImGui::SameLine();
                if (ImGui::RadioButton(kYn[q], s5_yoshi[pl] == kYv[q]) && s5_yoshi[pl] != kYv[q]) {
                    s5_yoshi[pl] = kYv[q]; ch5 = true;
                }
            }
            ImGui::PopID();
        }
        if (ch5) launcher_pal3_save(s5_fire, s5_yoshi);
    }
'''
a = '    if (ImGui::Button("Reset this player\'s colors")) {'
assert g.count(a) == 1, "palette panel anchor"
g = g.replace(a, nl(UI, g) + a, 1)
import re
m = list(re.finditer(r"int  launcher_pal2_save\([^;]*\);\r?\n", h))
assert len(m) == 1, "header anchor"
h = h[:m[0].end()] + nl(HDR, h) + h[m[0].end():]
c = c.rstrip("\r\n") + nl(BINDS, c)
wr(bc, c); wr(bh, h); wr(gi, g)
print("apply_launcher_palette5: applied.")
