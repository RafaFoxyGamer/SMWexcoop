#!/usr/bin/env python3
"""SMW EXCOOP base: palette for Player 1 AND Player 2 (+ Default/Mario/Luigi/Wario/Waluigi/Custom).

Usage:  python tools/apply_launcher_palette4.py <path-to-recomp-ui> [--check]
Run AFTER apply_launcher_palette3.py. Idempotent (marker SMW_PC_PORT_PALP2).

character.ini keys: Preset / MarioColor1..15 / CustomColor1..15 (Player 1) and
Player2Preset / Player2Color1..15 / Player2CustomColor1..15 (Player 2).
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_PALP2"

BINDS_C = r'''

/* ---- SMW_PC_PORT_PALP2: palette presets + colors for two players -------------- */
static const char* const kSmwPresetIni[6] = { "Default", "Mario", "Luigi", "Wario", "Waluigi", "Custom" };

static int smw_preset_from_name(const char* v) {
    for (int i = 0; i < 6; ++i)
        if (smw_strnicmp(v, kSmwPresetIni[i], (int)strlen(kSmwPresetIni[i]) + 1) == 0) return i;
    return 0;
}

int launcher_pal2_load(int preset[2], int* calib, int act[2][15], int custom[2][15]) {
    char path[1024];
    int have[2] = { 0, 0 };
    preset[0] = preset[1] = 0; *calib = 0;
    for (int p = 0; p < 2; ++p) for (int i = 0; i < 15; ++i) act[p][i] = custom[p][i] = -1;
    if (!smw_ini_path2("character.ini", path, sizeof(path))) return 0;
    FILE* f = fopen(path, "rb");
    if (!f) return 0;
    char line[256];
    while (fgets(line, sizeof(line), f)) {
        if (line[0] == ';' || line[0] == '#') continue;
        char* eq = strchr(line, '=');
        if (!eq) continue;
        *eq = '\0';
        char* k = line; char* v = eq + 1;
        while (*k == ' ' || *k == '\t') ++k;
        char* e = k + strlen(k);
        while (e > k && (e[-1] == ' ' || e[-1] == '\t')) *--e = '\0';
        while (*v == ' ' || *v == '\t') ++v;
        e = v + strlen(v);
        while (e > v && (e[-1] == ' ' || e[-1] == '\t' || e[-1] == '\r' || e[-1] == '\n')) *--e = '\0';
        if (smw_strnicmp(k, "Preset", 7) == 0 && !k[6]) { have[0] = 1; preset[0] = smw_preset_from_name(v); continue; }
        if (smw_strnicmp(k, "Player2Preset", 14) == 0 && !k[13]) { have[1] = 1; preset[1] = smw_preset_from_name(v); continue; }
        if (smw_strnicmp(k, "CalibrationMode", 16) == 0 && !k[15]) { *calib = atoi(v) != 0; continue; }
        struct { const char* pre; int pl; int cust; } kinds[4] = {
            { "MarioColor", 0, 0 }, { "CustomColor", 0, 1 }, { "Player2Color", 1, 0 }, { "Player2CustomColor", 1, 1 } };
        for (int q = 0; q < 4; ++q) {
            size_t pn = strlen(kinds[q].pre);
            if (smw_strnicmp(k, kinds[q].pre, (int)pn) != 0) continue;
            int idx = atoi(k + pn) - 1;
            if (idx < 0 || idx >= 15) break;
            int c = smw_hex6(v);
            if (kinds[q].cust) custom[kinds[q].pl][idx] = c; else act[kinds[q].pl][idx] = c;
            break;
        }
    }
    fclose(f);
    for (int p = 0; p < 2; ++p) {
        int any = 0;
        for (int i = 0; i < 15; ++i) if (act[p][i] >= 0) any = 1;
        if (!any) { if (preset[p] != 5) preset[p] = 0; }        /* old "Mario" meant: game colors */
        else if (!have[p] || preset[p] == 0) { preset[p] = 5; for (int i = 0; i < 15; ++i) custom[p][i] = act[p][i]; }
    }
    return 1;
}

int launcher_pal2_save(const int preset[2], int calib, const int act[2][15], const int custom[2][15]) {
    char path[1024];
    if (!smw_ini_path2("character.ini", path, sizeof(path))) return 0;
    FILE* f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP - palette (Player 1 and Player 2). Edited by the launcher.\r\n");
    fprintf(f, "Character = Mario\r\nPreset = %s\r\nPlayer2Preset = %s\r\nCalibrationMode = %d\r\n",
            kSmwPresetIni[(preset[0] >= 0 && preset[0] < 6) ? preset[0] : 0],
            kSmwPresetIni[(preset[1] >= 0 && preset[1] < 6) ? preset[1] : 0], calib ? 1 : 0);
    static const char* const kPre[2][2] = { { "MarioColor", "CustomColor" }, { "Player2Color", "Player2CustomColor" } };
    for (int p = 0; p < 2; ++p)
        for (int w = 0; w < 2; ++w) {
            const int* src = w ? custom[p] : act[p];
            for (int i = 0; i < 15; ++i) {
                if (src[i] < 0) fprintf(f, "%s%d = None\r\n", kPre[p][w], i + 1);
                else fprintf(f, "%s%d = %06X\r\n", kPre[p][w], i + 1, (unsigned)src[i] & 0xFFFFFFu);
            }
        }
    return fclose(f) == 0;
}
'''

HEADER_DECL = '''/* SMW_PC_PORT_PALP2 */
int  launcher_pal2_load(int preset[2], int* calib, int act[2][15], int custom[2][15]);
int  launcher_pal2_save(const int preset[2], int calib, const int act[2][15], const int custom[2][15]);
'''

PANEL = r'''// SMW_PC_PORT_PALENG / SMW_PC_PORT_PALPRESETS / SMW_PC_PORT_PALP2 (per-player): palette presets + free colors per part.
// Index i = palette color i+1 (character.ini MarioColor{i+1}); -1 = game color.
struct SmwPalPart { int slot; const char* shade; };
struct SmwPalGroup { const char* name; int n; SmwPalPart p[3]; };
static const SmwPalGroup kSmwPalGroups[] = {
    { "Cap & shirt",             3, { {7, "dark"},    {12, "medium"}, {8, "light"} } },
    { "Skin",                    2, { {5, "light"},   {13, "shadow"} } },
    { "Overalls",                3, { {9, "shadow"},  {10, "base"},   {11, "highlight"} } },
    { "Extras (cape & others)",  2, { {6, "extra 1"}, {14, "yellow"} } },
};
static const char* const kSmwPresetNames[] = { "Default", "Mario", "Luigi", "Wario", "Waluigi", "Custom" };
// cap/shirt: dark 7, medium 12, light 8; overalls: shadow 9, base 10, highlight 11
// Approximate colors (editable). 0 Default = the game's own colors for that player.
static void smw_preset_fill(int preset, const int custom[15], int act[15]) {
    for (int i = 0; i < 15; ++i) act[i] = -1;
    switch (preset) {
        case 1: act[7] = 0xA81800; act[12] = 0xE83820; act[8] = 0xF86850;       // Mario
                act[9] = 0x1838B8; act[10] = 0x3058F8; act[11] = 0x70A0F8; break;
        case 2: act[7] = 0x007000; act[12] = 0x18B028; act[8] = 0x60E068;       // Luigi (green cap & shirt)
                act[9] = 0x1838B8; act[10] = 0x3058F8; act[11] = 0x70A0F8; break;
        case 3: act[7] = 0xC89800; act[12] = 0xF8D038; act[8] = 0xFFF080;       // Wario
                act[9] = 0x601890; act[10] = 0x8838C0; act[11] = 0xB068E8; break;
        case 4: act[7] = 0x482080; act[12] = 0x6838B0; act[8] = 0x9060D8;       // Waluigi
                act[9] = 0x181848; act[10] = 0x282888; act[11] = 0x4848C0; break;
        case 5: for (int i = 0; i < 15; ++i) act[i] = custom[i]; break;
        default: break;
    }
}
// Label for the fixed colors 1..5, guessed from the game's original color.
static const char* smw_fixed_name(int rgb) {
    if (rgb < 0) return nullptr;
    const int r = (rgb >> 16) & 255, g = (rgb >> 8) & 255, b = rgb & 255;
    const int mx = std::max(r, std::max(g, b)), mn = std::min(r, std::min(g, b));
    if (mx < 56) return nullptr;                       // black outline: not editable
    if (mn > 200) return "Gloves";
    if (r > b + 30 && mx < 215) return "Shoes & hair";
    return "Detail";
}

void draw_character_panel(LauncherModel* m, const LauncherTheme& th) {
    (void)m;
    static bool s_loaded = false;
    static int s_pl = 0;                       // 0 = Player 1, 1 = Player 2
    static int s_presetv[2], s_calib = 0;
    static int s_actv[2][15], s_customv[2][15], s_ref[15];
    if (!s_loaded) {
        launcher_pal2_load(s_presetv, &s_calib, s_actv, s_customv);
        launcher_palette_ref_load(s_ref);
        s_loaded = true;
    }
    int& s_preset = s_presetv[s_pl];
    int (&s_act)[15] = s_actv[s_pl];
    int (&s_custom)[15] = s_customv[s_pl];
    if (!begin_panel("cfg_character", 0)) { end_panel(); return; }
    eyebrow("PALETTE");
    bool changed = false;
    ImGui::TextColored(col(th.text), "Edit colors of");
    ImGui::SameLine();
    ImGui::RadioButton("Player 1", &s_pl, 0);
    ImGui::SameLine();
    ImGui::RadioButton("Player 2 (local 2 controller / LAN guest)", &s_pl, 1);
    ImGui::TextColored(col(th.text), "Preset");
    for (int p = 0; p < 6; ++p) {
        ImGui::SameLine();
        if (ImGui::RadioButton(kSmwPresetNames[p], s_preset == p) && s_preset != p) {
            s_preset = p;
            smw_preset_fill(p, s_custom, s_act);
            changed = true;
        }
    }
    bool cal = s_calib != 0;
    if (ImGui::Checkbox("Calibration mode", &cal)) { s_calib = cal ? 1 : 0; changed = true; }
    if (ImGui::IsItemHovered())
        ImGui::SetTooltip("Paints the palette slots in different colors, only to test.\nTurn it off to play.");
    ImGui::TextColored(col(th.text_muted),
        "Pick a preset, or click a color to change it (that switches to Custom). x = game color. Default = the game's own colors.");
    bool any_ref = false;
    for (int i = 0; i < 15; ++i) if (s_ref[i] >= 0) any_ref = true;
    if (!any_ref)
        ImGui::TextColored(col(th.text_muted),
            "The original colors show up here after you play one level once.");
    ImGui::Dummy(ImVec2(0, px(2)));

    auto cell = [&](int i, const char* group, const char* shade) {
        ImGui::PushID(i);
        int& v = s_act[i];
        if (v < 0) {
            const int rc = s_ref[i];
            const ImVec4 rv = rc >= 0 ? ImVec4(((rc >> 16) & 255) / 255.0f, ((rc >> 8) & 255) / 255.0f, (rc & 255) / 255.0f, 1.0f)
                                      : ImVec4(0.25f, 0.25f, 0.25f, 1.0f);
            if (ImGui::ColorButton("##ref", rv, ImGuiColorEditFlags_NoTooltip | ImGuiColorEditFlags_NoAlpha, ImVec2(px(44), px(28)))) {
                v = rc >= 0 ? rc : 0xFFFFFF;
                changed = true; s_preset = 5;
            }
            if (ImGui::IsItemHovered())
                ImGui::SetTooltip("%s (%s): game color. Click to set your own.", group, shade);
        } else {
            float c3[3] = { ((v >> 16) & 255) / 255.0f, ((v >> 8) & 255) / 255.0f, (v & 255) / 255.0f };
            if (ImGui::ColorEdit3("##c", c3, ImGuiColorEditFlags_NoInputs | ImGuiColorEditFlags_NoLabel)) {
                int r = (int)(c3[0] * 255.0f + 0.5f), g2 = (int)(c3[1] * 255.0f + 0.5f), b = (int)(c3[2] * 255.0f + 0.5f);
                v = (r << 16) | (g2 << 8) | b;
                changed = true; s_preset = 5;
            }
            ImGui::SameLine();
            if (ImGui::SmallButton("x")) { v = -1; changed = true; s_preset = 5; }
        }
        ImGui::TextColored(col(th.text), "%s", shade);
        ImGui::PopID();
    };

    if (ImGui::BeginTable("##smw_pal", 5)) {
        ImGui::TableSetupColumn("##g", ImGuiTableColumnFlags_WidthFixed, px(200));
        for (int c = 0; c < 4; ++c) ImGui::TableSetupColumn("##x");
        for (const SmwPalGroup& grp : kSmwPalGroups) {
            ImGui::TableNextRow();
            ImGui::TableSetColumnIndex(0);
            ImGui::AlignTextToFramePadding();
            ImGui::TextColored(col(th.text), "%s", grp.name);
            for (int k = 0; k < grp.n; ++k) {
                ImGui::TableSetColumnIndex(1 + k);
                cell(grp.p[k].slot, grp.name, grp.p[k].shade);
            }
        }
        // Gloves & shoes: the fixed colors, named from their original color.
        ImGui::TableNextRow();
        ImGui::TableSetColumnIndex(0);
        ImGui::AlignTextToFramePadding();
        ImGui::TextColored(col(th.text), "Gloves & shoes");
        int col_i = 1;
        for (int i = 0; i < 5 && col_i <= 4; ++i) {
            const char* nm = smw_fixed_name(s_ref[i]);
            if (!nm) continue;
            ImGui::TableSetColumnIndex(col_i++);
            cell(i, "Gloves & shoes", nm);
        }
        if (col_i == 1) {
            ImGui::TableSetColumnIndex(1);
            ImGui::TextColored(col(th.text_muted), "(play one level first)");
        }
        ImGui::EndTable();
    }
    if (ImGui::Button("Reset this player's colors")) {
        s_preset = 0;
        smw_preset_fill(0, s_custom, s_act);
        changed = true;
    }
    if (changed) {
        if (s_preset == 5) for (int i = 0; i < 15; ++i) s_custom[i] = s_act[i];
        launcher_pal2_save(s_presetv, s_calib, s_actv, s_customv);
    }
    end_panel();
}

'''


def read(p): return p.read_bytes().decode("utf-8")
def write(p, s): p.write_bytes(s.encode("utf-8"))
def eol_of(t): return "\r\n" if t.count("\r\n") > t.count("\n") / 2 else "\n"
def fx(s, text): return s.replace("\r\n", "\n").replace("\n", eol_of(text))


def patch(root, check_only=False):
    binds_c = root / "src/common/launcher_binds.c"
    binds_h = root / "src/common/launcher_binds.h"
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    for f in (binds_c, binds_h, imgui):
        if not f.is_file():
            raise SystemExit("apply_launcher_palette4: missing file: %s" % f)
    c, h, g = read(binds_c), read(binds_h), read(imgui)
    if MARK in c and MARK in h:
        print("apply_launcher_palette4: already applied.")
        return 0
    if any(MARK in x for x in (c, h, g)):
        raise SystemExit("apply_launcher_palette4: partially applied; restore recomp-ui and retry.")
    if "SMW_PC_PORT_PALPRESETS" not in c:
        raise SystemExit("apply_launcher_palette4: run tools/apply_launcher_palette3.py first.")
    pat = r"// SMW_PC_PORT_PALENG / SMW_PC_PORT_PALPRESETS:.*?(?=// The settings VIEW composes whichever panels)"
    ms = list(re.finditer(pat, g, re.S))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_palette4: palette panel anchor matched %d times (expected 1)." % len(ms))
    g = g[:ms[0].start()] + fx(PANEL, g) + g[ms[0].end():]
    ms = list(re.finditer(r"void launcher_palette_ref_load\(int ref\[15\]\);\r?\n", h))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_palette4: header anchor not found.")
    h = h[:ms[0].end()] + fx(HEADER_DECL, h) + h[ms[0].end():]
    c = c.rstrip("\r\n") + fx(BINDS_C, c)
    if check_only:
        print("apply_launcher_palette4: all anchors found (no files written).")
        return 0
    write(binds_c, c); write(binds_h, h); write(imgui, g)
    print("apply_launcher_palette4: applied (Player 1 + Player 2 palettes).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
