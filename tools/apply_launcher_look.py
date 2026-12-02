#!/usr/bin/env python3
"""SMW EXCOOP: "Character" look choice (Mario / Luigi) on the Player tab (visual only).

Usage:  python tools/apply_launcher_look.py <path-to-recomp-ui>
Run AFTER apply_launcher_playernames.py. Idempotent (marker SMW_PC_PORT_LOOK).
 * launcher_binds.c/.h: launcher_look_load/save -> look.ini (Player1Look / Player2Look = 0|1)
 * Player page: "CHARACTER" section with Mario (original) / Luigi (custom) per player.
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_LOOK"

UI = r'''        ImGui::Dummy(ImVec2(0, px(6)));
        eyebrow("CHARACTER");  // SMW_PC_PORT_LOOK
        static int s_look[2];
        static bool s_look_loaded = false;
        if (!s_look_loaded) { s_look[0] = launcher_look_load(0); s_look[1] = launcher_look_load(1); s_look_loaded = true; }
        static const char* const kLookNames[2] = { "Mario", "Luigi" };
        for (int pl = 0; pl < 2; ++pl) {
            ImGui::PushID(100 + pl);
            ImGui::AlignTextToFramePadding();
            ImGui::TextColored(col(th.text_muted), pl == 0 ? "Player 1 / Netplay" : "Player 2 (Local)");
            ImGui::SameLine(px(200));
            for (int k = 0; k < 2; ++k) {
                if (k) ImGui::SameLine();
                if (ImGui::RadioButton(kLookNames[k], s_look[pl] == k)) { s_look[pl] = k; launcher_look_save(pl, k); }
            }
            ImGui::PopID();
        }
        ImGui::TextColored(col(th.text_muted),
            "Only changes how the character looks: controls and gameplay stay the same. "
            "Luigi is a temporary look (a little taller and thinner), applied to the second player.");
'''

BINDS = r'''/* SMW_PC_PORT_LOOK: look.ini (Player1Look / Player2Look = 0|1), beside config.ini */
static int smw_look_path(char* out, size_t cap) {
    if (!g_launcher_config_path || !g_launcher_config_path[0]) return 0;
    size_t n = strlen(g_launcher_config_path), cut = n;
    while (cut > 0 && g_launcher_config_path[cut - 1] != '/' && g_launcher_config_path[cut - 1] != '\\') --cut;
    static const char kName[] = "look.ini";
    if (cut + sizeof(kName) > cap) return 0;
    memcpy(out, g_launcher_config_path, cut);
    memcpy(out + cut, kName, sizeof(kName));
    return 1;
}

int launcher_look_load(int which) {
    char path[1024];
    int v[2] = {0, 0};
    if (smw_look_path(path, sizeof(path))) {
        FILE* f = fopen(path, "rb");
        if (f) {
            char line[128];
            while (fgets(line, sizeof(line), f)) {
                char* eq = strchr(line, '=');
                if (!eq) continue;
                if (smw_strnicmp(line, "Player1Look", 11) == 0) v[0] = atoi(eq + 1) != 0;
                else if (smw_strnicmp(line, "Player2Look", 11) == 0) v[1] = atoi(eq + 1) != 0;
            }
            fclose(f);
        }
    }
    return (which == 0 || which == 1) ? v[which] : 0;
}

int launcher_look_save(int which, int value) {
    char path[1024];
    int v[2] = { launcher_look_load(0), launcher_look_load(1) };
    if (which < 0 || which > 1 || !smw_look_path(path, sizeof(path))) return 0;
    v[which] = value != 0;
    FILE* f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP - sprite (visual only). Edited by the launcher.\r\nPlayer1Look = %d\r\nPlayer2Look = %d\r\n", v[0], v[1]);
    return fclose(f) == 0;
}

'''


def patch(root):
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    binds = root / "src/common/launcher_binds.c"
    bindsh = root / "src/common/launcher_binds.h"
    for f in (imgui, binds, bindsh):
        if not f.is_file():
            raise SystemExit("apply_launcher_look: missing file: %s" % f)

    def load(p):
        raw = p.read_bytes().decode("utf-8")
        return raw.count("\r\n") > raw.count("\n") / 2, raw.replace("\r\n", "\n")

    def store(p, g, crlf):
        p.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8"))

    crlf, g = load(binds)
    if "launcher_look_load" not in g:
        a = g.find("/* ---- SMW_PC_PORT_PALNAMES")
        if a < 0:
            raise SystemExit("apply_launcher_look: anchor not found in launcher_binds.c")
        g = g[:a] + BINDS + g[a:]
        store(binds, g, crlf)
    crlf, g = load(bindsh)
    if "launcher_look_load" not in g:
        k = "int  launcher_player_save(const char* name);"
        if k not in g:
            raise SystemExit("apply_launcher_look: anchor not found in launcher_binds.h")
        g = g.replace(k, k + "\nint  launcher_look_load(int which);\nint  launcher_look_save(int which, int value);", 1)
        store(bindsh, g, crlf)
    crlf, g = load(imgui)
    if MARK not in g:
        m = re.search(r'Colors are in the PALETTE card below\."\);\n', g)
        if not m:
            raise SystemExit("apply_launcher_look: Player page anchor not found (run apply_launcher_playernames.py first)")
        g = g[:m.end()] + UI + g[m.end():]
        store(imgui, g, crlf)
    # an earlier version compared 13 characters; the keys have 11
    crlf, g = load(binds)
    if '"Player1Look", 13' in g or '"Player2Look", 13' in g:
        g = g.replace('"Player1Look", 13', '"Player1Look", 11').replace('"Player2Look", 13', '"Player2Look", 11')
        store(binds, g, crlf)
    print("apply_launcher_look: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
