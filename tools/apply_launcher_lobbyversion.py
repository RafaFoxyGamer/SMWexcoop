#!/usr/bin/env python3
"""SMW EXCOOP: "Version" column (Beta / Beta (Debug)) in the lobby browser. Idempotent.
The backend (smw_netplay_lobby.c) puts the build label in RecompLauncherCNetplayLobby.game_version.
Usage: python tools/apply_launcher_lobbyversion.py <recomp-ui>"""
import sys
from pathlib import Path
f = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
s = f.read_bytes().decode("utf-8", "surrogateescape")
MARK = "SMW_EXCOOP_LOBBYVER"
if MARK in s:
    print("apply_launcher_lobbyversion: nothing to change."); raise SystemExit(0)
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b, 1)
rep('ImGui::BeginTable("netplay_lobby_table", 5,', 'ImGui::BeginTable("netplay_lobby_table", 6,')
rep('        ImGui::TableSetupColumn("Join", ImGuiTableColumnFlags_WidthFixed, px(80));\n        ImGui::TableHeadersRow();\n        if (rows <= 0) {',
    '        ImGui::TableSetupColumn("Version", ImGuiTableColumnFlags_WidthFixed, px(110));   // ' + MARK + '\n'
    '        ImGui::TableSetupColumn("Join", ImGuiTableColumnFlags_WidthFixed, px(80));\n        ImGui::TableHeadersRow();\n        if (rows <= 0) {')
rep('            for (int c = 1; c < 5; ++c) {\n                ImGui::TableSetColumnIndex(c);\n                ImGui::TextUnformatted("");',
    '            for (int c = 1; c < 6; ++c) {\n                ImGui::TableSetColumnIndex(c);\n                ImGui::TextUnformatted("");')
rep('                ImGui::TextColored(col(th.text_muted), "—");\n            ImGui::TableSetColumnIndex(4);\n            {\n                ImVec2 cell',
    '                ImGui::TextColored(col(th.text_muted), "—");\n'
    '            ImGui::TableSetColumnIndex(4);\n            table_row_vcenter(lobby_row_h, text_h);\n'
    '            if (row.game_version[0]) ImGui::TextUnformatted(row.game_version);\n            else ImGui::TextColored(col(th.text_muted), "—");\n'
    '            ImGui::TableSetColumnIndex(5);\n            {\n                ImVec2 cell')
f.write_bytes(s.encode("utf-8", "surrogateescape"))
print("apply_launcher_lobbyversion: applied.")
