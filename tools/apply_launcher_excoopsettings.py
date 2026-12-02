#!/usr/bin/env python3
"""SMW EXCOOP (v146): Settings gets an EXCOOP category (Name tags background; saved in SMW_config.ini [coop] NameTagBackground)
and the beta hides every Mods control in the lobby (vanilla + co-op only). Idempotent (SMW_EXCOOP_EXCOOPSET)."""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_EXCOOPSET"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_excoopsettings: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
def rep(a, b):
    global g
    assert g.count(a) == 1, a[:70]
    g = g.replace(a, b, 1)
if '#include "smw_launcher_i18n.h"' not in g:
    for anchor in ('#include "imgui_internal.h"', '#include "imgui.h"'):
        if anchor in g:
            g = g.replace(anchor, anchor + '\n#include "smw_launcher_i18n.h"   // SMW_EXCOOP_I18N', 1); break
    else:
        raise SystemExit("no include anchor")
rep("    // Row 1: DISPLAY | AUDIO share the top band.", '''    {   // ''' + MARK + ''': EXCOOP category (co-op options, client side)
        static bool nt_loaded = false, nt_bg = true;
        if (!nt_loaded) {
            std::string v;
            if (smw_cfg::Get("coop", "NameTagBackground", v)) nt_bg = std::atoi(v.c_str()) != 0;
            nt_loaded = true;
        }
        ImGui::TextColored(col(th.accent2), "%s", "EXCOOP");
        ImGui::AlignTextToFramePadding();
        ImGui::TextUnformatted(ui_text("Name tags background"));
        ImGui::SameLine(px(260));
        if (ImGui::Checkbox("##smw_nt_bg", &nt_bg))
            smw_cfg::Set("coop", "NameTagBackground", nt_bg ? "1" : "0");
        ImGui::Separator();
        ImGui::Spacing();
    }
    // Row 1: DISPLAY | AUDIO share the top band.''')
# beta: no Mods controls in the lobby
rep("#if RECOMP_UI_ENABLE_MODS\n    if (m->mods) {\n        ImGui::SetCursorScreenPos(ImVec2(next_x, cta_y));\n        if (ImGui::Button(s.is_host ? ui_text(\"Mods\")",
    "#if RECOMP_UI_ENABLE_MODS\n    if (false && m->mods) {   // " + MARK + ": no mods in the beta\n        ImGui::SetCursorScreenPos(ImVec2(next_x, cta_y));\n        if (ImGui::Button(s.is_host ? ui_text(\"Mods\")")
rep("    if (!m->mods || !out || cap == 0) return false;\n    const auto* lmods = m->mods;",
    "    if (true || !m->mods || !out || cap == 0) return false;   // " + MARK + "\n    const auto* lmods = m->mods;")
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_excoopsettings: applied.")
