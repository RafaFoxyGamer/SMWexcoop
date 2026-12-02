#!/usr/bin/env python3
"""SMW EXCOOP base: palette presets (Mario/Luigi/Wario/Waluigi/Custom) + gloves & shoes colors.

Usage:  python tools/apply_launcher_palette3.py <path-to-recomp-ui> [--check]
Run AFTER apply_launcher_palette2.py. Idempotent (marker SMW_PC_PORT_PALPRESETS).

character.ini gets: Preset = Mario|Luigi|Wario|Waluigi|Custom, MarioColor1..15 (the
ACTIVE colors, read by the game), CustomColor1..15 (the saved Custom palette).
Colors 1..5 are the fixed palette entries (gloves, shoes/hair, outline...), whose
labels are guessed from the game's original colors in palette_ref.ini.
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_PALPRESETS"

BINDS_C = r'''

/* ---- SMW_PC_PORT_PALPRESETS: preset + 15-slot palette in character.ini / palette_ref.ini */
static int smw_ini_path2(const char* name, char* out, size_t cap) {
    if (!g_launcher_config_path || !g_launcher_config_path[0]) return 0;
    size_t n = strlen(g_launcher_config_path), cut = n;
    while (cut > 0 && g_launcher_config_path[cut - 1] != '/' && g_launcher_config_path[cut - 1] != '\\') --cut;
    size_t ln = strlen(name) + 1;
    if (cut + ln > cap) return 0;
    memcpy(out, g_launcher_config_path, cut);
    memcpy(out + cut, name, ln);
    return 1;
}

static int smw_hex6(const char* v) {
    if (*v == '#') ++v;
    char* end = NULL;
    unsigned long x = strtoul(v, &end, 16);
    return (strlen(v) == 6 && end && !*end) ? (int)(x & 0xFFFFFFu) : -1;
}

/* preset: 0 Mario, 1 Luigi, 2 Wario, 3 Waluigi, 4 Custom. act/custom[i]: color i+1, -1 = None. */
int launcher_palette_load(int* preset, int* calib, int act[15], int custom[15]) {
    char path[1024];
    int have_preset = 0;
    *preset = 0; *calib = 0;
    for (int i = 0; i < 15; ++i) act[i] = custom[i] = -1;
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
        if (smw_strnicmp(k, "Preset", 7) == 0 && !k[6]) {
            have_preset = 1;
            if (smw_strnicmp(v, "Luigi", 5) == 0) *preset = 1;
            else if (smw_strnicmp(v, "Waluigi", 7) == 0) *preset = 3;
            else if (smw_strnicmp(v, "Wario", 5) == 0) *preset = 2;
            else if (smw_strnicmp(v, "Custom", 6) == 0) *preset = 4;
            else *preset = 0;
            continue;
        }
        if (smw_strnicmp(k, "CalibrationMode", 16) == 0 && !k[15]) { *calib = atoi(v) != 0; continue; }
        if (smw_strnicmp(k, "MarioColor", 10) == 0) {
            int idx = atoi(k + 10) - 1;
            if (idx >= 0 && idx < 15) act[idx] = smw_hex6(v);
        } else if (smw_strnicmp(k, "CustomColor", 11) == 0) {
            int idx = atoi(k + 11) - 1;
            if (idx >= 0 && idx < 15) custom[idx] = smw_hex6(v);
        }
    }
    fclose(f);
    if (!have_preset) {
        int any = 0;
        for (int i = 0; i < 15; ++i) if (act[i] >= 0) any = 1;
        if (any) { *preset = 4; for (int i = 0; i < 15; ++i) custom[i] = act[i]; }
    }
    return 1;
}

int launcher_palette_save(int preset, int calib, const int act[15], const int custom[15]) {
    static const char* const kNames[] = { "Mario", "Luigi", "Wario", "Waluigi", "Custom" };
    char path[1024];
    if (!smw_ini_path2("character.ini", path, sizeof(path))) return 0;
    FILE* f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP - palette. Edited by the launcher.\r\n");
    fprintf(f, "Character = Mario\r\nPreset = %s\r\nCalibrationMode = %d\r\n",
            kNames[(preset >= 0 && preset < 5) ? preset : 0], calib ? 1 : 0);
    for (int i = 0; i < 15; ++i) {
        if (act[i] < 0) fprintf(f, "MarioColor%d = None\r\n", i + 1);
        else fprintf(f, "MarioColor%d = %06X\r\n", i + 1, (unsigned)act[i] & 0xFFFFFFu);
    }
    for (int i = 0; i < 15; ++i) {
        if (custom[i] < 0) fprintf(f, "CustomColor%d = None\r\n", i + 1);
        else fprintf(f, "CustomColor%d = %06X\r\n", i + 1, (unsigned)custom[i] & 0xFFFFFFu);
    }
    return fclose(f) == 0;
}

void launcher_palette_ref_load(int ref[15]) {
    char path[1024];
    for (int i = 0; i < 15; ++i) ref[i] = -1;
    if (!smw_ini_path2("palette_ref.ini", path, sizeof(path))) return;
    FILE* f = fopen(path, "rb");
    if (!f) return;
    char line[128];
    while (fgets(line, sizeof(line), f)) {
        if (smw_strnicmp(line, "MarioRef", 8) != 0) continue;
        int idx = atoi(line + 8) - 1;
        char* eq = strchr(line, '=');
        if (!eq || idx < 0 || idx >= 15) continue;
        char* end = NULL;
        unsigned long x = strtoul(eq + 1, &end, 16);
        if (end != eq + 1) ref[idx] = (int)(x & 0xFFFFFFu);
    }
    fclose(f);
}
'''

HEADER_DECL = '''/* SMW_PC_PORT_PALPRESETS */
int  launcher_palette_load(int* preset, int* calib, int act[15], int custom[15]);
int  launcher_palette_save(int preset, int calib, const int act[15], const int custom[15]);
void launcher_palette_ref_load(int ref[15]);
'''

PANEL = r'''// SMW_PC_PORT_PALENG / SMW_PC_PORT_PALPRESETS: palette presets + free colors per part.
// Index i = palette color i+1 (character.ini MarioColor{i+1}); -1 = game color.
struct SmwPalPart { int slot; const char* shade; };
struct SmwPalGroup { const char* name; int n; SmwPalPart p[3]; };
static const SmwPalGroup kSmwPalGroups[] = {
    { "Cap & shirt",             3, { {7, "dark"},    {12, "medium"}, {8, "light"} } },
    { "Skin",                    2, { {5, "light"},   {13, "shadow"} } },
    { "Overalls",                3, { {9, "shadow"},  {10, "base"},   {11, "highlight"} } },
    { "Extras (cape & others)",  2, { {6, "extra 1"}, {14, "yellow"} } },
};
static const char* const kSmwPresetNames[] = { "Mario", "Luigi", "Wario", "Waluigi", "Custom" };
// cap/shirt: dark 7, medium 12, light 8; overalls: shadow 9, base 10, highlight 11
static void smw_preset_fill(int preset, const int custom[15], int act[15]) {
    for (int i = 0; i < 15; ++i) act[i] = -1;
    switch (preset) {
        case 1: act[7] = 0xB8B8C8; act[12] = 0xE8E8F0; act[8] = 0xFFFFFF;       // Luigi
                act[9] = 0x108030; act[10] = 0x20A840; act[11] = 0x60D878; break;
        case 2: act[7] = 0xC89800; act[12] = 0xF8D038; act[8] = 0xFFF080;       // Wario
                act[9] = 0x601890; act[10] = 0x8838C0; act[11] = 0xB068E8; break;
        case 3: act[7] = 0x482080; act[12] = 0x6838B0; act[8] = 0x9060D8;       // Waluigi
                act[9] = 0x181848; act[10] = 0x282888; act[11] = 0x4848C0; break;
        case 4: for (int i = 0; i < 15; ++i) act[i] = custom[i]; break;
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
    static int s_preset = 0, s_calib = 0;
    static int s_act[15], s_custom[15], s_ref[15];
    if (!s_loaded) {
        launcher_palette_load(&s_preset, &s_calib, s_act, s_custom);
        launcher_palette_ref_load(s_ref);
        s_loaded = true;
    }
    if (!begin_panel("cfg_character", 0)) { end_panel(); return; }
    eyebrow("PALETTE");
    bool changed = false;
    ImGui::TextColored(col(th.text), "Preset");
    for (int p = 0; p < 5; ++p) {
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
        "Pick a preset, or click a color to change it (that switches to Custom). x = game color.");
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
                changed = true; s_preset = 4;
            }
            if (ImGui::IsItemHovered())
                ImGui::SetTooltip("%s (%s): game color. Click to set your own.", group, shade);
        } else {
            float c3[3] = { ((v >> 16) & 255) / 255.0f, ((v >> 8) & 255) / 255.0f, (v & 255) / 255.0f };
            if (ImGui::ColorEdit3("##c", c3, ImGuiColorEditFlags_NoInputs | ImGuiColorEditFlags_NoLabel)) {
                int r = (int)(c3[0] * 255.0f + 0.5f), g2 = (int)(c3[1] * 255.0f + 0.5f), b = (int)(c3[2] * 255.0f + 0.5f);
                v = (r << 16) | (g2 << 8) | b;
                changed = true; s_preset = 4;
            }
            ImGui::SameLine();
            if (ImGui::SmallButton("x")) { v = -1; changed = true; s_preset = 4; }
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
    if (ImGui::Button("Reset colors")) {
        s_preset = 0;
        smw_preset_fill(0, s_custom, s_act);
        changed = true;
    }
    if (changed) {
        if (s_preset == 4) for (int i = 0; i < 15; ++i) s_custom[i] = s_act[i];
        launcher_palette_save(s_preset, s_calib, s_act, s_custom);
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
            raise SystemExit("apply_launcher_palette3: missing file: %s" % f)
    c, h, g = read(binds_c), read(binds_h), read(imgui)
    if MARK in c and MARK in h:
        print("apply_launcher_palette3: already applied.")
        return 0
    if any(MARK in x for x in (c, h, g)):
        raise SystemExit("apply_launcher_palette3: partially applied; restore recomp-ui and retry.")
    if "SMW_PC_PORT_PALENG" not in g:
        raise SystemExit("apply_launcher_palette3: run tools/apply_launcher_palette2.py first.")
    pat = r"// SMW_PC_PORT_PALPARTS / SMW_PC_PORT_PALENG:.*?(?=// The settings VIEW composes whichever panels)"
    ms = list(re.finditer(pat, g, re.S))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_palette3: palette panel anchor matched %d times (expected 1)." % len(ms))
    g = g[:ms[0].start()] + fx(PANEL, g) + g[ms[0].end():]
    ms = list(re.finditer(r"void launcher_character_ref_load\(int ref\[10\]\);\r?\n", h))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_palette3: header anchor not found.")
    h = h[:ms[0].end()] + fx(HEADER_DECL, h) + h[ms[0].end():]
    c = c.rstrip("\r\n") + fx(BINDS_C, c)
    if check_only:
        print("apply_launcher_palette3: all anchors found (no files written).")
        return 0
    write(binds_c, c); write(binds_h, h); write(imgui, g)
    print("apply_launcher_palette3: applied (presets + gloves/shoes).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
