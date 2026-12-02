#!/usr/bin/env python3
"""SMW EXCOOP base: bring the palette panel back (Palette button next to Settings).

Usage:  python tools/apply_launcher_repalette.py <path-to-recomp-ui>
Run AFTER apply_launcher_trim.py / apply_launcher_noexcoop.py. Idempotent (marker SMW_PC_PORT_REPALETTE).
 * undoes the NOPALETTE early return in draw_character_panel
 * adds a "Palette" button (opens the Player page, which holds the palette card)
 * labels: Player 1 = you / netplay, Player 2 = Local 2 Controller
"""
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_REPALETTE"


def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_repalette: missing file: %s" % f)
    raw = f.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")

    def rep(old, new, must=True):
        nonlocal g
        if new in g and old != new:   # this step is already in (the script may grow between releases)
            return
        n = g.count(old)
        if n != 1:
            if must:
                raise SystemExit("apply_launcher_repalette: anchor matched %d times: %r" % (n, old[:70]))
            return
        g = g.replace(old, new)

    if "SMW_PC_PORT_NOPALETTE" in g:
        rep("    (void)m; (void)th;\n    if (true) return;  // SMW_PC_PORT_NOPALETTE: custom palettes removed for now\n",
            "    // " + MARK + ": palette panel is back\n", must=False)
    # later scripts (menu) widen this count to "1 + 1 + 1 + ..."; an already-widened tree must not fail here
    if "const int count = 1 + 1 +" not in g:
        rep("const int count = 1 + 0 + (m->mods ? 1 : 0) +", "const int count = 1 + 1 + (m->mods ? 1 : 0) +")
    rep("                launcher_model_set_view(m, LNG_VIEW_SETTINGS);\n            /* SMW_NAV_MORE */\n",
        "                launcher_model_set_view(m, LNG_VIEW_SETTINGS);\n            /* SMW_NAV_MORE */\n"
        "            ImGui::SameLine(0, gap);  // " + MARK + "\n"
        "            if (ImGui::Button(ui_text(\"Player\"), ImVec2(w, px(34))))\n"
        "                launcher_model_set_view(m, LNG_VIEW_PLAYER);\n")
    rep('ImGui::RadioButton("Player 1", &s_pl, 0);',
        'ImGui::RadioButton("Player 1 (you / netplay)", &s_pl, 0);', must=False)
    rep('ImGui::RadioButton("Player 2 (local 2 controller / LAN guest)", &s_pl, 1);',
        'ImGui::RadioButton("Player 2 (Local 2 Controller)", &s_pl, 1);', must=False)
    rep('"Multiplayer is not available yet. The name is only saved for later."',
        '"Your netplay name is also set in Netplay. Colors are in the PALETTE card below."', must=False)
    # NETPLAY (red button) instead of PLAY on the Palette page too
    rep("""        (m->view == LNG_VIEW_DASHBOARD || m->view == LNG_VIEW_SETTINGS ||
         m->view == LNG_VIEW_CONTROLLER)) {
        ImGui::SetCursorScreenPos(ImVec2(play_x, cta_y));  // SMW_PC_PORT_ONLINECMD""",
        """        (m->view == LNG_VIEW_DASHBOARD || m->view == LNG_VIEW_SETTINGS ||
         m->view == LNG_VIEW_CONTROLLER || m->view == LNG_VIEW_PLAYER)) {
        ImGui::SetCursorScreenPos(ImVec2(play_x, cta_y));  // SMW_PC_PORT_ONLINECMD""", must=False)
    rep("""        (m->view == LNG_VIEW_DASHBOARD || m->view == LNG_VIEW_SETTINGS ||
         m->view == LNG_VIEW_CONTROLLER)) return;  // SMW_PC_PORT_TRIM""",
        """        (m->view == LNG_VIEW_DASHBOARD || m->view == LNG_VIEW_SETTINGS ||
         m->view == LNG_VIEW_CONTROLLER || m->view == LNG_VIEW_PLAYER)) return;  // SMW_PC_PORT_TRIM""", must=False)
    if crlf:
        g = g.replace("\n", "\r\n")
    f.write_bytes(g.encode("utf-8"))
    print("apply_launcher_repalette: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
