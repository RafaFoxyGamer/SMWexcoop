#!/usr/bin/env python3
"""SMW EXCOOP: Settings gets "Automatic renderer" + "Target FPS" (Unlimited / Limited N). Saved in SMW_config.ini
[video] AutoRenderer / TargetFps; the game switches renderer on its own to fit the target. Idempotent (SMW_EXCOOP_TARGETFPS)."""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_TARGETFPS"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_targetfps: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
def rep(a, b):
    global g
    assert g.count(a) == 1, a[:70]
    g = g.replace(a, b, 1)
if '#include "smw_launcher_i18n.h"' not in g:
    for anchor in ('#include "imgui_internal.h"', '#include "imgui.h"'):
        if anchor in g:
            g = g.replace(anchor, anchor + '\n#include "smw_launcher_i18n.h"   // SMW_EXCOOP_I18N', 1)
            break
    else:
        raise SystemExit("apply_launcher_targetfps: no include anchor")
rep('    // VSync sits with frame interpolation because both decide how a finished', '''    {   // SMW_EXCOOP_TARGETFPS: automatic renderer + target FPS (saved in SMW_config.ini [video])
        static bool tf_loaded = false;
        static int tf_limited = 0, tf_val = 75, tf_auto = 1;
        if (!tf_loaded) {
            std::string v;
            if (smw_cfg::Get("video", "TargetFps", v)) { int t = std::atoi(v.c_str()); if (t > 0) { tf_limited = 1; tf_val = t; } }
            if (smw_cfg::Get("video", "AutoRenderer", v)) tf_auto = std::atoi(v.c_str()) != 0;
            tf_loaded = true;
        }
        bool tf_ch = false;
        row_label_right("Automatic renderer", th, cb);
        bool tf_a = tf_auto != 0;
        if (ImGui::Checkbox("##smw_autorend", &tf_a)) { tf_auto = tf_a ? 1 : 0; tf_ch = true; }
        row_label_right("Target FPS", th, px(SETTINGS_CTRL_W));
        ImGui::PushID("smw_targetfps");
        if (ImGui::RadioButton("Unlimited", tf_limited == 0) && tf_limited != 0) { tf_limited = 0; tf_ch = true; }
        ImGui::SameLine();
        if (ImGui::RadioButton("Limited", tf_limited == 1) && tf_limited != 1) { tf_limited = 1; tf_ch = true; }
        if (tf_limited) {
            ImGui::SameLine();
            ImGui::SetNextItemWidth(px(110));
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

    // VSync sits with frame interpolation because both decide how a finished''')
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_targetfps: applied.")
