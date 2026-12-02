#!/usr/bin/env python3
"""SMW_PC_PORT: red "Mario" launcher theme + pixel font for headings.

Usage:  python tools/apply_launcher_theme.py <path-to-recomp-ui> [--check]

Run AFTER tools/apply_launcher_patch.py. Idempotent (marker SMW_PC_PORT_THEME).

 1. launcher_theme.h: new theme "smw" (dark warm background, Mario red accent),
    selected by GameInfo.theme == "smw".
 2. launcher_imgui.cpp: loads Press Start 2P (SIL OFL 1.1, free to ship) next to
    the normal Lato font and uses it ONLY for section headings, the game title
    and the PLAY button. Body text stays Lato for readability. If the font file
    is missing the launcher silently keeps Lato everywhere.
 3. cmake/recomp_ui_assets.cmake: stages the font + its license beside the exe.
 4. Copies the font and OFL text into recomp-ui/assets/common/fonts/.

Every edit is anchored on exact upstream text; on any mismatch nothing is
written and the script exits with an error.
"""
import re
import shutil
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_THEME"
HERE = Path(__file__).resolve().parent

THEME_FUNC = r'''// SMW_PC_PORT_THEME: "Super Mario World EXCOOP" theme -- dark warm ground and
// ONE Mario-red accent for brand + primary action.
static inline LauncherTheme launcher_theme_smw(void) {
    LauncherTheme t = launcher_theme_default();
    t.background      = lng_rgba(0.059f, 0.043f, 0.043f, 1.0f); // #0F0B0B
    t.background2     = lng_rgba(0.102f, 0.071f, 0.071f, 1.0f); // #1A1212
    t.panel           = lng_rgba(0.110f, 0.078f, 0.078f, 1.0f); // #1C1414
    t.panel_hovered   = lng_rgba(0.165f, 0.110f, 0.110f, 1.0f); // #2A1C1C
    t.control         = lng_rgba(0.149f, 0.102f, 0.102f, 1.0f); // #261A1A
    t.control_hovered = lng_rgba(0.212f, 0.137f, 0.137f, 1.0f); // #362323
    t.border          = lng_rgba(0.239f, 0.149f, 0.149f, 1.0f); // #3D2626
    t.accent          = lng_rgba(0.898f, 0.145f, 0.129f, 1.0f); // #E52521 Mario red
    t.accent_dim      = lng_rgba(0.659f, 0.078f, 0.059f, 1.0f); // #A8140F
    t.accent_text     = lng_rgba(1.0f, 1.0f, 1.0f, 1.0f);
    t.accent2         = t.accent;
    t.text            = lng_rgba(0.949f, 0.922f, 0.922f, 1.0f); // #F2EBEB
    t.text_muted      = lng_rgba(0.639f, 0.580f, 0.580f, 1.0f); // #A39494
    t.scanlines       = 0;
    return t;
}

'''

SMW_CHECK = r'''    if (name && (name[0] == 's' || name[0] == 'S') &&
        (name[1] == 'm' || name[1] == 'M') &&
        (name[2] == 'w' || name[2] == 'W'))
        return launcher_theme_smw();
'''

FONT_LOAD = r'''    /* SMW_PC_PORT_THEME: optional pixel font for headings only (two baked sizes
     * so the pixels stay crisp). Missing file => nullptr => Lato everywhere. */
    g_smw_pixel16 = nullptr; g_smw_pixel24 = nullptr;
    if (font_path && font_path[0]) {
        std::string pp(font_path);
        size_t sl = pp.find_last_of("/\\");
        if (sl != std::string::npos) {
            pp.resize(sl + 1);
            pp += "PressStart2P-Regular.ttf";
            if (FILE* pf = fopen(pp.c_str(), "rb")) {
                fclose(pf);
                static const ImWchar kPixRanges[] = { 0x0020, 0x007E, 0 };
                ImFontConfig pc; pc.OversampleH = 1; pc.OversampleV = 1; pc.PixelSnapH = true;
                set_raster_density(pc, density);
                g_smw_pixel16 = io.Fonts->AddFontFromFileTTF(pp.c_str(), 16.0f, &pc, kPixRanges);
                ImFontConfig pc2; pc2.OversampleH = 1; pc2.OversampleV = 1; pc2.PixelSnapH = true;
                set_raster_density(pc2, density);
                g_smw_pixel24 = io.Fonts->AddFontFromFileTTF(pp.c_str(), 24.0f, &pc2, kPixRanges);
            }
        }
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
            "apply_launcher_theme: anchor for '%s' matched %d times (expected 1). "
            "This recomp-ui version differs from the one this patch was written for."
            % (what, len(ms)))
    m = ms[0]
    return text[:m.start()] + repl_fn(m) + text[m.end():]


def patch(root, check_only=False):
    theme_h = root / "src/common/launcher_theme.h"
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    cmake = root / "cmake/recomp_ui_assets.cmake"
    fonts = root / "assets/common/fonts"
    src_ttf = HERE / "smw_launcher_assets" / "PressStart2P-Regular.ttf"
    src_ofl = HERE / "smw_launcher_assets" / "PressStart2P-OFL.txt"
    for f in (theme_h, imgui, cmake, src_ttf, src_ofl):
        if not f.is_file():
            raise SystemExit("apply_launcher_theme: missing file: %s" % f)
    if not fonts.is_dir():
        raise SystemExit("apply_launcher_theme: missing folder: %s" % fonts)

    t, g, c = read(theme_h), read(imgui), read(cmake)
    if MARK in t and MARK in g and MARK in c:
        print("apply_launcher_theme: already applied.")
        return 0
    if MARK in t or MARK in g or MARK in c:
        raise SystemExit("apply_launcher_theme: partially applied; restore recomp-ui and retry.")

    # 1) theme
    t = sub_once(
        t, r"static inline LauncherTheme launcher_theme_by_name\(const char\* name\) \{[ \t]*\r?\n",
        lambda m: fx(THEME_FUNC, t) + m.group(0) + fx(SMW_CHECK, t),
        "launcher_theme_by_name")

    # 2) ImGui
    g = sub_once(
        g, r"static ImFont\* g_emoji_font = nullptr;[^\n]*\n",
        lambda m: m.group(0) + "static ImFont* g_smw_pixel16 = nullptr;  // " + MARK + eol_of(g)
                  + "static ImFont* g_smw_pixel24 = nullptr;" + eol_of(g),
        "g_emoji_font")
    g = sub_once(
        g, r"[ \t]*emoji_atlas_reserve\(io\.Fonts, base_font, body\);",
        lambda m: fx(FONT_LOAD, g) + m.group(0),
        "emoji_atlas_reserve")
    # eyebrow: push before measuring, pop before the final Dummy
    g = sub_once(
        g, r"(void eyebrow_tracked\(const char\* s\) \{\r?\n    const LauncherTheme& th = \*g_th;\r?\n)",
        lambda m: m.group(1) + "    if (g_smw_pixel16) ImGui::PushFont(g_smw_pixel16);" + eol_of(g),
        "eyebrow_tracked head")
    g = sub_once(
        g, r"(    ImGui::Dummy\(ImVec2\(x - p\.x, h\)\);\r?\n)(    ImGui::Spacing\(\);\r?\n\})",
        lambda m: "    if (g_smw_pixel16) ImGui::PopFont();" + eol_of(g) + m.group(1) + m.group(2),
        "eyebrow_tracked tail")
    # game title
    g = sub_once(
        g,
        r"        ImGui::SetWindowFontScale\(1\.55f\);\r?\n        ImGui::TextUnformatted\(m->game_name \? m->game_name : \"\(null\)\"\);\r?\n        ImGui::SetWindowFontScale\(1\.0f\);",
        lambda m: fx(
            "        if (g_smw_pixel24) {\n"
            "            ImGui::PushFont(g_smw_pixel24);\n"
            "            ImGui::TextUnformatted(m->game_name ? m->game_name : \"(null)\");\n"
            "            ImGui::PopFont();\n"
            "        } else {\n"
            "            ImGui::SetWindowFontScale(1.55f);\n"
            "            ImGui::TextUnformatted(m->game_name ? m->game_name : \"(null)\");\n"
            "            ImGui::SetWindowFontScale(1.0f);\n"
            "        }", g),
        "game title")
    # PLAY button label
    g = sub_once(
        g, r"(    // centered \"▶ label\"\r?\n)(    float th_h = ImGui::GetTextLineHeight\(\);)",
        lambda m: m.group(1) + "    if (g_smw_pixel16) ImGui::PushFont(g_smw_pixel16);" + eol_of(g) + m.group(2),
        "neon_cta label head")
    g = sub_once(
        g, r"(    dl->AddText\(ImVec2\(cx \+ tri \+ gap, cy - th_h\*0\.5f\), fg, label\);\r?\n)",
        lambda m: m.group(1) + "    if (g_smw_pixel16) ImGui::PopFont();" + eol_of(g),
        "neon_cta label tail")

    # 3) cmake staging list
    c = sub_once(
        c, r"\"\$\{RUI_ASSETS\}/common/fonts/NotoSansSymbols2-Regular\.ttf\"\)",
        lambda m: '"${RUI_ASSETS}/common/fonts/NotoSansSymbols2-Regular.ttf"' + eol_of(c)
                  + '    "${RUI_ASSETS}/common/fonts/PressStart2P-Regular.ttf"' + eol_of(c)
                  + '    "${RUI_ASSETS}/common/fonts/PressStart2P-OFL.txt")  # ' + MARK,
        "font asset list")

    if check_only:
        print("apply_launcher_theme: all anchors found (no files written).")
        return 0
    write(theme_h, t)
    write(imgui, g)
    write(cmake, c)
    shutil.copyfile(src_ttf, fonts / "PressStart2P-Regular.ttf")
    shutil.copyfile(src_ofl, fonts / "PressStart2P-OFL.txt")
    print("apply_launcher_theme: applied (red SMW theme + pixel font for headings).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
