#!/usr/bin/env python3
"""SMW EXCOOP base: palette-only panel with part names in the recomp-ui launcher.

Usage:  python tools/apply_launcher_palette.py <path-to-recomp-ui> [--check]

Run AFTER tools/apply_launcher_player.py. Idempotent (marker SMW_PC_PORT_PALNAMES).

Replaces the CHARACTER card with a PALETTE card: no Mario/Luigi selector (the
character is never changed, only its colors). Each of the 10 palette slots shows
the game's ORIGINAL color (read from palette_ref.ini, which the game writes after
you play a level once) with an estimated part name (cap / shirt, overalls, skin,
hair / shoes, buttons...). Click a swatch to pick your own color; x goes back to
the game's color.
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_PALNAMES"

BINDS_C = r'''

/* ---- SMW_PC_PORT_PALNAMES: palette_ref.ini (original colors, written by the game) */
void launcher_character_ref_load(int ref[10]) {
    char path[1024];
    for (int i = 0; i < 10; ++i) ref[i] = -1;
    if (!g_launcher_config_path || !g_launcher_config_path[0]) return;
    size_t n = strlen(g_launcher_config_path), cut = n;
    while (cut > 0 && g_launcher_config_path[cut - 1] != '/' && g_launcher_config_path[cut - 1] != '\\') --cut;
    static const char kName[] = "palette_ref.ini";
    if (cut + sizeof(kName) > sizeof(path)) return;
    memcpy(path, g_launcher_config_path, cut);
    memcpy(path + cut, kName, sizeof(kName));
    FILE* f = fopen(path, "rb");
    if (!f) return;
    char line[128];
    while (fgets(line, sizeof(line), f)) {
        if (smw_strnicmp(line, "MarioRef", 8) != 0) continue;
        int idx = atoi(line + 8) - 6;
        char* eq = strchr(line, '=');
        if (!eq || idx < 0 || idx >= 10) continue;
        char* end = NULL;
        unsigned long x = strtoul(eq + 1, &end, 16);
        if (end != eq + 1) ref[idx] = (int)(x & 0xFFFFFFu);
    }
    fclose(f);
}
'''

HEADER_DECL = '''/* SMW_PC_PORT_PALNAMES */
void launcher_character_ref_load(int ref[10]);
'''

PANEL = r'''// SMW_PC_PORT_PALNAMES: free palette colors (the character itself never changes).
// Names are estimated from the game's ORIGINAL color of each slot.
static const char* smw_part_name(int rgb) {
    if (rgb < 0) return nullptr;
    const int r = (rgb >> 16) & 255, g = (rgb >> 8) & 255, b = rgb & 255;
    const int mx = std::max(r, std::max(g, b)), mn = std::min(r, std::min(g, b));
    if (mx < 56) return "Contorno";
    if (mn > 200) return "Branco";
    if (mx - mn < 24) return "Cinza";
    if (b > r + 30 && b >= g + 10) return "Macac\303\243o";
    if (r > 170 && g > 140 && b < 110) return "Bot\303\265es";
    if (g * 3 < r && r > 110) return "Bon\303\251 / Camisa";
    if (r >= g && g >= b && r > 150 && b > 50) return "Pele";
    if (r >= g && g >= b) return "Cabelo / Sapato";
    return nullptr;
}

void draw_character_panel(LauncherModel* m, const LauncherTheme& th) {
    (void)m;
    static bool s_loaded = false;
    static int s_chr = 0, s_calib = 0;
    static int s_rgb[2][10];
    static int s_ref[10];
    if (!s_loaded) {
        launcher_character_load(&s_chr, &s_calib, s_rgb);
        s_chr = 0;
        launcher_character_ref_load(s_ref);
        s_loaded = true;
    }
    if (!begin_panel("cfg_character", 0)) { end_panel(); return; }
    eyebrow("PALETTE");
    bool changed = false;
    bool cal = s_calib != 0;
    if (ImGui::Checkbox("Calibration mode", &cal)) { s_calib = cal ? 1 : 0; changed = true; }
    if (ImGui::IsItemHovered())
        ImGui::SetTooltip("Paints the 10 palette slots in 10 different colors so you can\n"
                          "see which slot controls which part. Turn it off to play.");
    bool any_ref = false;
    for (int i = 0; i < 10; ++i) if (s_ref[i] >= 0) any_ref = true;
    ImGui::TextColored(col(th.text_muted), any_ref
        ? "Click a color to change it. x = back to the game's color. Names are estimated from the original colors."
        : "Play one level once so the game can record the original colors and names; until then slots show as gray.");
    ImGui::Dummy(ImVec2(0, px(2)));
    char lab[10][48];
    for (int i = 0; i < 10; ++i) {
        const char* base = smw_part_name(s_ref[i]);
        if (!base) { std::snprintf(lab[i], sizeof(lab[i]), "Slot %d", i + 1); continue; }
        int dup = 0;
        for (int j = 0; j < i; ++j) { const char* o = smw_part_name(s_ref[j]); if (o && !std::strcmp(o, base)) ++dup; }
        if (dup) std::snprintf(lab[i], sizeof(lab[i]), "%s %d", base, dup + 1);
        else     std::snprintf(lab[i], sizeof(lab[i]), "%s", base);
    }
    if (ImGui::BeginTable("##smw_pal", 5)) {
        for (int i = 0; i < 10; ++i) {
            ImGui::TableNextColumn();
            ImGui::PushID(i);
            int& v = s_rgb[0][i];
            if (v < 0) {
                const int rc = s_ref[i];
                const ImVec4 rv = rc >= 0 ? ImVec4(((rc >> 16) & 255) / 255.0f, ((rc >> 8) & 255) / 255.0f, (rc & 255) / 255.0f, 1.0f)
                                          : ImVec4(0.25f, 0.25f, 0.25f, 1.0f);
                if (ImGui::ColorButton("##ref", rv, ImGuiColorEditFlags_NoTooltip | ImGuiColorEditFlags_NoAlpha, ImVec2(px(44), px(28)))) {
                    v = rc >= 0 ? rc : 0xFFFFFF;
                    changed = true;
                }
                if (ImGui::IsItemHovered()) ImGui::SetTooltip("%s: game color. Click to set your own.", lab[i]);
            } else {
                float c3[3] = { ((v >> 16) & 255) / 255.0f, ((v >> 8) & 255) / 255.0f, (v & 255) / 255.0f };
                if (ImGui::ColorEdit3("##c", c3, ImGuiColorEditFlags_NoInputs | ImGuiColorEditFlags_NoLabel)) {
                    int r = (int)(c3[0] * 255.0f + 0.5f), g2 = (int)(c3[1] * 255.0f + 0.5f), b = (int)(c3[2] * 255.0f + 0.5f);
                    v = (r << 16) | (g2 << 8) | b;
                    changed = true;
                }
                ImGui::SameLine();
                if (ImGui::SmallButton("x")) { v = -1; changed = true; }
            }
            ImGui::TextColored(col(th.text_muted), "%s", lab[i]);
            ImGui::PopID();
        }
        ImGui::EndTable();
    }
    if (ImGui::Button("Reset colors")) {
        for (int i = 0; i < 10; ++i) s_rgb[0][i] = -1;
        changed = true;
    }
    if (changed) launcher_character_save(0, s_calib, s_rgb);
    end_panel();
}

'''


def read(p):
    return p.read_bytes().decode("utf-8")


def write(p, s):
    p.write_bytes(s.encode("utf-8"))


def eol_of(t):
    return "\r\n" if t.count("\r\n") > t.count("\n") / 2 else "\n"


def fx(snippet, text):
    return snippet.replace("\r\n", "\n").replace("\n", eol_of(text))


def sub_once(text, pattern, repl_fn, what, flags=0):
    ms = list(re.finditer(pattern, text, flags))
    if len(ms) != 1:
        raise SystemExit(
            "apply_launcher_palette: anchor for '%s' matched %d times (expected 1). "
            "This recomp-ui version differs from the one this patch was written for." % (what, len(ms)))
    m = ms[0]
    return text[:m.start()] + repl_fn(m) + text[m.end():]


def patch(root, check_only=False):
    binds_c = root / "src/common/launcher_binds.c"
    binds_h = root / "src/common/launcher_binds.h"
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    for f in (binds_c, binds_h, imgui):
        if not f.is_file():
            raise SystemExit("apply_launcher_palette: missing file: %s" % f)
    c, h, g = read(binds_c), read(binds_h), read(imgui)
    if MARK in c and MARK in h:
        print("apply_launcher_palette: already applied.")
        return 0
    if any(MARK in x for x in (c, h, g)):
        raise SystemExit("apply_launcher_palette: partially applied; restore recomp-ui and retry.")
    if "launcher_player_save" not in h:
        raise SystemExit("apply_launcher_palette: run tools/apply_launcher_player.py first.")

    c = c.rstrip("\r\n") + fx(BINDS_C, c)
    h = sub_once(h, r"int  launcher_player_save\([^\n]*\n",
                 lambda m: m.group(0) + fx(HEADER_DECL, h), "launcher_player_save decl")
    g = sub_once(
        g,
        r"// SMW_PC_PORT_CHARACTER: Mario/Luigi \+ free palette colors.*?(?=// The settings VIEW composes whichever panels)",
        lambda m: fx(PANEL, g), "draw_character_panel", re.S)
    if "#include <algorithm>" not in g:
        g = sub_once(g, r"#include <cctype>[^\n]*\n",
                     lambda m: m.group(0) + "#include <algorithm>" + eol_of(g), "cctype include")

    if check_only:
        print("apply_launcher_palette: all anchors found (no files written).")
        return 0
    write(binds_c, c)
    write(binds_h, h)
    write(imgui, g)
    print("apply_launcher_palette: applied (palette-only panel with part names).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
