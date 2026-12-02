#!/usr/bin/env python3
"""SMW EXCOOP: third character look (Toad) in the launcher's Player tab. look.ini values: 0 Mario, 1 Luigi, 2 Toad.
Usage: python tools/apply_launcher_toad.py <path-to-recomp-ui>   (run after apply_launcher_oneplayer.py; idempotent)
"""
import re
import sys
from pathlib import Path


def patch(root):
    ui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    bd = root / "src/common/launcher_binds.c"
    for f in (ui, bd):
        if not f.is_file():
            raise SystemExit("apply_launcher_toad: missing file: %s" % f)
    changed = False
    for f, pairs in (
        (bd, [("v[0] = atoi(eq + 1) != 0;", "v[0] = (atoi(eq + 1) >= 0 && atoi(eq + 1) <= 4) ? atoi(eq + 1) : 0;"),
              ("v[1] = atoi(eq + 1) != 0;", "v[1] = (atoi(eq + 1) >= 0 && atoi(eq + 1) <= 4) ? atoi(eq + 1) : 0;"),
              ("v[which] = value != 0;", "v[which] = (value >= 0 && value <= 4) ? value : 0;")]),
        (ui, [('static const char* const kLookNames[2] = { "Mario", "Luigi" };', 'static const char* const kLookNames[5] = { "Mario", "Luigi", "Toad", "Wario", "Waluigi" };'),
              ('static const char* const kLookNames[3] = { "Mario", "Luigi", "Toad" };', 'static const char* const kLookNames[5] = { "Mario", "Luigi", "Toad", "Wario", "Waluigi" };'),
              ("kLookNames[s_look[pl] ? 1 : 0]", "kLookNames[(s_look[pl] >= 0 && s_look[pl] < 5) ? s_look[pl] : 0]"),
              ("for (int k = 0; k < 2; ++k)\n                    if (ImGui::Selectable(kLookNames[k]", "for (int k = 0; k < 5; ++k)\n                    if (ImGui::Selectable(kLookNames[k]"),
              ("for (int k = 0; k < 3; ++k)\n                    if (ImGui::Selectable(kLookNames[k]", "for (int k = 0; k < 5; ++k)\n                    if (ImGui::Selectable(kLookNames[k]")]),
    ):
        raw = f.read_bytes().decode("utf-8")
        crlf = raw.count("\r\n") > raw.count("\n") / 2
        g = raw.replace("\r\n", "\n")
        for a, b in pairs:
            g = g.replace(a, b)
        # persisted trees may already carry the 3-look patch: widen it to 5 looks
        g = re.sub(r"(>= 0 && (?:atoi\(eq \+ 1\)|value) <= )2\)", r"\g<1>4)", g)
        g = re.sub(r"(s_look\[pl\] < )3\)", r"\g<1>5)", g)
        g = re.sub(r"(for \(int k = 0; k < )3(; \+\+k\)\n\s+if \(ImGui::Selectable\(kLookNames)", r"\g<1>5\2", g)
        # 5 looks -> 6 looks (Yoshi)
        g = g.replace('"Wario", "Waluigi" };', '"Wario", "Waluigi", "Yoshi" };').replace('kLookNames[5] =', 'kLookNames[6] =')
        g = g.replace("<= 4) ? atoi(eq + 1) : 0;", "<= 5) ? atoi(eq + 1) : 0;").replace("<= 4) ? value : 0;", "<= 5) ? value : 0;")
        g = g.replace("s_look[pl] < 5)", "s_look[pl] < 6)")
        g = re.sub(r"(for \(int k = 0; k < )5(; \+\+k\)\n\s+if \(ImGui::Selectable\(kLookNames)", r"\g<1>6\2", g)
        if g != raw.replace("\r\n", "\n"):
            f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8"))
            changed = True
    print("apply_launcher_toad: applied." if changed else "apply_launcher_toad: nothing to change.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
