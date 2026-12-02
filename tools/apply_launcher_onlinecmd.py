#!/usr/bin/env python3
"""SMW EXCOOP base: Online = own server run from a CMD window, plus the official-server card (shown only when official_server.txt exists).

Usage:  python tools/apply_launcher_onlinecmd.py <path-to-recomp-ui>
Run AFTER apply_launcher_excoop.py. Idempotent (marker SMW_PC_PORT_ONLINECMD).

 * The ONLINE card becomes "Online (CMD server)": a small box asks for the server
   IP, port and (optional) password printed by START_LOBBY_SERVER.bat, then goes to
   the online lobby on ws://IP:PORT.
 * A new card "Online (no CMD)" is shown only when official_server.txt exists.
"""
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_ONLINECMD"

MODAL = r'''
// SMW_PC_PORT_ONLINECMD: connect to a lobby server started with START_LOBBY_SERVER.bat
static bool s_cmd_modal_open = false;
static bool smw_official_url(char* out, size_t cap) {
    FILE* f = std::fopen("official_server.txt", "rb");
    if (!f) return false;
    out[0] = 0;
    if (!std::fgets(out, (int)cap, f)) { std::fclose(f); return false; }
    std::fclose(f);
    size_t n = std::strlen(out);
    while (n && (out[n-1] == '\r' || out[n-1] == '\n' || out[n-1] == ' ')) out[--n] = 0;
    return std::strncmp(out, "ws://", 5) == 0 || std::strncmp(out, "wss://", 6) == 0;
}
static void draw_online_cmd_modal(LauncherModel* m, const LauncherTheme& th) {
    static char ip[128] = "";
    static char port[16] = "8765";
    if (s_cmd_modal_open) ImGui::OpenPopup("Online (Player-hosted server)");
    ImVec2 center = ImGui::GetMainViewport()->GetCenter();
    ImGui::SetNextWindowPos(center, ImGuiCond_Appearing, ImVec2(0.5f, 0.5f));
    if (ImGui::BeginPopupModal("Online (Player-hosted server)", nullptr, ImGuiWindowFlags_AlwaysAutoResize)) {
        ImGui::TextWrapped("Type the IP and port shown in the window of "
                           "START_LOBBY_SERVER.bat (the host keeps it open).");
        ImGui::Spacing();
        ImGui::SetNextItemWidth(px(280));
        ImGui::InputText("Server IP", ip, sizeof(ip));
        ImGui::SetNextItemWidth(px(160));
        ImGui::InputText("Port", port, sizeof(port), ImGuiInputTextFlags_CharsDecimal);
        ImGui::SetNextItemWidth(px(280));
        ImGui::InputText("Password (if any)", m->netplay_password,
                         sizeof(m->netplay_password), ImGuiInputTextFlags_Password);
        ImGui::Spacing();
        if (ImGui::Button("Cancel", ImVec2(px(120), 0))) {
            s_cmd_modal_open = false;
            ImGui::CloseCurrentPopup();
        }
        ImGui::SameLine();
        const bool ok = ip[0] && np_valid_port(port);
        ImGui::BeginDisabled(!ok);
        if (ImGui::Button("Connect", ImVec2(px(140), 0))) {
            const auto* np = np_cb(m);
            std::snprintf(m->netplay_lobby_url, sizeof(m->netplay_lobby_url),
                          "ws://%s:%s", ip, port[0] ? port : "8765");
            if (np && np->set_lobby_url) np->set_lobby_url(np->ctx, m->netplay_lobby_url);
            np_save_network_settings(m);
            s_cmd_modal_open = false;
            ImGui::CloseCurrentPopup();
            np_enter_netplay(m, 2);
        }
        ImGui::EndDisabled();
        ImGui::EndPopup();
    }
}

'''

SOON = r'''
    // SMW_PC_PORT_ONLINECMD: official server card (enabled when official_server.txt exists).
    ImGui::SetCursorScreenPos(ImVec2(row.x + card_w + px(24), row.y + px(215)));
    {
        char ourl[200];
        const bool have_official = smw_official_url(ourl, sizeof(ourl));
        ImGui::BeginDisabled(!have_official);
        const bool official_hit = np_mode_card(th, "online_official",
            "Online (Official SMW EXCOOP server)",
            "Play on the official server. Nothing to install or run.",
            card_w, have_official);
        ImGui::EndDisabled();
        if (official_hit && have_official) {
            const auto* np = np_cb(m);
            std::snprintf(m->netplay_lobby_url, sizeof(m->netplay_lobby_url), "%s", ourl);
            if (np && np->set_lobby_url) np->set_lobby_url(np->ctx, ourl);
            np_enter_netplay(m, 2);
        }
    }
'''


def read(p): return p.read_bytes().decode("utf-8")
def write(p, s): p.write_bytes(s.encode("utf-8"))


def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_onlinecmd: missing file: %s" % f)
    raw = read(f)
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    if MARK in g:
        print("apply_launcher_onlinecmd: already applied.")
        return
    if "SMW_PC_PORT_NETMODES" not in g:
        raise SystemExit("apply_launcher_onlinecmd: run the netmodes patch first.")

    def rep(old, new):
        nonlocal g
        if g.count(old) != 1:
            raise SystemExit("apply_launcher_onlinecmd: anchor matched %d times: %r" % (g.count(old), old[:60]))
        g = g.replace(old, new)

    rep('np_mode_card(th, "online", "Online Netplay",\n                                         online_body, card_w, true);',
        'np_mode_card(th, "online", "Online (Player-hosted server)",\n'
        '                                         "Connect to a server hosted by another player (START_LOBBY_SERVER.bat). "\n'
        '                                         "Type its IP, port and password (if any).", card_w, true);')
    i = g.index("    if (online_hit) {")
    j = g.index("    /* Say which of the three it is", i)
    g = g[:i] + "    if (online_hit) s_cmd_modal_open = true;  // " + MARK + "\n\n" + g[j:]
    rep("    // SMW_PC_PORT_NETMODES: local 2-controller co-op (no network).",
        SOON + "    draw_online_cmd_modal(m, th);\n    // SMW_PC_PORT_NETMODES: local 2-controller co-op (no network).")
    k = g.index("void draw_netplay_mode_page(LauncherModel* m, const LauncherTheme& th) {")
    g = g[:k] + MODAL + g[k:]
    # NETPLAY button: right side (where PLAY was), same red neon style as PLAY.
    rep("        const float net_w = px(170.0f);\n        ImGui::SetCursorScreenPos(ImVec2(play_x - net_w - px(12.0f), cta_y));\n        if (ImGui::Button(ui_text(\"NETPLAY\"), ImVec2(net_w, play_h))) {",
        "        ImGui::SetCursorScreenPos(ImVec2(play_x, cta_y));  // " + MARK + "\n        if (neon_cta(\"##netplay_btn\", ui_text(\"NETPLAY\"), ImVec2(play_w, play_h), true)) {")
    if crlf: g = g.replace("\n", "\r\n")
    write(f, g)
    print("apply_launcher_onlinecmd: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
