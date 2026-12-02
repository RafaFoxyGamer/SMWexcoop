#!/usr/bin/env python3
"""SMW EXCOOP: Max Players = 1 creates NO lobby: Host launches the game directly as a local solo game
(the lobby server needs 2 seats). Idempotent (SMW_EXCOOP_SOLO2). Run AFTER apply_launcher_solo.py."""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_SOLO2"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_solo2: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
def rep(a, b):
    global g
    assert g.count(a) == 1, a[:70]
    g = g.replace(a, b, 1)
rep('static int np_clamp_host_max_players(LauncherModel* m) {', 'static void request_mod_commit_launch(LauncherModel* m);   // ' + MARK + '\nstatic int np_clamp_host_max_players(LauncherModel* m) {')
rep('                    const int rc = np->create(np->ctx, lobby, endpoint,\n                                              m->netplay_host_password, &m->s,\n                                              m->netplay_lan_only ? 1 : 0,\n                                              max_slots);',
    '''                    if (max_slots <= 1) {   // SMW_EXCOOP_SOLO2: solo = straight into the game, no lobby
                        if (launcher_model_can_launch(m) && launcher_model_prepare_rom_patch(m)) {
                            host_create_status[0] = '\\0';
                            m->netplay_host_modal_open = false;
                            ImGui::CloseCurrentPopup();
                            request_mod_commit_launch(m);
                        } else {
                            std::snprintf(host_create_status, sizeof(host_create_status),
                                          "Select your copy of the game first.");
                        }
                    } else {
                    const int rc = np->create(np->ctx, lobby, endpoint,
                                              m->netplay_host_password, &m->s,
                                              m->netplay_lan_only ? 1 : 0,
                                              max_slots);''')
rep('                        ImGui::CloseCurrentPopup();\n                    }\n                }\n            }\n            } /* else disc ok */',
    '                        ImGui::CloseCurrentPopup();\n                    }\n                    }   // SMW_EXCOOP_SOLO2\n                }\n            }\n            } /* else disc ok */')
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_solo2: applied.")
