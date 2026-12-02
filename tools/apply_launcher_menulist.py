#!/usr/bin/env python3
"""SMW EXCOOP: (1) rename the player-hosted server card to "Netplay (CMD)"; (2) Menu tab: visual list of main game tracks,
each marked "Not Available For Now" (placeholder). Usage: python tools/apply_launcher_menulist.py <recomp-ui> (run after apply_launcher_menu.py; idempotent)"""
import re, sys
from pathlib import Path

LIST = r'''
    ImGui::Dummy(ImVec2(0, px(10)));   // SMW_EXCOOP_MENULIST
    eyebrow("ROM MUSIC");
    {
        static const char* const kTracks[] = { "Overworld", "Athletic", "Underground", "Underwater",
                                               "Castle", "Ghost House", "Boss Battle", "Star Power", "Course Clear" };
        if (ImGui::BeginTable("smw_rom_music", 2, ImGuiTableFlags_RowBg | ImGuiTableFlags_BordersInnerH | ImGuiTableFlags_SizingStretchProp)) {
            for (const char* t : kTracks) {
                ImGui::TableNextRow();
                ImGui::TableSetColumnIndex(0); ImGui::TextUnformatted(t);
                ImGui::TableSetColumnIndex(1); ImGui::TextColored(col(th.text_muted), "Not Available For Now");
            }
            ImGui::EndTable();
        }
    }
'''
ANCHOR = '''            ImGui::TextColored(col(th.text_muted), "Put .wav files in the 'music' folder.");
    }
'''
def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file(): raise SystemExit("apply_launcher_menulist: missing %s" % f)
    raw = f.read_bytes().decode("utf-8"); crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    # v81 trees: drop the Menu PLAYERS selector (the player count is chosen in the lobby now)
    g = re.sub(r'\n    ImGui::Dummy\(ImVec2\(0, px\(10\)\)\);   // SMW_EXCOOP_PLAYERS\n.*?"Restart to apply\."\);\n    \}\n', '\n', g, flags=re.S)
    for old in ("Online (Player-hosted server)", "Online (CMD server)", "Online (CMD Server)"):
        g = g.replace(old, "Netplay (CMD)")
    if "SMW_EXCOOP_MENULIST" not in g:
        assert ANCHOR in g, "run apply_launcher_menu.py first"
        g = g.replace(ANCHOR, ANCHOR + LIST, 1)
    if g != raw.replace("\r\n", "\n"):
        f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8")); print("apply_launcher_menulist: applied.")
    else:
        print("apply_launcher_menulist: nothing to change.")
if __name__ == "__main__":
    patch(Path(sys.argv[1]))
