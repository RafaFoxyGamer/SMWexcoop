#!/usr/bin/env python3
"""SMW EXCOOP base: palette panel grouped by body part (fixed English names, white text).

Usage:  python tools/apply_launcher_palette2.py <path-to-recomp-ui> [--check]

Run AFTER tools/apply_launcher_palette.py. Idempotent (marker SMW_PC_PORT_PALENG). Also upgrades an older Portuguese/red version in place.

Replaces the "Slot N" labels with the real part of Mario each palette slot
colors, grouped: Cap & shirt (3 shades), Skin (2), Overalls (3), Extras (2).
The mapping was measured from the game's own rendering (slot -> where its color
appears on the sprite). The original colors still come from palette_ref.ini,
written by the game on the player's machine.
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_PALENG"

PANEL = r'''// SMW_PC_PORT_PALPARTS / SMW_PC_PORT_PALENG: free palette colors grouped by the
// part of Mario they paint (English names, white text). `slot` is the index 0..9 of CGRAM $86+slot (character.ini ...Color6..15).
struct SmwPalPart { int slot; const char* shade; };
struct SmwPalGroup { const char* name; int n; SmwPalPart p[3]; };
static const SmwPalGroup kSmwPalGroups[] = {
    { "Cap & shirt",             3, { {2, "dark"},    {7, "medium"}, {3, "light"} } },
    { "Skin",                    2, { {0, "light"},   {8, "shadow"} } },
    { "Overalls",                3, { {4, "shadow"},  {5, "base"},   {6, "highlight"} } },
    { "Extras (cape & others)",  2, { {1, "extra 1"}, {9, "yellow"} } },
};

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
        ImGui::SetTooltip("Paints the 10 palette slots in 10 different colors, only to test.\n"
                          "Turn it off to play.");
    ImGui::TextColored(col(th.text_muted),
        "Click a color to change it. x = back to the game's own color.");
    bool any_ref = false;
    for (int i = 0; i < 10; ++i) if (s_ref[i] >= 0) any_ref = true;
    if (!any_ref)
        ImGui::TextColored(col(th.text_muted),
            "The original colors show up here after you play one level once.");
    ImGui::Dummy(ImVec2(0, px(2)));
    if (ImGui::BeginTable("##smw_pal", 4)) {
        ImGui::TableSetupColumn("##g", ImGuiTableColumnFlags_WidthFixed, px(200));
        ImGui::TableSetupColumn("##a");
        ImGui::TableSetupColumn("##b");
        ImGui::TableSetupColumn("##c");
        for (const SmwPalGroup& grp : kSmwPalGroups) {
            ImGui::TableNextRow();
            ImGui::TableSetColumnIndex(0);
            ImGui::AlignTextToFramePadding();
            ImGui::TextColored(col(th.text), "%s", grp.name);
            for (int k = 0; k < grp.n; ++k) {
                ImGui::TableSetColumnIndex(1 + k);
                const int i = grp.p[k].slot;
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
                    if (ImGui::IsItemHovered())
                        ImGui::SetTooltip("%s (%s): game color. Click to set your own.", grp.name, grp.p[k].shade);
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
                ImGui::TextColored(col(th.text), "%s", grp.p[k].shade);
                ImGui::PopID();
            }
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


def patch(root, check_only=False):
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not imgui.is_file():
        raise SystemExit("apply_launcher_palette2: missing file: %s" % imgui)
    g = read(imgui)
    if MARK in g:
        print("apply_launcher_palette2: already applied.")
        return 0
    if "SMW_PC_PORT_PALNAMES" not in g and "SMW_PC_PORT_PALPARTS" not in g:
        raise SystemExit("apply_launcher_palette2: run tools/apply_launcher_palette.py first.")
    pat = r"// SMW_PC_PORT_PAL(?:NAMES|PARTS)[: /].*?(?=// The settings VIEW composes whichever panels)"
    ms = list(re.finditer(pat, g, re.S))
    if len(ms) != 1:
        raise SystemExit(
            "apply_launcher_palette2: anchor for 'palette panel' matched %d times (expected 1). "
            "This recomp-ui version differs from the one this patch was written for." % len(ms))
    m = ms[0]
    g = g[:m.start()] + fx(PANEL, g) + g[m.end():]
    if check_only:
        print("apply_launcher_palette2: all anchors found (no files written).")
        return 0
    write(imgui, g)
    print("apply_launcher_palette2: applied (palette grouped by part).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
