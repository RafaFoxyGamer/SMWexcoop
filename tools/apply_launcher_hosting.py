#!/usr/bin/env python3
"""SMW EXCOOP base: Host Game / Join Game tabs (visual only), "Client Mods" rename,
and removal of pause / time-control hotkeys from the launcher.

Usage:  python tools/apply_launcher_hosting.py <path-to-recomp-ui> [--check]
Run AFTER apply_launcher_chat.py. Idempotent (marker SMW_PC_PORT_HOSTING).
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_HOSTING"

PAGES = r'''// SMW_PC_PORT_HOSTING: Host Game / Join Game pages. Visual only: nothing is
// sent over the network yet; Join just launches the game.
static void smw_note(const char* t) {
    ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(1, 1, 1, 0.65f));
    ImGui::TextWrapped("%s", t);
    ImGui::PopStyleColor();
}

void draw_host_page(LauncherModel* m, const LauncherTheme& th) {
    (void)m; (void)th;
    static char s_room[33] = "My room";
    static int  s_players = 4;
    static int  s_vis = 0;               // 0 public, 1 private
    static char s_pass[33] = "";
    static int  s_port = 7777;
    static bool s_srv_mods = false;
    static bool s_friendly = true;
    static int  s_mode = 0;
    if (begin_panel("host_game")) {
        eyebrow("HOST GAME");
        smw_note("Visual only for now. When online play is added, pressing PLAY in the launcher will host this room.");
        ImGui::Dummy(ImVec2(0, px(6)));
        ImGui::SetNextItemWidth(px(260));
        ImGui::InputText("Room name", s_room, sizeof(s_room));
        ImGui::SetNextItemWidth(px(260));
        ImGui::SliderInt("Max players", &s_players, 2, 8);
        ImGui::SetNextItemWidth(px(260));
        const char* modes[] = { "Co-op", "Competitive" };
        ImGui::Combo("Game mode", &s_mode, modes, 2);
        ImGui::RadioButton("Public", &s_vis, 0); ImGui::SameLine();
        ImGui::RadioButton("Private (password)", &s_vis, 1);
        if (s_vis == 1) {
            ImGui::SetNextItemWidth(px(260));
            ImGui::InputText("Password", s_pass, sizeof(s_pass), ImGuiInputTextFlags_Password);
        }
        ImGui::SetNextItemWidth(px(260));
        ImGui::InputInt("Port", &s_port);
        ImGui::Checkbox("Friendly fire", &s_friendly);
        ImGui::Checkbox("Server-side mods", &s_srv_mods);
        if (s_srv_mods) smw_note("Server-side mods run on the host and change gameplay for everyone in the room. Players will see the list before joining.");
    }
    end_panel();
}

struct SmwRoom { const char* name; const char* host; int cur, max; bool priv; };

void draw_join_page(LauncherModel* m, const LauncherTheme& th) {
    (void)th;
    static const SmwRoom rooms[] = {
        { "Sample public room", "Player1", 2, 4, false },
        { "Sample co-op", "Player2", 1, 2, false },
        { "Sample private room", "Player3", 3, 4, true },
    };
    static int  s_sel = -1;
    static char s_pass[33] = "";
    if (begin_panel("join_game")) {
        eyebrow("JOIN GAME");
        smw_note("Visual only for now: these rooms are examples. Joining a room just starts the game.");
        ImGui::Dummy(ImVec2(0, px(6)));
        if (ImGui::Button("Refresh", ImVec2(px(90), 0))) s_sel = -1;
        ImGui::Dummy(ImVec2(0, px(4)));
        for (int i = 0; i < (int)(sizeof(rooms) / sizeof(rooms[0])); ++i) {
            const SmwRoom& r = rooms[i];
            char label[160];
            snprintf(label, sizeof(label), "%s%s   host: %s   %d/%d##room%d",
                     r.priv ? "[LOCKED] " : "", r.name, r.host, r.cur, r.max, i);
            if (ImGui::Selectable(label, s_sel == i, 0, ImVec2(0, px(26)))) {
                s_sel = i;
                if (!r.priv) m->action = LNG_ACTION_LAUNCH;
            }
        }
        if (s_sel >= 0 && rooms[s_sel].priv) {
            ImGui::Dummy(ImVec2(0, px(6)));
            ImGui::SetNextItemWidth(px(220));
            ImGui::InputText("Password", s_pass, sizeof(s_pass), ImGuiInputTextFlags_Password);
            ImGui::SameLine();
            if (ImGui::Button("Join", ImVec2(px(90), 0))) m->action = LNG_ACTION_LAUNCH;
        }
    }
    end_panel();
}

'''

NAV = '''            if (g_launcher_character_supported) {
                ImGui::SameLine(0, gap);
                if (ImGui::Button(ui_text("Host Game"), ImVec2(w, px(34))))
                    launcher_model_set_view(m, LNG_VIEW_HOST);
                ImGui::SameLine(0, gap);
                if (ImGui::Button(ui_text("Join Game"), ImVec2(w, px(34))))
                    launcher_model_set_view(m, LNG_VIEW_JOIN);
            }
            /* SMW_NAV_MORE */
'''


def read(p): return p.read_bytes().decode("utf-8")
def write(p, s): p.write_bytes(s.encode("utf-8"))
def eol_of(t): return "\r\n" if t.count("\r\n") > t.count("\n") / 2 else "\n"
def fx(s, text): return s.replace("\r\n", "\n").replace("\n", eol_of(text))


def sub_once(text, pattern, fn, what):
    ms = list(re.finditer(pattern, text))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_hosting: anchor '%s' matched %d times (expected 1)." % (what, len(ms)))
    m = ms[0]
    return text[:m.start()] + fn(m) + text[m.end():]


def patch(root, check_only=False):
    model_h = root / "src/common/launcher_model.h"
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    for f in (model_h, imgui):
        if not f.is_file():
            raise SystemExit("apply_launcher_hosting: missing file: %s" % f)
    mh, g = read(model_h), read(imgui)
    if MARK in mh:
        print("apply_launcher_hosting: already applied.")
        return 0
    if MARK in g:
        raise SystemExit("apply_launcher_hosting: partially applied; restore recomp-ui and retry.")
    if "LNG_VIEW_CHAT" not in mh or "SMW_NAV_MORE" not in g:
        raise SystemExit("apply_launcher_hosting: run tools/apply_launcher_chat.py first.")

    mh = sub_once(mh, r"([ \t]*)LNG_VIEW_CHAT,[^\n]*\n",
                  lambda m: m.group(0) + m.group(1) + "LNG_VIEW_HOST,   /* " + MARK + " */" + eol_of(mh) +
                  m.group(1) + "LNG_VIEW_JOIN," + eol_of(mh), "LNG_VIEW_CHAT")
    g = sub_once(g, r"void draw_chat_page\(LauncherModel\* m, const LauncherTheme& th\) \{",
                 lambda m: fx(PAGES, g) + m.group(0), "draw_chat_page")
    g = sub_once(g, r"\(g_launcher_character_supported \? 2 : 0\)",
                 lambda m: "(g_launcher_character_supported ? 4 : 0)", "nav count")
    g = sub_once(g, r"const float w = px\(110\.0f\);\r?\n            const float total = w \* count",
                 lambda m: "const float w = px(count > 6 ? 86.0f : 110.0f);" + eol_of(g) +
                 "            const float total = w * count", "nav width")
    g = sub_once(g, r"            /\* SMW_NAV_MORE \*/\r?\n", lambda m: fx(NAV, g), "nav more")
    g = sub_once(g, r"(        case LNG_VIEW_CHAT:       draw_chat_page\(m, th\);            break;\r?\n)",
                 lambda m: m.group(1) + "        case LNG_VIEW_HOST:       draw_host_page(m, th);            break;" + eol_of(g) +
                 "        case LNG_VIEW_JOIN:       draw_join_page(m, th);            break;" + eol_of(g), "view switch")
    g = sub_once(g, r'ImGui::Button\(ui_text\("Mods"\), ImVec2\(w, px\(34\)\)\)',
                 lambda m: 'ImGui::Button(ui_text("Client Mods"), ImVec2(w, px(34)))', "mods button")
    g = sub_once(g, r"    if \(m->has_open_launcher_hotkey\) mask \|= 1u << LNG_HK_OPEN_LAUNCHER;\r?\n",
                 lambda m: m.group(0) + "    mask &= ~((1u << LNG_HK_PAUSE) | (1u << LNG_HK_PAUSE_DIMMED) | (1u << LNG_HK_TURBO) |" + eol_of(g) +
                 "              (1u << LNG_HK_REWIND) | (1u << LNG_HK_SAVE_STATE_MENU) | (1u << LNG_HK_TURBO_TOGGLE));  // " + MARK + eol_of(g),
                 "hotkey mask")
    if check_only:
        print("apply_launcher_hosting: all anchors found (no files written).")
        return 0
    write(model_h, mh)
    write(imgui, g)
    print("apply_launcher_hosting: applied (Host/Join tabs, Client Mods, hotkeys).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
