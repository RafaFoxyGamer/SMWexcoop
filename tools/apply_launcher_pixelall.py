#!/usr/bin/env python3
"""SMW EXCOOP: pixel font for the WHOLE launcher (Lato stays as a fallback for symbols), no disabled placeholder cards,
and the player-hosted server needs only IP + port (no password).
Usage: python tools/apply_launcher_pixelall.py <path-to-recomp-ui>   (idempotent; run after apply_launcher_pixeltight.py)
"""
import re
import sys
from pathlib import Path

MARK = "SMW_EXCOOP_PIXELALL"
OLD_BASE = """    if (font_path && font_path[0]) {
        base_font = io.Fonts->AddFontFromFileTTF(font_path, body, &cfg, kRanges);
        loaded = base_font != nullptr;
    }
"""
NEW_BASE = """    if (font_path && font_path[0]) {
        /* SMW_EXCOOP_PIXELALL: the pixel font is the base font; Lato is merged behind it and only
         * supplies glyphs the pixel font does not have (dashes, arrows, ...). */
        std::string pxp(font_path);
        const size_t psl = pxp.find_last_of("/\\\\");
        bool pix_ok = false;
        if (psl != std::string::npos) {
            pxp.resize(psl + 1);
            pxp += "PressStart2P-Regular.ttf";
            if (FILE* pf = std::fopen(pxp.c_str(), "rb")) { std::fclose(pf); pix_ok = true; }
        }
        if (pix_ok) {
            static const ImWchar kPixBase[] = { 0x0020, 0x007E, 0 };
            ImFontConfig bc; bc.OversampleH = 1; bc.OversampleV = 1; bc.PixelSnapH = true;
            bc.GlyphExtraAdvanceX = -2.0f;
            set_raster_density(bc, density);
            base_font = io.Fonts->AddFontFromFileTTF(pxp.c_str(), 12.0f, &bc, kPixBase);
            if (base_font) {
                ImFontConfig lc = cfg; lc.MergeMode = true;
                io.Fonts->AddFontFromFileTTF(font_path, body, &lc, kRanges);
            }
        }
        if (!base_font) base_font = io.Fonts->AddFontFromFileTTF(font_path, body, &cfg, kRanges);
        loaded = base_font != nullptr;
    }
"""


def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_pixelall: missing file: %s" % f)
    raw = f.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    before = g
    if MARK not in g:
        if OLD_BASE not in g:
            raise SystemExit("apply_launcher_pixelall: base font block not found")
        g = g.replace(OLD_BASE, NEW_BASE, 1)
    # tight letters: absolute values, so every run ends in the same state (12px base / 16px / 24px fonts)
    g = re.sub(r"(\bbc\.GlyphExtraAdvanceX = )-?[0-9.]+f", r"\g<1>-2.0f", g)
    g = re.sub(r"(\bpc\.GlyphExtraAdvanceX = )-?[0-9.]+f", r"\g<1>-2.0f", g)
    g = re.sub(r"(\bpc2\.GlyphExtraAdvanceX = )-?[0-9.]+f", r"\g<1>-3.0f", g)
    g = g.replace("x += ImGui::CalcTextSize(buf).x + px(0.4f);", "x += ImGui::CalcTextSize(buf).x;")
    # older trees still carry a "have_official ? A : B" placeholder text for the missing-server case: keep A only
    g = re.sub(r'have_official \? ("[^"]*")\s*:\s*"[^"]*"', r"\1", g)
    # an old placeholder card ("online_nocmd", always disabled) may still be in the tree: remove it
    g = re.sub(r'[ \t]*(?://[^\n]*\n[ \t]*)?ImGui::SetCursorScreenPos\([^\n]*\n[ \t]*ImGui::BeginDisabled\(true\);\n[ \t]*np_mode_card\(th, "online_nocmd".*?ImGui::EndDisabled\(\);\n', "", g, flags=re.S)
    # the "no CMD / official server" card is only shown when it is really available (no disabled placeholder card)
    if "if (have_official) {  // SMW_EXCOOP_HIDE_SOON" not in g:
        g = g.replace("        const bool have_official = smw_official_url(ourl, sizeof(ourl));\n",
                      "        const bool have_official = smw_official_url(ourl, sizeof(ourl));\n        if (have_official) {  // SMW_EXCOOP_HIDE_SOON\n", 1)
        g = g.replace("            np_enter_netplay(m, 2);\n        }\n    }\n    draw_online_cmd_modal(m, th);",
                      "            np_enter_netplay(m, 2);\n        }\n        }\n    }\n    draw_online_cmd_modal(m, th);", 1)
    # player-hosted server: IP + port only
    g = g.replace('''        ImGui::SetNextItemWidth(px(280));
        ImGui::InputText("Password (if any)", m->netplay_password,
                         sizeof(m->netplay_password), ImGuiInputTextFlags_Password);
''', "")
    g = g.replace('''            const auto* np = np_cb(m);
            std::snprintf(m->netplay_lobby_url, sizeof(m->netplay_lobby_url),
                          "ws://%s:%s", ip, port[0] ? port : "8765");''', '''            const auto* np = np_cb(m);
            m->netplay_password[0] = 0;   // no password: IP + port only
            std::snprintf(m->netplay_lobby_url, sizeof(m->netplay_lobby_url),
                          "ws://%s:%s", ip, port[0] ? port : "8765");''')
    g = g.replace("Type its IP, port and password (if any).", "Type its IP and port.")
    if g == before:
        print("apply_launcher_pixelall: nothing to change.")
        return
    f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8"))
    print("apply_launcher_pixelall: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
