#!/usr/bin/env python3
"""SMW EXCOOP: Discord presence from the launcher (menu / lobby + seats) and the version label
("Beta" / "Beta (Debug)") next to the seat count in the lobby. Idempotent.
Usage: python tools/apply_launcher_discord.py <recomp-ui>"""
import sys
from pathlib import Path
f = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
s = f.read_bytes().decode("utf-8", "surrogateescape")
MARK = "SMW_EXCOOP_DISCORD2"
# migrate v106 (version text inside the lobby header / menu): remove those spots, then apply the new layout
OLD = [
  '    ImGui::TextColored(col(th.accent), "%s", smw_version_label());\n    ImGui::SameLine();\n',
  '    ImGui::TextColored(col(th.text_muted), "SMWexcoop  %s", smw_version_label());\n',
  'extern "C" void SmwDiscord_Lobby(int, int);   // SMW_EXCOOP_DISCORD\n',
  'extern "C" void SmwDiscord_LauncherFrame(void);\n',
]
had_old = "SMW_EXCOOP_DISCORD\n" in s
if MARK in s:
    print("apply_launcher_discord: nothing to change."); raise SystemExit(0)
if had_old:
    for o in OLD: s = s.replace(o, "")
    s = s.replace("    SmwDiscord_LauncherFrame();\n", "")
    s = s.replace("    SmwDiscord_Lobby(s.seated_players, s.max_slots);\n", "")
    import re
    s = re.sub(r'static const char\* smw_version_label\(\) \{[^\n]*\n\n?', '', s)
decl = ('extern "C" void SmwDiscord_Lobby(int, int);   // ' + MARK + '\n'
        'extern "C" void SmwDiscord_LauncherFrame(void);\n'
        'static const char* smw_version_label() { const char* v = std::getenv("SMW_EXCOOP_VERSION_LABEL"); return (v && v[0]) ? v : "Beta"; }\n'
        '/* Game name + version, bottom-left corner of every launcher screen. */\n'
        'static void smw_draw_version_corner() {\n'
        '    char t[96]; std::snprintf(t, sizeof(t), "SMWexcoop  %s", smw_version_label());\n'
        '    ImDrawList* dl = ImGui::GetForegroundDrawList();\n'
        '    const ImVec2 ds = ImGui::GetIO().DisplaySize; const float fs = ImGui::GetFontSize();\n'
        '    dl->AddText(ImVec2(10.0f, ds.y - fs - 8.0f), IM_COL32(200, 200, 210, 170), t);\n'
        '}\n\n')
a = "/* SMW_EXCOOP_MENU: the \"Menu\" tab"
assert s.count(a) == 1, "decl anchor"
s = s.replace(a, decl + a, 1)
b = '    ImGui::TextColored(col(th.accent2), "PLAYERS");\n    ImGui::SameLine();\n'
assert s.count(b) == 1, "players anchor"
s = s.replace(b, b + '    SmwDiscord_Lobby(s.seated_players, s.max_slots);\n', 1)
c = "    smw_chat_poll();  // SMW_PC_PORT_CHAT\n"
assert s.count(c) == 1, "frame anchor"
s = s.replace(c, c + "    SmwDiscord_LauncherFrame();\n    smw_draw_version_corner();\n", 1)
f.write_bytes(s.encode("utf-8", "surrogateescape"))
print("apply_launcher_discord: applied.")
