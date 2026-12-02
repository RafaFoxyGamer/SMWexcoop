#!/usr/bin/env python3
"""SMW EXCOOP: Fire Flower palette editor only has Cap & shirt and Overalls (no Skin, no Extras). Idempotent (SMW_EXCOOP_PAL13)."""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_PAL13"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_palette13: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
def rep(a, b):
    global g
    assert g.count(a) == 1, a[:70]
    g = g.replace(a, b, 1)
i = g.index('if (ImGui::BeginTable("##smw_fire", 5)) {')
loop = '            for (const SmwPalGroup& grp : kSmwPalGroups) {\n                ImGui::TableNextRow();'
j = g.index(loop, i)
g = g[:j] + '            for (const SmwPalGroup& grp : kSmwPalGroups) {\n                if (grp.n == 2) continue;   // ' + MARK + ': no Skin / Extras for the Fire Flower\n                ImGui::TableNextRow();' + g[j + len(loop):]
rep('            for (int i5 = 0; i5 < 15; ++i5) if (s5_fref[i5] >= 0) { s5_fire[s_pl][i5] = s5_fref[i5]; got = true; }',
    '            static const int kFireSlots[6] = { 7, 12, 8, 9, 10, 11 };\n            for (int k5 = 0; k5 < 6; ++k5) if (s5_fref[kFireSlots[k5]] >= 0) { s5_fire[s_pl][kFireSlots[k5]] = s5_fref[kFireSlots[k5]]; got = true; }')
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_palette13: applied.")
