#!/usr/bin/env python3
"""SMW EXCOOP: the Player tab has ONE player ("Player"): no Player 2 name, colors or character choice.

Usage:  python tools/apply_launcher_oneplayer.py <path-to-recomp-ui>
Run AFTER apply_launcher_look.py. Idempotent (every edit is skipped when its text is already gone).
"""
import re
import sys
from pathlib import Path


def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_oneplayer: missing file: %s" % f)
    raw = f.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    before = g

    # names: drop the Player 2 field, call the first one "Player"
    m = re.search(r'        ImGui::AlignTextToFramePadding\(\);\n        ImGui::TextColored\(col\(th\.text_muted\), "Player 2 \(Local\)"\);\n'
                  r'.*?launcher_player2_save\(s_p2\);\n', g, re.S)
    if m:
        g = g[:m.start()] + g[m.end():]
    g = g.replace('"Player 1 / Netplay");\n        ImGui::SameLine(px(200));\n        ImGui::SetNextItemWidth(px(260));\n        if (ImGui::InputTextWithHint("##smw_p1_name"',
                  '"Player");\n        ImGui::SameLine(px(200));\n        ImGui::SetNextItemWidth(px(260));\n        if (ImGui::InputTextWithHint("##smw_p1_name"')
    g = re.sub(r'"Player 1 / Netplay is the name other players see online and on LAN\. Player 2 is for Local 2 Controller\. "\n\s*"Names show above the players\. Colors are in the PALETTE card below\."',
               '"This is your name: other players see it online and on LAN, and it shows above your character. "\n            "Colors are in the PALETTE card below."', g)

    # palette: no "Edit colors of Player 1 / Player 2" switch
    a = g.find('    ImGui::TextColored(col(th.text), "Edit colors of");')
    if a >= 0:
        b = g.find("&s_pl, 1);\n", a)
        if b > a:
            g = g[:a] + g[b + len("&s_pl, 1);\n"):]

    g = g.replace('InputTextWithHint("##smw_p1_name", "Player 1"', 'InputTextWithHint("##smw_p1_name", "Player"')

    # character: a single row
    g = g.replace("for (int pl = 0; pl < 2; ++pl) {\n            ImGui::PushID(100 + pl);", "for (int pl = 0; pl < 1; ++pl) {\n            ImGui::PushID(100 + pl);")
    g = g.replace('pl == 0 ? "Player 1 / Netplay" : "Player 2 (Local)"', '"Player"')
    g = g.replace("Luigi is a temporary look (a little taller and thinner), applied to the second player.",
                  "Luigi is a temporary look (a little taller and thinner).")

    # no "Local 2 Controller" card in the Netplay page
    m = re.search(r'    if \(np_mode_card\(th, "local2p".*?\n    \}\n', g, re.S)
    if m:
        g = g[:m.start()] + "    // SMW_PC_PORT_ONEPLAYER: Local 2 Controller removed\n" + g[m.end():]

    # no glove / shoe / detail colors: they also tint smoke and other white things
    a = g.find("        // Gloves & shoes: the fixed colors")
    if a >= 0:
        b = g.find("        ImGui::EndTable();", a)
        if b > a:
            g = g[:a] + "        // SMW_PC_PORT_ONEPLAYER: gloves & shoes colors removed (they changed smoke and other white things)\n" + g[b:]

    # Mario / Luigi as a list (combo) instead of radio buttons
    m = re.search(r'            for \(int k = 0; k < 2; \+\+k\) \{\n                if \(k\) ImGui::SameLine\(\);\n'
                  r'                if \(ImGui::RadioButton\(kLookNames\[k\], s_look\[pl\] == k\)\) \{ s_look\[pl\] = k; launcher_look_save\(pl, k\); \}\n            \}\n', g)
    if m:
        g = g[:m.start()] + (
            '            ImGui::SetNextItemWidth(px(260));\n'
            '            if (ImGui::BeginCombo("##smw_look", kLookNames[s_look[pl] ? 1 : 0])) {\n'
            '                for (int k = 0; k < 2; ++k)\n'
            '                    if (ImGui::Selectable(kLookNames[k], s_look[pl] == k)) { s_look[pl] = k; launcher_look_save(pl, k); }\n'
            '                ImGui::EndCombo();\n'
            '            }\n') + g[m.end():]

    # Settings > Controller: only one player (no Player 2 tab)
    g = g.replace("    int n = launcher_model_visible_player_count(m);\n    if (n < 1) n = 1;\n    if (n > LNG_MAX_PLAYERS) n = LNG_MAX_PLAYERS;\n    if (s_player_tab",
                  "    int n = 1;   // SMW EXCOOP: a single player\n    if (s_player_tab", 1)

    if g == before:
        print("apply_launcher_oneplayer: nothing to change.")
        return
    f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8"))
    print("apply_launcher_oneplayer: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
