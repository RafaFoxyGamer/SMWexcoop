#!/usr/bin/env python3
"""SMW EXCOOP: simple READY / NOT READY button for guests in the online room.

Usage:  python tools/apply_launcher_ready.py <path-to-recomp-ui>
Idempotent (marker SMW_PC_PORT_READY). The host's PLAY already waits for every guest to be ready.
LAN rooms keep the old behaviour (a connected guest counts as ready).
"""
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_READY"

OLD_WAIT = '''    } else {
        ImGui::SetCursorScreenPos(ImVec2(
            origin.x + fullw - play_w,
            cta_y + (play_h - ImGui::GetTextLineHeight()) * 0.5f));
        ImGui::TextColored(col(th.text_muted), "Waiting for the host to start…");
    }'''
NEW_WAIT = '''    } else if (!m->netplay_local_room) {
        /* ''' + MARK + ''': guest must press READY before the host can start. */
        const bool me_ready = np->local_ready ? (np->local_ready(np->ctx) != 0) : true;
        ImGui::SetCursorScreenPos(ImVec2(origin.x + fullw - play_w, cta_y));
        if (neon_cta("##lobby_ready", me_ready ? "NOT READY" : "READY",
                     ImVec2(play_w, play_h), true)) {
            if (np->set_ready) (void)np->set_ready(np->ctx, me_ready ? 0 : 1);
        }
        if (ImGui::IsItemHovered())
            ImGui::SetTooltip(me_ready ? "Click to cancel. The host cannot start until you are ready."
                                       : "Click when you are ready to play.");
    } else {
        ImGui::SetCursorScreenPos(ImVec2(
            origin.x + fullw - play_w,
            cta_y + (play_h - ImGui::GetTextLineHeight()) * 0.5f));
        ImGui::TextColored(col(th.text_muted), "Waiting for the host to start…");
    }'''

REPL = [
 ('ImGui::SetTooltip("Has not selected their copy of the game yet.");',
  'ImGui::SetTooltip("Has not pressed READY yet.");'),
 ('''        else if (occ)
            ImGui::TextColored(col(th.good), "Connected");''',
  '''        else if (occ)
            ImGui::TextColored(col(th.good), "Ready");'''),
 ('''"Waiting for every player to be ready (their copy of the "
                  "game, or this lobby's mods)"''',
  '''"Waiting for every player to press READY"'''),
]


def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_ready: missing file: %s" % f)
    raw = f.read_bytes().decode("utf-8")
    if MARK in raw:
        print("apply_launcher_ready: already applied.")
        return
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    if OLD_WAIT not in g:
        raise SystemExit("apply_launcher_ready: footer block not found (launcher changed?)")
    g = g.replace(OLD_WAIT, NEW_WAIT, 1)
    for a, b in REPL:
        if a in g:
            g = g.replace(a, b, 1)
        else:
            print("apply_launcher_ready: note: text not found, skipped: %s" % a[:50])
    if crlf:
        g = g.replace("\n", "\r\n")
    f.write_bytes(g.encode("utf-8"))
    print("apply_launcher_ready: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
