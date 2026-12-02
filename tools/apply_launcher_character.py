#!/usr/bin/env python3
"""SMW EX-COOP base: "CHARACTER" panel in the recomp-ui launcher.

Usage:  python tools/apply_launcher_character.py <path-to-recomp-ui> [--check]

Run AFTER tools/apply_launcher_patch.py (it reuses its helpers' placement).
Idempotent (marker SMW_PC_PORT_CHARACTER).

Adds, on the launcher settings page (below HOTKEYS), a CHARACTER card:
  * Mario / Luigi selector (single player)
  * 10 palette-slot color swatches for the chosen character (click = color
    picker, [x] = back to the game's own color)
  * a calibration checkbox that paints the 10 slots in distinct colors so each
    slot can be matched to a body part
The choices are written to character.ini, which lives next to config.ini (the
user-data folder); the game re-reads it when the launcher closes. The panel only
shows when the host sets g_launcher_character_supported = 1.
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_CHARACTER"

BINDS_C = r'''

/* ---- SMW_PC_PORT_CHARACTER: character.ini (flat key = value file) ----------
 * Lives beside config.ini. Keys: Character (Mario|Luigi), CalibrationMode (0|1),
 * MarioColor6..15 / LuigiColor6..15 (RRGGBB hex, or None). The launcher owns the
 * whole file when it saves; the game re-reads it after the launcher closes. */
int g_launcher_character_supported = 0;

static int smw_char_path(char* out, size_t cap) {
    if (!g_launcher_config_path || !g_launcher_config_path[0]) return 0;
    size_t n = strlen(g_launcher_config_path), cut = n;
    while (cut > 0 && g_launcher_config_path[cut - 1] != '/' && g_launcher_config_path[cut - 1] != '\\') --cut;
    static const char kName[] = "character.ini";
    if (cut + sizeof(kName) > cap) return 0;
    memcpy(out, g_launcher_config_path, cut);
    memcpy(out + cut, kName, sizeof(kName));
    return 1;
}

/* rgb[c][i]: -1 = "None" (game's own color), else 0xRRGGBB. */
int launcher_character_load(int* chr, int* calib, int rgb[2][10]) {
    char path[1024];
    if (chr) *chr = 0;
    if (calib) *calib = 0;
    for (int c = 0; c < 2; ++c) for (int i = 0; i < 10; ++i) rgb[c][i] = -1;
    if (!smw_char_path(path, sizeof(path))) return 0;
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
        if (smw_strnicmp(k, "Character", 10) == 0 && !k[9]) { if (chr) *chr = smw_strnicmp(v, "Luigi", 5) == 0 ? 1 : 0; continue; }
        if (smw_strnicmp(k, "CalibrationMode", 16) == 0 && !k[15]) { if (calib) *calib = atoi(v) != 0; continue; }
        for (int c = 0; c < 2; ++c) {
            const char* pre = c ? "LuigiColor" : "MarioColor";
            size_t pn = strlen(pre);
            if (smw_strnicmp(k, pre, pn) != 0) continue;
            int idx = atoi(k + pn) - 6;
            if (idx < 0 || idx >= 10) break;
            if (*v == '#') ++v;
            char* end = NULL;
            unsigned long x = strtoul(v, &end, 16);
            rgb[c][idx] = (strlen(v) == 6 && end && !*end) ? (int)(x & 0xFFFFFFu) : -1;
            break;
        }
    }
    fclose(f);
    return 1;
}

int launcher_character_save(int chr, int calib, const int rgb[2][10]) {
    char path[1024];
    if (!smw_char_path(path, sizeof(path))) return 0;
    FILE* f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP - personagem e cores (1 jogador). Editado pelo launcher.\r\n");
    fprintf(f, "Character = %s\r\nCalibrationMode = %d\r\n", chr ? "Luigi" : "Mario", calib ? 1 : 0);
    for (int c = 0; c < 2; ++c)
        for (int i = 0; i < 10; ++i) {
            if (rgb[c][i] < 0) fprintf(f, "%sColor%d = None\r\n", c ? "Luigi" : "Mario", 6 + i);
            else fprintf(f, "%sColor%d = %06X\r\n", c ? "Luigi" : "Mario", 6 + i, (unsigned)rgb[c][i] & 0xFFFFFFu);
        }
    return fclose(f) == 0;
}
'''

HEADER_DECL = '''extern int g_launcher_character_supported;   /* SMW_PC_PORT_CHARACTER */
int launcher_character_load(int* chr, int* calib, int rgb[2][10]);
int launcher_character_save(int chr, int calib, const int rgb[2][10]);
'''

PANEL = r'''// SMW_PC_PORT_CHARACTER: Mario/Luigi + free palette colors (single player).
// Stored in character.ini beside config.ini; the game reloads it on Play.
void draw_character_panel(LauncherModel* m, const LauncherTheme& th) {
    (void)m;
    static bool s_loaded = false;
    static int s_chr = 0, s_calib = 0;
    static int s_rgb[2][10];
    if (!s_loaded) {
        launcher_character_load(&s_chr, &s_calib, s_rgb);
        s_loaded = true;
    }
    if (!begin_panel("cfg_character", 0)) { end_panel(); return; }
    eyebrow("CHARACTER");
    bool changed = false;
    ImGui::AlignTextToFramePadding();
    ImGui::TextColored(col(th.text_muted), "Player");
    ImGui::SameLine();
    if (ImGui::RadioButton("Mario", s_chr == 0)) { s_chr = 0; changed = true; }
    ImGui::SameLine();
    if (ImGui::RadioButton("Luigi", s_chr == 1)) { s_chr = 1; changed = true; }
    ImGui::SameLine(0, px(24));
    bool cal = s_calib != 0;
    if (ImGui::Checkbox("Calibration mode", &cal)) { s_calib = cal ? 1 : 0; changed = true; }
    if (ImGui::IsItemHovered())
        ImGui::SetTooltip("Paints the 10 palette slots in 10 different colors so you can\n"
                          "see which slot controls which part (cap, shirt, skin...).");
    ImGui::TextColored(col(th.text_muted),
        "Palette slots (click a swatch to pick a color, x = use the game's own color):");
    ImGui::Dummy(ImVec2(0, px(2)));
    for (int i = 0; i < 10; ++i) {
        ImGui::PushID(i);
        if (i > 0) ImGui::SameLine(0, px(10));
        ImGui::BeginGroup();
        int& v = s_rgb[s_chr][i];
        if (v < 0) {
            if (ImGui::Button("--", ImVec2(px(40), px(28)))) { v = 0xFFFFFF; changed = true; }
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Slot %d: game color. Click to set your own.", i + 1);
        } else {
            float c3[3] = { ((v >> 16) & 255) / 255.0f, ((v >> 8) & 255) / 255.0f, (v & 255) / 255.0f };
            if (ImGui::ColorEdit3("##c", c3, ImGuiColorEditFlags_NoInputs | ImGuiColorEditFlags_NoLabel)) {
                int r = (int)(c3[0] * 255.0f + 0.5f), g2 = (int)(c3[1] * 255.0f + 0.5f), b = (int)(c3[2] * 255.0f + 0.5f);
                v = (r << 16) | (g2 << 8) | b;
                changed = true;
            }
            if (ImGui::IsItemHovered()) ImGui::SetTooltip("Slot %d", i + 1);
            if (ImGui::SmallButton("x")) { v = -1; changed = true; }
        }
        ImGui::EndGroup();
        ImGui::PopID();
    }
    ImGui::Dummy(ImVec2(0, px(2)));
    if (ImGui::Button("Reset colors")) {
        for (int i = 0; i < 10; ++i) s_rgb[s_chr][i] = -1;
        changed = true;
    }
    if (changed) launcher_character_save(s_chr, s_calib, s_rgb);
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
            "apply_launcher_character: anchor for '%s' matched %d times (expected 1). "
            "This recomp-ui version differs from the one this patch was written for." % (what, len(ms)))
    m = ms[0]
    return text[:m.start()] + repl_fn(m) + text[m.end():]


def patch(root, check_only=False):
    binds_c = root / "src/common/launcher_binds.c"
    binds_h = root / "src/common/launcher_binds.h"
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    for f in (binds_c, binds_h, imgui):
        if not f.is_file():
            raise SystemExit("apply_launcher_character: missing file: %s" % f)
    c, h, g = read(binds_c), read(binds_h), read(imgui)
    # Judge only binds.c/.h: later patches (player, palette) rewrite the imgui
    # block that carried this marker, so it is not a reliable sign.
    if MARK in c and MARK in h:
        print("apply_launcher_character: already applied.")
        return 0
    if MARK in c or MARK in h or MARK in g:
        raise SystemExit("apply_launcher_character: partially applied; restore recomp-ui and retry.")
    if "smw_strnicmp" not in c:
        raise SystemExit("apply_launcher_character: run tools/apply_launcher_patch.py first.")

    c = c.rstrip("\r\n") + fx(BINDS_C, c)
    h = sub_once(h, re.escape("extern const char* g_launcher_keybinds_path;"),
                 lambda m: m.group(0) + eol_of(h) + fx(HEADER_DECL, h).rstrip("\r\n"),
                 "g_launcher_keybinds_path decl")
    g = sub_once(
        g, r"// The settings VIEW composes whichever panels this game's SystemProfile",
        lambda m: fx(PANEL, g) + m.group(0), "draw_settings comment")
    g = sub_once(
        g, r"(    if \(hotkeys_p && !stacked_hotkeys\) hotkeys_p->draw\(m, &th\);\r?\n)(\})",
        lambda m: m.group(1) + "    if (g_launcher_character_supported) draw_character_panel(m, th);" + eol_of(g) + m.group(2),
        "hotkeys draw end of draw_settings")

    if check_only:
        print("apply_launcher_character: all anchors found (no files written).")
        return 0
    write(binds_c, c)
    write(binds_h, h)
    write(imgui, g)
    print("apply_launcher_character: applied (CHARACTER panel).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
