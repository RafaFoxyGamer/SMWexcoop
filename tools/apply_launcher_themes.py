#!/usr/bin/env python3
"""SMW EXCOOP: launcher themes Light (default), Dark, Classic, Odyssey, picked in the Player tab, saved in theme.ini.
Usage: python tools/apply_launcher_themes.py <recomp-ui>   (idempotent)"""
import sys
from pathlib import Path

NEW_ODYSSEY = r'''static inline LauncherTheme launcher_theme_smw_odyssey(void) {   /* Super Mario Odyssey: cap red, overalls blue, moon gold */
    LauncherTheme t = launcher_theme_default();
    t.background = lng_rgba(0.039f,0.071f,0.157f,1); t.background2 = lng_rgba(0.075f,0.125f,0.259f,1);
    t.panel = lng_rgba(0.067f,0.110f,0.224f,1); t.panel_hovered = lng_rgba(0.114f,0.176f,0.341f,1);
    t.control = lng_rgba(0.094f,0.149f,0.294f,1); t.control_hovered = lng_rgba(0.149f,0.224f,0.416f,1);
    t.border = lng_rgba(0.208f,0.298f,0.510f,1);
    t.accent = lng_rgba(0.898f,0.114f,0.157f,1); t.accent_dim = lng_rgba(0.690f,0.067f,0.102f,1);
    t.accent_text = lng_rgba(1,1,1,1); t.accent2 = lng_rgba(1.000f,0.800f,0.200f,1);
    t.text = lng_rgba(0.980f,0.969f,0.933f,1); t.text_muted = lng_rgba(0.639f,0.698f,0.831f,1);
    t.scanlines = 0;
    return t;
}
'''
TH_H = r'''
/* SMW_EXCOOP_THEMES */
static inline LauncherTheme launcher_theme_smw_light(void) {
    LauncherTheme t = launcher_theme_default();
    t.background = lng_rgba(0.925f,0.934f,0.953f,1); t.background2 = lng_rgba(0.965f,0.969f,0.980f,1);
    t.panel = lng_rgba(1,1,1,1); t.panel_hovered = lng_rgba(0.937f,0.945f,0.969f,1);
    t.control = lng_rgba(0.906f,0.918f,0.949f,1); t.control_hovered = lng_rgba(0.838f,0.857f,0.918f,1);
    t.border = lng_rgba(0.745f,0.769f,0.839f,1);
    t.accent = lng_rgba(0.431f,0.247f,0.812f,1); t.accent_dim = lng_rgba(0.341f,0.173f,0.690f,1);
    t.accent_text = lng_rgba(1,1,1,1); t.accent2 = t.accent;
    t.text = lng_rgba(0.075f,0.090f,0.141f,1); t.text_muted = lng_rgba(0.345f,0.384f,0.490f,1);
    t.good = lng_rgba(0.043f,0.541f,0.318f,1); t.warn = lng_rgba(0.757f,0.447f,0.020f,1);
    t.focus_ring = lng_rgba(0.039f,0.447f,0.800f,1); t.scanlines = 0;
    return t;
}
static inline LauncherTheme launcher_theme_smw_dark(void) {
    LauncherTheme t = launcher_theme_default();
    t.background = lng_rgba(0.043f,0.043f,0.047f,1); t.background2 = lng_rgba(0.075f,0.075f,0.082f,1);
    t.panel = lng_rgba(0.090f,0.090f,0.098f,1); t.panel_hovered = lng_rgba(0.145f,0.145f,0.157f,1);
    t.control = lng_rgba(0.122f,0.122f,0.133f,1); t.control_hovered = lng_rgba(0.176f,0.176f,0.192f,1);
    t.border = lng_rgba(0.220f,0.220f,0.239f,1);
    t.text = lng_rgba(0.933f,0.933f,0.945f,1); t.text_muted = lng_rgba(0.576f,0.576f,0.620f,1);
    t.scanlines = 0;
    return t;
}
static inline LauncherTheme launcher_theme_smw_odyssey(void) {   /* Super Mario Odyssey: cap red, overalls blue, moon gold */
    LauncherTheme t = launcher_theme_default();
    t.background = lng_rgba(0.039f,0.071f,0.157f,1); t.background2 = lng_rgba(0.075f,0.125f,0.259f,1);
    t.panel = lng_rgba(0.067f,0.110f,0.224f,1); t.panel_hovered = lng_rgba(0.114f,0.176f,0.341f,1);
    t.control = lng_rgba(0.094f,0.149f,0.294f,1); t.control_hovered = lng_rgba(0.149f,0.224f,0.416f,1);
    t.border = lng_rgba(0.208f,0.298f,0.510f,1);
    t.accent = lng_rgba(0.898f,0.114f,0.157f,1); t.accent_dim = lng_rgba(0.690f,0.067f,0.102f,1);
    t.accent_text = lng_rgba(1,1,1,1); t.accent2 = lng_rgba(1.000f,0.800f,0.200f,1);
    t.text = lng_rgba(0.980f,0.969f,0.933f,1); t.text_muted = lng_rgba(0.639f,0.698f,0.831f,1);
    t.scanlines = 0;
    return t;
}
/* 0 Light (default), 1 Dark, 2 Classic (original violet), 3 Odyssey */
static inline LauncherTheme launcher_theme_from_index(int i) {
    switch (i) { case 1: return launcher_theme_smw_dark(); case 2: return launcher_theme_default();
                 case 3: return launcher_theme_smw_odyssey(); default: return launcher_theme_smw_light(); }
}
'''
BINDS_C = r'''
/* SMW_EXCOOP_THEMES: theme.ini (Theme = 0 Light, 1 Dark, 2 Classic, 3 Odyssey), beside config.ini */
static int smw_theme_path(char* out, size_t cap) {
    if (!g_launcher_config_path || !g_launcher_config_path[0]) return 0;
    size_t n = strlen(g_launcher_config_path), cut = n;
    while (cut > 0 && g_launcher_config_path[cut - 1] != '/' && g_launcher_config_path[cut - 1] != '\\') --cut;
    static const char kName[] = "theme.ini";
    if (cut + sizeof(kName) > cap) return 0;
    memcpy(out, g_launcher_config_path, cut);
    memcpy(out + cut, kName, sizeof(kName));
    return 1;
}
int launcher_theme_load(void) {
    char path[1024]; int v = 0;
    if (smw_theme_path(path, sizeof(path))) {
        FILE* f = fopen(path, "rb");
        if (f) {
            char line[128];
            while (fgets(line, sizeof(line), f)) {
                char* eq = strchr(line, '=');
                if (eq && smw_strnicmp(line, "Theme", 5) == 0) v = atoi(eq + 1);
            }
            fclose(f);
        }
    }
    return (v >= 0 && v <= 3) ? v : 0;
}
int launcher_theme_save(int value) {
    char path[1024];
    if (!smw_theme_path(path, sizeof(path))) return 0;
    FILE* f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP - launcher theme. Edited by the launcher.\r\nTheme = %d\r\n", value);
    fclose(f);
    return 1;
}
'''
UI_FN = r'''
/* SMW_EXCOOP_THEMES: live colour swap (no font rebuild). */
static void smw_theme_apply_colors(const LauncherTheme& th) {
    ImGuiStyle& s = ImGui::GetStyle();
    s.Colors[ImGuiCol_WindowBg] = col(th.background); s.Colors[ImGuiCol_ChildBg] = col(th.panel);
    s.Colors[ImGuiCol_PopupBg] = col(th.panel); s.Colors[ImGuiCol_Border] = col(th.border);
    s.Colors[ImGuiCol_FrameBg] = col(th.control); s.Colors[ImGuiCol_FrameBgHovered] = col(th.control_hovered);
    s.Colors[ImGuiCol_FrameBgActive] = col(th.control_hovered);
    s.Colors[ImGuiCol_Button] = col(th.control); s.Colors[ImGuiCol_ButtonHovered] = col(th.control_hovered);
    s.Colors[ImGuiCol_ButtonActive] = col(th.accent);
    s.Colors[ImGuiCol_Header] = col(th.control_hovered); s.Colors[ImGuiCol_HeaderHovered] = col(th.control_hovered);
    s.Colors[ImGuiCol_HeaderActive] = col(th.accent); s.Colors[ImGuiCol_CheckMark] = col(th.accent);
    s.Colors[ImGuiCol_Text] = col(th.text); s.Colors[ImGuiCol_TextDisabled] = col(th.text_muted);
    s.Colors[ImGuiCol_TextLink] = col(th.accent2); s.Colors[ImGuiCol_Separator] = col(th.border);
    s.Colors[ImGuiCol_ScrollbarBg] = col(th.panel); s.Colors[ImGuiCol_ScrollbarGrab] = col(th.border);
    s.Colors[ImGuiCol_ScrollbarGrabHovered] = col(th.control_hovered);
}
'''
UI_COMBO = r'''eyebrow("THEME");  // SMW_EXCOOP_THEMES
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
        ImGui::Dummy(ImVec2(0, px(6)));
        '''

def rw(f, fn):
    raw = f.read_bytes().decode("utf-8"); crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = fn(raw.replace("\r\n", "\n"))
    if g != raw.replace("\r\n", "\n"):
        f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8")); return True
    return False

def patch(root):
    c = root / "src/common"
    files = dict(h=c/"launcher_theme.h", b=c/"launcher_binds.c", bh=c/"launcher_binds.h",
                 ui=c/"backends/imgui/launcher_imgui.cpp", cap=c/"launcher_ng_capi.c")
    for f in files.values():
        if not f.is_file(): raise SystemExit("apply_launcher_themes: missing %s" % f)
    ch = False
    def h(s):
        if "SMW_EXCOOP_THEMES" in s:
            i = s.index("static inline LauncherTheme launcher_theme_smw_odyssey(void) {")
            j = s.index("/* 0 Light (default)")
            return s[:i] + NEW_ODYSSEY + s[j:]
        i = s.index("static inline LauncherTheme launcher_theme_by_name")
        return s[:i] + TH_H + "\n" + s[i:]
    def b(s):
        return s if "SMW_EXCOOP_THEMES" in s else s.rstrip("\n") + "\n" + BINDS_C
    def bh(s):
        a = "int  launcher_look_save(int which, int value);"
        return s if "launcher_theme_load" in s else s.replace(a, a + "\nint  launcher_theme_load(void);\nint  launcher_theme_save(int value);")
    def ui(s):
        if "SMW_EXCOOP_THEMES" in s: return s
        i = s.index("void apply_scale(const LauncherTheme& th, float scale")
        s = s[:i] + UI_FN + "\n" + s[i:]
        assert 'eyebrow("CHARACTER");' in s
        return s  # the THEME selector lives in the Menu tab (apply_launcher_menu.py)
    def cap(s):
        old = "LauncherTheme theme = launcher_theme_by_name(game ? game->theme : NULL);"
        new = "LauncherTheme theme = launcher_theme_from_index(launcher_theme_load()); /* SMW_EXCOOP_THEMES */"
        return s.replace(old, new)
    for k, fn in (("h", h), ("b", b), ("bh", bh), ("ui", ui), ("cap", cap)):
        ch |= rw(files[k], fn)
    print("apply_launcher_themes: applied." if ch else "apply_launcher_themes: nothing to change.")

if __name__ == "__main__":
    patch(Path(sys.argv[1]))
