#!/usr/bin/env python3
"""SMW EXCOOP: "Menu" tab in the launcher: THEME selector + background MUSIC picker (player-supplied .wav files in a music/ folder).
Usage: python tools/apply_launcher_menu.py <recomp-ui>   (run after apply_launcher_themes.py; idempotent)"""
import re, shutil, sys
from pathlib import Path

PAGE = r'''
/* SMW_EXCOOP_MENU: the "Menu" tab - theme + background music. */
void draw_menu_page(LauncherModel* m, const LauncherTheme& th) {
    (void)m;
    eyebrow("THEME");
    {
        static const char* const kThemeNames[4] = { "Light", "Dark", "Classic", "Odyssey" };
        static int s_theme = -1;
        if (s_theme < 0) s_theme = launcher_theme_load();
        ImGui::SetNextItemWidth(px(260));
        if (ImGui::BeginCombo("##smw_theme", kThemeNames[s_theme])) {
            for (int k = 0; k < 4; ++k)
                if (ImGui::Selectable(kThemeNames[k], s_theme == k)) {
                    s_theme = k; launcher_theme_save(k);
                    *const_cast<LauncherTheme*>(g_th) = launcher_theme_from_index(k);
                    smw_theme_apply_colors(*g_th);
                }
            ImGui::EndCombo();
        }
    }
    ImGui::Dummy(ImVec2(0, px(10)));
    eyebrow("MUSIC");
    {
        smwmusic::State& st = smwmusic::S();
        smwmusic::Tick();
        const char* cur = st.current.empty() ? "Off" : nullptr;
        std::string curname = st.current.empty() ? "" : std::filesystem::path(st.current).stem().string();
        ImGui::SetNextItemWidth(px(320));
        if (ImGui::BeginCombo("##smw_music", cur ? cur : curname.c_str())) {
            if (ImGui::Selectable("Off", st.current.empty())) { smwmusic::Stop(); smwmusic::SavePrefs(); }
            for (const std::string& f : st.files) {
                std::string nm = std::filesystem::path(f).stem().string();
                if (ImGui::Selectable(nm.c_str(), st.current == f)) { smwmusic::Play(f); smwmusic::SavePrefs(); }
            }
            ImGui::EndCombo();
        }
        ImGui::SameLine();
        if (ImGui::Button("Refresh")) { smwmusic::Scan(); }
        int vol = st.volume;
        ImGui::SetNextItemWidth(px(320));
        if (ImGui::SliderInt("##smw_music_vol", &vol, 0, 100, "Volume %d")) smwmusic::SetVolume(vol);
        if (ImGui::IsItemDeactivatedAfterEdit()) smwmusic::SavePrefs();
        if (st.files.empty())
            ImGui::TextColored(col(th.text_muted), "Put .wav files in the 'music' folder.");
    }
}
'''
NAVBTN = '''            if (ImGui::Button(ui_text("Menu"), ImVec2(w, px(34))))   // SMW_EXCOOP_MENU
                launcher_model_set_view(m, LNG_VIEW_MENU);
            ImGui::SameLine(0, gap);
'''
def patch(root):
    here = Path(__file__).resolve().parent
    c = root / "src/common"
    mh, ui = c / "launcher_model.h", c / "backends/imgui/launcher_imgui.cpp"
    for f in (mh, ui): 
        if not f.is_file(): raise SystemExit("apply_launcher_menu: missing %s" % f)
    shutil.copyfile(here / "smw_launcher_assets/smw_menu_music.h", c / "backends/imgui/smw_menu_music.h")
    def rw(f, fn):
        raw = f.read_bytes().decode("utf-8"); crlf = raw.count("\r\n") > raw.count("\n") / 2
        g = fn(raw.replace("\r\n", "\n"))
        if g != raw.replace("\r\n", "\n"):
            f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8")); return True
        return False
    def fm(s):
        return s if "LNG_VIEW_MENU" in s else s.replace("    LNG_VIEW__COUNT,", "    LNG_VIEW_MENU,   /* SMW_EXCOOP_MENU */\n    LNG_VIEW__COUNT,", 1)
    def fu(s):
        if "SMW_EXCOOP_MENU" in s:
            return s
        # strip the old THEME block from the Player page (v76 trees)
        s = re.sub(r'eyebrow\("THEME"\);  // SMW_EXCOOP_THEMES\n        \{.*?\n        \}\n        ImGui::Dummy\(ImVec2\(0, px\(6\)\)\);\n        (?=eyebrow\("CHARACTER"\);)', '', s, flags=re.S)
        s = s.replace('#include "launcher_sdlcompat.h"   // pulls the right SDL header + event shim',
                      '#include "launcher_sdlcompat.h"   // pulls the right SDL header + event shim\n#include "launcher_binds.h"\n#include "smw_menu_music.h"   // SMW_EXCOOP_MENU', 1)
        assert "smw_menu_music.h" in s
        i = s.index("void draw_player_page(LauncherModel* m, const LauncherTheme& th) {")
        i = s.rfind("// SMW_PC_PORT_PLAYER", 0, i)
        s = s[:i] + PAGE + "\n" + s[i:]
        s = s.replace("case LNG_VIEW_PLAYER:     draw_player_page(m, th);          break;",
                      "case LNG_VIEW_PLAYER:     draw_player_page(m, th);          break;\n        case LNG_VIEW_MENU:       draw_menu_page(m, th);            break;", 1)
        s = s.replace("m->view == LNG_VIEW_CONTROLLER || m->view == LNG_VIEW_PLAYER)",
                      "m->view == LNG_VIEW_CONTROLLER || m->view == LNG_VIEW_PLAYER || m->view == LNG_VIEW_MENU)")
        s = s.replace("const int count = 1 + 1 + (m->mods ? 1 : 0) +", "const int count = 1 + 1 + 1 + (m->mods ? 1 : 0) +", 1)
        anchor = "            if (m->mods) {\n                ImGui::SameLine(0, gap);\n                if (ImGui::Button(ui_text(\"Client Mods\")"
        assert anchor in s
        s = s.replace(anchor, "            ImGui::SameLine(0, gap);\n" + NAVBTN.rsplit("            ImGui::SameLine(0, gap);\n",1)[0] + anchor, 1)
        s = s.replace("    smw_chat_poll();  // SMW_PC_PORT_CHAT\n", "    smw_chat_poll();  // SMW_PC_PORT_CHAT\n    smwmusic::Tick();\n", 1)
        s = s.replace("    LNG_ImplSDL_Shutdown();\n", "    smwmusic::Shutdown();\n    LNG_ImplSDL_Shutdown();\n", 1)
        for need in ("smwmusic::Tick();\n    {   // right-aligned", "smwmusic::Shutdown();", "draw_menu_page(m, th);            break;", "LNG_VIEW_MENU);"):
            assert need in s or need.startswith("smwmusic::Tick") , need
        return s
    ch = rw(mh, fm); ch |= rw(ui, fu)
    print("apply_launcher_menu: applied." if ch else "apply_launcher_menu: nothing to change.")
if __name__ == "__main__":
    patch(Path(sys.argv[1]))
