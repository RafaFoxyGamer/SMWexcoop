#!/usr/bin/env python3
"""SMW EXCOOP base: working Host Game / Join Game tabs (direct connect by IP:port).

Usage:  python tools/apply_launcher_netjoin.py <path-to-recomp-ui> [--check]
Run AFTER apply_launcher_hosting.py. Idempotent (marker SMW_PC_PORT_NETJOIN).

Host Game: "Host & Play" fills the launcher's netplay launch (slot 0, transport
"host": binds the chosen UDP port, accepts the first guest) and starts the game.
Join Game: type the host's IP:port and press Join (slot 1). Each player plays with
their OWN controls (player 1 bindings); nobody needs to configure controller 2.
Only active in builds with SMW_NATIVE_NETPLAY (m->netplay_supported).
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_NETJOIN"

PAGES = r'''// SMW_PC_PORT_NETJOIN: Host Game / Join Game by direct connection (IP:port).
static bool mod_commit_netplay_launch(LauncherModel* m);   // defined further down
static void smw_note(const char* t) {
    ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(1, 1, 1, 0.65f));
    ImGui::TextWrapped("%s", t);
    ImGui::PopStyleColor();
}

static bool smw_net_launch(LauncherModel* m, int slot, const char* bind, const char* peer) {
    if (!launcher_model_can_launch(m)) {
        std::snprintf(m->netplay_status, sizeof(m->netplay_status),
                      "Cannot start: select your ROM first.");
        return false;
    }
    if (!mod_commit_netplay_launch(m)) return false;
    RecompLauncherCNetplayLaunch l{};
    l.enabled = 1;
    l.local_slot = slot;
    l.input_player = -1;                 // each player uses their own player-1 controls
    std::snprintf(l.bind_hostport, sizeof(l.bind_hostport), "%s", bind);
    std::snprintf(l.peer_hostport, sizeof(l.peer_hostport), "%s", peer);
    l.session_id = 0x534D5701u;         // both sides must agree
    l.input_delay = 2;
    l.max_slots = 2;
    l.player_count = 2;
    l.occupied_mask = 3;
    l.rollback = 1;
    l.transport_host = 1;               // host binds a port, guest dials it (LAN/direct UDP)
    m->s.netplay_launch = l;
    m->action = LNG_ACTION_LAUNCH;
    return true;
}

void draw_host_page(LauncherModel* m, const LauncherTheme& th) {
    (void)th;
    static char s_room[33] = "My room";
    static int  s_port = 7777;
    static bool s_srv_mods = false;
    if (begin_panel("host_game")) {
        eyebrow("HOST GAME");
        if (!m->netplay_supported)
            smw_note("This build was made without netplay. Run BUILD_SMW_EXCOOP.bat with SMW_NETPLAY=1 to enable it.");
        else
            smw_note("Press Host & Play, then give the other player your IP and the port. "
                     "Enable the co-op mod in Client Mods on both PCs and pick 2 Player in the save menu. "
                     "You both use your own controls (player 1); nobody needs controller 2.");
        ImGui::Dummy(ImVec2(0, px(6)));
        ImGui::SetNextItemWidth(px(260));
        ImGui::InputText("Room name", s_room, sizeof(s_room));
        ImGui::SetNextItemWidth(px(260));
        ImGui::InputInt("UDP port", &s_port);
        if (s_port < 1024) s_port = 1024;
        if (s_port > 65535) s_port = 65535;
        ImGui::TextUnformatted("Players: 2 (more later)");
        ImGui::Checkbox("Server-side mods (later)", &s_srv_mods);
        ImGui::Dummy(ImVec2(0, px(6)));
        ImGui::BeginDisabled(!m->netplay_supported);
        if (ImGui::Button("Host & Play", ImVec2(px(160), px(34)))) {
            char bind[64];
            std::snprintf(bind, sizeof(bind), "0.0.0.0:%d", s_port);
            smw_net_launch(m, 0, bind, "");
        }
        ImGui::EndDisabled();
        if (m->netplay_status[0]) smw_note(m->netplay_status);
    }
    end_panel();
}

void draw_join_page(LauncherModel* m, const LauncherTheme& th) {
    (void)th;
    static char s_addr[64] = "127.0.0.1:7777";
    if (begin_panel("join_game")) {
        eyebrow("JOIN GAME");
        if (!m->netplay_supported)
            smw_note("This build was made without netplay. Run BUILD_SMW_EXCOOP.bat with SMW_NETPLAY=1 to enable it.");
        else
            smw_note("Type the host's address as IP:port. Two windows on the same PC: use 127.0.0.1:7777. "
                     "Use your own controls (player 1). The public room list comes later.");
        ImGui::Dummy(ImVec2(0, px(6)));
        ImGui::SetNextItemWidth(px(260));
        ImGui::InputText("Host address", s_addr, sizeof(s_addr));
        ImGui::BeginDisabled(!m->netplay_supported || !s_addr[0]);
        if (ImGui::Button("Join", ImVec2(px(160), px(34))))
            smw_net_launch(m, 1, "0.0.0.0:0", s_addr);
        ImGui::EndDisabled();
        if (m->netplay_status[0]) smw_note(m->netplay_status);
    }
    end_panel();
}

'''


def read(p): return p.read_bytes().decode("utf-8")
def write(p, s): p.write_bytes(s.encode("utf-8"))
def eol_of(t): return "\r\n" if t.count("\r\n") > t.count("\n") / 2 else "\n"
def fx(s, text): return s.replace("\r\n", "\n").replace("\n", eol_of(text))


def patch(root, check_only=False):
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not imgui.is_file():
        raise SystemExit("apply_launcher_netjoin: missing file: %s" % imgui)
    g = read(imgui)
    if MARK in g:
        print("apply_launcher_netjoin: already applied.")
        return 0
    if "SMW_PC_PORT_HOSTING: Host Game" not in g:
        raise SystemExit("apply_launcher_netjoin: run tools/apply_launcher_hosting.py first.")
    pat = r"// SMW_PC_PORT_HOSTING: Host Game.*?(?=void draw_chat_page\(LauncherModel\* m, const LauncherTheme& th\) \{)"
    ms = list(re.finditer(pat, g, re.S))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_netjoin: pages anchor matched %d times (expected 1)." % len(ms))
    g = g[:ms[0].start()] + fx(PAGES, g) + g[ms[0].end():]
    if check_only:
        print("apply_launcher_netjoin: all anchors found (no files written).")
        return 0
    write(imgui, g)
    print("apply_launcher_netjoin: applied (Host & Play / Join by IP).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
