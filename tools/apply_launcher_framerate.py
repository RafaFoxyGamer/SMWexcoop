#!/usr/bin/env python3
"""SMW EXCOOP: the dashboard's "Client Mods" tab becomes "Framerate" (automatic renderer + Target FPS).
Also removes the same options from Settings if apply_launcher_targetfps.py put them there. Idempotent (SMW_EXCOOP_FRAMERATE)."""
import sys, re
from pathlib import Path
MARK = "SMW_EXCOOP_FRAMERATE6"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_framerate: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
UPGRADE = ("/* SMW_EXCOOP_FRAMERATE:" in g) or ("/* SMW_EXCOOP_FRAMERATE2:" in g) or ("/* SMW_EXCOOP_FRAMERATE3:" in g) or ("/* SMW_EXCOOP_FRAMERATE4:" in g) or ("/* SMW_EXCOOP_FRAMERATE5:" in g)
def rep(a, b):
    global g
    assert g.count(a) == 1, a[:70]
    g = g.replace(a, b, 1)
if '#include "smw_launcher_i18n.h"' not in g:
    for anchor in ('#include "imgui_internal.h"', '#include "imgui.h"'):
        if anchor in g:
            g = g.replace(anchor, anchor + '\n#include "smw_launcher_i18n.h"   // SMW_EXCOOP_I18N', 1); break
    else:
        raise SystemExit("apply_launcher_framerate: no include anchor")
# 1) drop the old Settings block (v142)
a = g.find("    {   // SMW_EXCOOP_TARGETFPS")
if a >= 0:
    b = g.find("    // VSync sits with frame interpolation", a)
    assert b > a
    g = g[:a] + g[b:]
# 2) the page
page = '''/* SMW_EXCOOP_FRAMERATE6: "Render" tab = automatic renderer + target FPS (SMW_config.ini [video]). */
static int smw_fr_read_renderer() {   /* SMW_config.ini [video] Renderer first, else NewRenderer in config.ini; default 0 = stable */
    { std::string rv; if (smw_cfg::Get("video", "Renderer", rv)) return std::atoi(rv.c_str()) != 0; }
    std::string d = smw_cfg::Dir(); if (d.empty()) return 0;
    FILE* f = std::fopen((d + "/config.ini").c_str(), "rb"); if (!f) return 0;
    char line[512]; int val = 0;
    while (std::fgets(line, sizeof line, f)) {
        const char* q = line; while (*q == ' ' || *q == '\\t') ++q;
        if (std::strncmp(q, "NewRenderer", 11) == 0) { const char* e = std::strchr(q, '='); if (e) val = std::atoi(e + 1) != 0; }
    }
    std::fclose(f); return val;
}
static void smw_fr_write_renderer(int v) {   /* [video] Renderer in SMW_config.ini (the game reads it) + the NewRenderer line of config.ini */
    smw_cfg::Set("video", "Renderer", v ? "1" : "0");
    std::string d = smw_cfg::Dir(); if (d.empty()) return;
    std::string path = d + "/config.ini", out; bool found = false;
    FILE* f = std::fopen(path.c_str(), "rb");
    if (f) {
        char line[1024];
        while (std::fgets(line, sizeof line, f)) {
            const char* q = line; while (*q == ' ' || *q == '\\t') ++q;
            if (std::strncmp(q, "NewRenderer", 11) == 0) { out += v ? "NewRenderer = 1\\r\\n" : "NewRenderer = 0\\r\\n"; found = true; }
            else out += line;
        }
        std::fclose(f);
    }
    if (!found) out += v ? "\\r\\n[Graphics]\\r\\nNewRenderer = 1\\r\\n" : "\\r\\n[Graphics]\\r\\nNewRenderer = 0\\r\\n";
    f = std::fopen(path.c_str(), "wb"); if (f) { std::fwrite(out.data(), 1, out.size(), f); std::fclose(f); }
}
static void draw_framerate_page(LauncherModel* m, const LauncherTheme& th) {
    (void)m;
    static bool tf_loaded = false;
    static double tf_seen = -10.0;   /* reload the saved values every time the tab is opened again */
    if (ImGui::GetTime() - tf_seen > 0.5) tf_loaded = false;
    tf_seen = ImGui::GetTime();
    static int tf_limited = 0, tf_val = 75, tf_auto = 1, tf_rend = 0;
    if (!tf_loaded) {
        std::string v;
        if (smw_cfg::Get("video", "TargetFps", v)) { int t = std::atoi(v.c_str()); if (t > 0) { tf_limited = 1; tf_val = t; } }
        if (smw_cfg::Get("video", "AutoRenderer", v)) tf_auto = std::atoi(v.c_str()) != 0;
        tf_rend = smw_fr_read_renderer();
        tf_loaded = true;
    }
    bool tf_ch = false;
    const float x2 = px(260);
    ImGui::TextColored(col(th.accent2), "%s", ui_text("Render"));
    ImGui::Dummy(ImVec2(0, px(14)));
    ImGui::AlignTextToFramePadding();
    ImGui::TextUnformatted(ui_text("Automatic renderer"));
    ImGui::SameLine(x2);
    bool tf_a = tf_auto != 0;
    if (ImGui::Checkbox("##smw_autorend", &tf_a)) { tf_auto = tf_a ? 1 : 0; tf_ch = true; }
    ImGui::Dummy(ImVec2(0, px(6)));
    ImGui::AlignTextToFramePadding();
    ImGui::TextUnformatted(ui_text("Manual renderer"));
    ImGui::SameLine(x2);
    ImGui::PushID("smw_manrend");
    if (ImGui::RadioButton(ui_text("Stable"), tf_rend == 0) && tf_rend != 0) { tf_rend = 0; smw_fr_write_renderer(0); tf_auto = 0; tf_ch = true; }
    ImGui::SameLine();
    if (ImGui::RadioButton(ui_text("Optimized"), tf_rend == 1) && tf_rend != 1) { tf_rend = 1; smw_fr_write_renderer(1); tf_auto = 0; tf_ch = true; }
    ImGui::PopID();
    ImGui::Dummy(ImVec2(0, px(6)));
    ImGui::AlignTextToFramePadding();
    ImGui::TextUnformatted(ui_text("Target FPS"));
    ImGui::SameLine(x2);
    ImGui::PushID("smw_targetfps");
    if (ImGui::RadioButton(ui_text("Unlimited"), tf_limited == 0) && tf_limited != 0) { tf_limited = 0; tf_ch = true; }
    ImGui::SameLine();
    if (ImGui::RadioButton(ui_text("Limited"), tf_limited == 1) && tf_limited != 1) { tf_limited = 1; tf_ch = true; }
    if (tf_limited) {
        ImGui::SameLine();
        ImGui::SetNextItemWidth(px(130));
        if (ImGui::InputInt("##tfv", &tf_val, 5, 15)) {
            if (tf_val < 20) tf_val = 20;
            if (tf_val > 1000) tf_val = 1000;
            tf_ch = true;
        }
    }
    ImGui::PopID();
    if (tf_ch) {
        smw_cfg::Set("video", "AutoRenderer", tf_auto ? "1" : "0");
        smw_cfg::Set("video", "TargetFps", tf_limited ? std::to_string(tf_val) : std::string("0"));
    }
}

'''
if UPGRADE:   # v143 tree: swap the old page, nav/view edits are already there
    a = g.index("/* SMW_EXCOOP_FRAMERATE"); b = g.index("void draw_settings(LauncherModel* m, const LauncherTheme& th) {")
    g = g[:a] + page + g[b:]
    g = g.replace('ui_text("Framerate")', 'ui_text("Render")')
    if "SMW_EXCOOP_FRAMERATE5: no Play" not in g:
        g = g.replace("    draw_footer(m, th, footer_h);", "    if (m->view != LNG_VIEW_MODS) draw_footer(m, th, footer_h);   // SMW_EXCOOP_FRAMERATE5: no Play on the Render tab", 1)
    if crlf: g = g.replace("\n", "\r\n")
    gi.write_bytes(g.encode("utf-8", "surrogateescape")); print("apply_launcher_framerate: upgraded."); raise SystemExit(0)
rep("void draw_settings(LauncherModel* m, const LauncherTheme& th) {", page + "void draw_settings(LauncherModel* m, const LauncherTheme& th) {")
# 3) nav button + view
rep("(m->mods ? 1 : 0) +", "1 +")
rep('''            if (m->mods) {
                ImGui::SameLine(0, gap);
                if (ImGui::Button(ui_text("Client Mods"), ImVec2(w, px(34))))
                    launcher_model_set_view(m, LNG_VIEW_MODS);
            }''', '''            {
                ImGui::SameLine(0, gap);
                if (ImGui::Button(ui_text("Render"), ImVec2(w, px(34))))
                    launcher_model_set_view(m, LNG_VIEW_MODS);
            }''')
g = g.replace('ui_text("Framerate")', 'ui_text("Render")')
rep("    draw_footer(m, th, footer_h);", "    if (m->view != LNG_VIEW_MODS) draw_footer(m, th, footer_h);   // SMW_EXCOOP_FRAMERATE5: no Play on the Render tab")
rep("case LNG_VIEW_MODS:       draw_mods(m, th);                 break;",
    "case LNG_VIEW_MODS:       draw_framerate_page(m, th);       break;")
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_framerate: applied.")
