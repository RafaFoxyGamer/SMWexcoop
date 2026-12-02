#!/usr/bin/env python3
"""SMW EXCOOP: Yoshi palette = ONE color choice (yours; netplay syncs it to the others). Idempotent (SMW_EXCOOP_PAL7).
Run AFTER apply_launcher_palette6.py.  Usage: python tools/apply_launcher_palette7.py <recomp-ui>"""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_PAL7"
root = Path(sys.argv[1])
def rd(p): return p.read_bytes().decode("utf-8", "surrogateescape")
bc, gi = root/"src/common/launcher_binds.c", root/"src/common/backends/imgui/launcher_imgui.cpp"
c, g = rd(bc), rd(gi)
if MARK in c:
    print("apply_launcher_palette7: nothing to change."); raise SystemExit(0)
def n(s): return s.replace("\r\n", "\n")
cl, gl = c.count("\r\n") > c.count("\n") / 2, g.count("\r\n") > g.count("\n") / 2
c, g = n(c), n(g)
def rep(s, a, b):
    assert s.count(a) == 1, a[:70]
    return s.replace(a, b, 1)
c = rep(c, '    const int dflt[8] = { 8, 4, 6, 10, 8, 4, 6, 10 };\n    for (int i = 0; i < 8; ++i) yoshi[i] = dflt[i];',
           '    for (int i = 0; i < 8; ++i) yoshi[i] = 0;   /* 0 = game default; only yoshi[0] is used (SMW_EXCOOP_PAL7) */')
c = rep(c, '''        if (smw_strnicmp(line, "YoshiColor", 10) == 0) {
            int k = atoi(line + 10) - 1, x = atoi(v);
            if (k >= 0 && k < 8 && (x == 4 || x == 6 || x == 8 || x == 10)) yoshi[k] = x;''',
           '''        if (smw_strnicmp(line, "YoshiColor", 10) == 0) {
            const char* kk = line + 10;
            while (*kk == ' ' || *kk == '\\t') ++kk;
            int x = atoi(v);
            if (*kk == '\\0' && (x == 4 || x == 6 || x == 8 || x == 10)) yoshi[0] = x;''')
c = rep(c, '    for (int i = 0; i < 8; ++i) fprintf(f, "YoshiColor%d = %d\\r\\n", i + 1, yoshi[i]);',
           '    fprintf(f, "YoshiColor = %d\\r\\n", yoshi[0]);   /* SMW_EXCOOP_PAL7 */')
a = g.find('        for (int pl = 0; pl < 8; ++pl) {\n            ImGui::PushID(2000 + pl);')
b = g.find('        if (ch5) launcher_pal3_save(s5_fire, s5_yoshi);')
assert 0 < a < b
g = g[:a] + '''        {   // SMW_EXCOOP_PAL7: only your own Yoshi color; netplay syncs it to the other players
            static const char* const kYn[5] = { "Default", "Green", "Red", "Blue", "Yellow" };
            static const int kYv[5] = { 0, 4, 6, 8, 10 };
            for (int q = 0; q < 5; ++q) {
                if (q) ImGui::SameLine();
                if (ImGui::RadioButton(kYn[q], s5_yoshi[0] == kYv[q]) && s5_yoshi[0] != kYv[q]) {
                    s5_yoshi[0] = kYv[q]; ch5 = true;
                }
            }
        }
''' + g[b:]
g = rep(g, '"Yoshi color for each player (the Yoshi takes the color of whoever rides it).");', '"Your Yoshi color (the Yoshi takes it while you ride it; synced to the other players in netplay). Default = automatic color by player.");')
if cl: c = c.replace("\n", "\r\n")
if gl: g = g.replace("\n", "\r\n")
bc.write_bytes(c.encode("utf-8", "surrogateescape")); gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_palette7: applied.")
