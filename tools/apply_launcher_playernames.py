#!/usr/bin/env python3
"""SMW EXCOOP base: "Player" tab = names + palette.

Usage:  python tools/apply_launcher_playernames.py <path-to-recomp-ui>
Run AFTER apply_launcher_repalette.py. Idempotent (marker SMW_PC_PORT_PLAYERNAMES).
 * the "Palette" top button is called "Player" again
 * the Player page asks for two names: Player 1 / Netplay (the netplay name) and Player 2 (Local 2 Controller)
 * player.ini keeps both (PlayerName / Player2Name)
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_PLAYERNAMES"

PAGE = r'''        eyebrow("PLAYER NAMES");  // SMW_PC_PORT_PLAYERNAMES
        static char s_p2[17];
        static bool s_p2_loaded = false;
        if (!s_p2_loaded) { launcher_player2_load(s_p2, sizeof(s_p2)); s_p2_loaded = true; }
        ImGui::AlignTextToFramePadding();
        ImGui::TextColored(col(th.text_muted), "Player 1 / Netplay");
        ImGui::SameLine(px(200));
        ImGui::SetNextItemWidth(px(260));
        if (ImGui::InputTextWithHint("##smw_p1_name", "Player 1", m->s.netplay_player_name, 17))
            launcher_player_save(m->s.netplay_player_name);
        ImGui::AlignTextToFramePadding();
        ImGui::TextColored(col(th.text_muted), "Player 2 (Local)");
        ImGui::SameLine(px(200));
        ImGui::SetNextItemWidth(px(260));
        if (ImGui::InputTextWithHint("##smw_p2_name", "Player 2", s_p2, sizeof(s_p2)))
            launcher_player2_save(s_p2);
        ImGui::TextColored(col(th.text_muted),
            "Player 1 / Netplay is the name other players see online and on LAN. Player 2 is for Local 2 Controller. "
            "Names show above the players. Colors are in the PALETTE card below.");
'''

SAVE_NEW = r'''int launcher_player_save(const char* name) {
    char path[1024];
    char p2[64];
    if (!smw_player_path(path, sizeof(path))) return 0;
    launcher_player2_load(p2, sizeof(p2));
    FILE* f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP - jogador. Editado pelo launcher.\r\nPlayerName = %s\r\nPlayer2Name = %s\r\n",
            name ? name : "", p2);
    return fclose(f) == 0;
}

/* SMW_PC_PORT_PLAYERNAMES: Player 2 name (Local 2 Controller) lives in the same file. */
void launcher_player2_load(char* name, size_t cap) {
    char path[1024];
    if (!name || cap == 0) return;
    name[0] = '\0';
    if (!smw_player_path(path, sizeof(path))) return;
    FILE* f = fopen(path, "rb");
    if (!f) return;
    char line[256];
    while (fgets(line, sizeof(line), f)) {
        if (smw_strnicmp(line, "Player2Name", 11) != 0) continue;
        char* eq = strchr(line, '=');
        if (!eq) continue;
        char* v = eq + 1;
        while (*v == ' ' || *v == '\t') ++v;
        char* e = v + strlen(v);
        while (e > v && (e[-1] == ' ' || e[-1] == '\t' || e[-1] == '\r' || e[-1] == '\n')) *--e = '\0';
        snprintf(name, cap, "%s", v);
        break;
    }
    fclose(f);
}

int launcher_player2_save(const char* name) {
    char path[1024];
    char p1[64];
    if (!smw_player_path(path, sizeof(path))) return 0;
    launcher_player_load(p1, sizeof(p1));
    FILE* f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP - jogador. Editado pelo launcher.\r\nPlayerName = %s\r\nPlayer2Name = %s\r\n",
            p1, name ? name : "");
    return fclose(f) == 0;
}
'''


def patch(root):
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    binds = root / "src/common/launcher_binds.c"
    bindsh = root / "src/common/launcher_binds.h"
    for f in (imgui, binds, bindsh):
        if not f.is_file():
            raise SystemExit("apply_launcher_playernames: missing file: %s" % f)

    def load(p):
        raw = p.read_bytes().decode("utf-8")
        return raw, raw.count("\r\n") > raw.count("\n") / 2, raw.replace("\r\n", "\n")

    def store(p, g, crlf):
        p.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8"))

    g, crlf, g = load(imgui)[0], load(imgui)[1], load(imgui)[2]
    if 'ui_text("Palette")' in g:   # the top button must always read "Player" (even on re-runs)
        g = g.replace('ui_text("Palette")', 'ui_text("Player")')
        store(imgui, g, crlf)
    if MARK not in g:
        a = g.index('        eyebrow("PLAYER");')
        b = g.index("    }\n    end_panel();", a)
        g = g[:a] + PAGE + g[b:]
        store(imgui, g, crlf)
    raw, crlf, g = load(binds)
    if MARK not in g:
        a = g.index("int launcher_player_save(const char* name) {")
        b = g.index("\n}\n", a) + 3
        g = g[:a] + SAVE_NEW + g[b:]
        store(binds, g, crlf)
    raw, crlf, g = load(bindsh)
    if "launcher_player2_load" not in g:
        g = g.replace("int  launcher_player_save(const char* name);",
                      "int  launcher_player_save(const char* name);\nvoid launcher_player2_load(char* name, size_t cap);\nint  launcher_player2_save(const char* name);")
        store(bindsh, g, crlf)
    print("apply_launcher_playernames: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
