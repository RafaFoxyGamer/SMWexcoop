#!/usr/bin/env python3
"""SMW EXCOOP (v146): (1) the Netplay card connects straight to the fixed server (no IP/port box, no 'CMD');
(2) Netplay rooms need 2..N players again; (3) Solo (1 player) is its own card on the mode page.
Run near the END of the launcher chain. Idempotent (SMW_EXCOOP_FIXEDSERVER)."""
import re, sys
from pathlib import Path
MARK = "SMW_EXCOOP_FIXEDSERVER"
URL = "ws://thomas.proxy.rlwy.net:51215"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_fixedserver: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
# (1) card + direct connect
pat = re.compile(r'const bool online_hit = np_mode_card\(th, "online",.*?card_w, true\);', re.S)
assert len(pat.findall(g)) == 1, "online card"
g = pat.sub('const bool online_hit = np_mode_card(th, "online", "Netplay",\n'
            '                                         "Play online on the official SMW EXCOOP server. Nothing to install or run.",\n'
            '                                         card_w, true);', g, count=1)
a = "    if (online_hit) s_cmd_modal_open = true;  // SMW_PC_PORT_ONLINECMD"
assert g.count(a) == 1, "online_hit"
g = g.replace(a, '''    if (online_hit) {   // ''' + MARK + ''': fixed server, cannot be changed from the launcher
        const auto* np_fx = np_cb(m);
        m->netplay_password[0] = 0;
        std::snprintf(m->netplay_lobby_url, sizeof(m->netplay_lobby_url), "%s", "''' + URL + '''");
        if (np_fx && np_fx->set_lobby_url) np_fx->set_lobby_url(np_fx->ctx, m->netplay_lobby_url);
        np_save_network_settings(m);
        np_enter_netplay(m, 2);
    }''', 1)
# (2) minimum 2 seats again
g = g.replace("    if (n < 1) n = 1;   // SMW_EXCOOP_SOLO", "    if (n < 2) n = 2;")
g = g.replace("for (int n = 1; n <= sync_max; ++n) {", "for (int n = 2; n <= sync_max; ++n) {")
# (3) solo card where Local 2 Controller used to be
b = "    // SMW_PC_PORT_ONEPLAYER: Local 2 Controller removed\n"
assert g.count(b) == 1, "oneplayer anchor"
solo = '''    // SMW_EXCOOP_FIXEDSERVER: Solo (1 player) = full co-op engine (name tags, characters), no network, no lobby
    ImGui::SetCursorScreenPos(ImVec2(row.x, row.y + px(190)));
    if (np_mode_card(th, "solo1p", "Solo (1 Player)",
                     "Play alone on this PC with the full co-op engine (name tags, characters). No network, no lobby.",
                     card_w, true)) {
        if (launcher_model_can_launch(m) && launcher_model_prepare_rom_patch(m)) {
            m->netplay_status[0] = '\\0';
#ifdef _WIN32
            _putenv_s("SMW_EXCOOP_SOLO", "1");   // one-shot flag read by the game
#else
            setenv("SMW_EXCOOP_SOLO", "1", 1);
#endif
            request_mod_commit_launch(m);
        } else {
            std::snprintf(m->netplay_status, sizeof(m->netplay_status), "Select your copy of the game first.");
        }
    }
'''
g = g.replace(b, b + solo, 1)
# the "Signed in as" line sat at +190: push it under the solo card
c = "    ImGui::SetCursorScreenPos(ImVec2(row.x, row.y + px(190)));\n    if (offered && acct == RECOMP_LAUNCHER_ACCOUNT_SIGNED_IN) {"
if g.count(c) == 1:
    g = g.replace(c, "    ImGui::SetCursorScreenPos(ImVec2(row.x, row.y + px(370)));\n    if (offered && acct == RECOMP_LAUNCHER_ACCOUNT_SIGNED_IN) {", 1)
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_fixedserver: applied.")
