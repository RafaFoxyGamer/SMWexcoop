#!/usr/bin/env python3
"""SMW EXCOOP base: "Chat" tab in the recomp-ui launcher (direct host/join text chat).

Usage:  python tools/apply_launcher_chat.py <path-to-recomp-ui> [--check]

Run AFTER tools/apply_launcher_player.py. Idempotent (marker SMW_PC_PORT_CHAT).
Adds src/common/smw_chat.c/.h (tools/smw_launcher_assets/), registers it in
recomp_ui.cmake, a LNG_VIEW_CHAT view and a "Chat" button beside "Player".
The chat only runs while the launcher is open.
"""
import re
import shutil
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_CHAT"
HERE = Path(__file__).resolve().parent

PAGE = r'''// SMW_PC_PORT_CHAT: simple direct chat (host a room / join a room).
void draw_chat_page(LauncherModel* m, const LauncherTheme& th) {
    (void)m;
    static bool s_loaded = false;
    static char s_name[17];
    static char s_host[64] = "127.0.0.1";
    static int  s_port = 7777;
    static char s_input[SMW_CHAT_TEXT_MAX];
    static int  s_seen = 0;
    static char s_ip[64];
    static bool s_ip_tried = false;
    if (!s_loaded || (ImGui::GetFrameCount() % 30) == 0) {
        launcher_player_load(s_name, sizeof(s_name));
        if (!s_name[0]) std::snprintf(s_name, sizeof(s_name), "Player 1");
        s_loaded = true;
    }
    if (!s_ip_tried) { s_ip_tried = true; if (!smw_chat_local_ip(s_ip, (int)sizeof(s_ip))) s_ip[0] = '\0'; }
    const int mode = smw_chat_mode();
    if (begin_panel("cfg_chat", 0)) {
        eyebrow("CHAT");
        ImGui::TextColored(col(th.text), "You are: %s", s_name);
        ImGui::SameLine();
        ImGui::TextColored(col(th.text_muted), "(change it in the Player tab)");
        if (mode == SMW_CHAT_OFF) {
            ImGui::TextColored(col(th.text_muted),
                "One player hosts a room and the others join it. Same network: share the address below.");
            ImGui::TextColored(col(th.text_muted),
                "Over the internet the host needs to open the port. Messages are not encrypted.");
            ImGui::Dummy(ImVec2(0, px(4)));
            ImGui::AlignTextToFramePadding();
            ImGui::TextColored(col(th.text), "Host");
            ImGui::SameLine(px(80));
            ImGui::SetNextItemWidth(px(110));
            ImGui::InputInt("##smw_chat_hport", &s_port, 0, 0);
            ImGui::SameLine();
            if (ImGui::Button("Host a room", ImVec2(px(140), 0))) smw_chat_host(s_port);
            if (s_ip[0]) {
                ImGui::SameLine();
                ImGui::TextColored(col(th.text_muted), "Your address on this network: %s:%d", s_ip, s_port);
            }
            ImGui::AlignTextToFramePadding();
            ImGui::TextColored(col(th.text), "Join");
            ImGui::SameLine(px(80));
            ImGui::SetNextItemWidth(px(220));
            ImGui::InputTextWithHint("##smw_chat_jhost", "address (e.g. 192.168.0.10)", s_host, sizeof(s_host));
            ImGui::SameLine();
            ImGui::SetNextItemWidth(px(110));
            ImGui::InputInt("##smw_chat_jport", &s_port, 0, 0);
            ImGui::SameLine();
            if (ImGui::Button("Join", ImVec2(px(140), 0))) smw_chat_join(s_host, s_port);
        } else {
            ImGui::TextColored(col(th.text), "%s", smw_chat_status());
            if (mode == SMW_CHAT_HOSTING)
                ImGui::TextColored(col(th.text_muted), "Players connected: %d", smw_chat_peers());
            if (ImGui::Button("Disconnect", ImVec2(px(140), 0))) smw_chat_stop();
        }
        if (mode == SMW_CHAT_OFF && smw_chat_status()[0] && std::strcmp(smw_chat_status(), "Not connected.") != 0)
            ImGui::TextColored(col(th.text), "%s", smw_chat_status());
        ImGui::Dummy(ImVec2(0, px(4)));
        const float log_h = std::max(px(120.0f), px(220.0f));
        if (ImGui::BeginChild("##smw_chatlog", ImVec2(0, log_h), true)) {
            ImGui::PushTextWrapPos(0.0f);
            const int n = smw_chat_line_count();
            for (int i = 0; i < n; ++i) {
                const SmwChatLine* l = smw_chat_line(i);
                if (!l) continue;
                if (l->kind == SMW_CHAT_LINE_SYSTEM)
                    ImGui::TextColored(col(th.text_muted), "%s", l->text);
                else
                    ImGui::TextColored(col(th.text), "%s: %s", l->name, l->text);
            }
            ImGui::PopTextWrapPos();
            if (n != s_seen) { ImGui::SetScrollHereY(1.0f); s_seen = n; }
        }
        ImGui::EndChild();
        const bool live = (mode == SMW_CHAT_HOSTING || mode == SMW_CHAT_CONNECTED);
        ImGui::BeginDisabled(!live);
        ImGui::SetNextItemWidth(ImGui::GetContentRegionAvail().x - px(100));
        const bool enter = ImGui::InputTextWithHint("##smw_chat_in", "Type a message and press Enter",
                                                    s_input, sizeof(s_input), ImGuiInputTextFlags_EnterReturnsTrue);
        ImGui::SameLine();
        const bool send = ImGui::Button("Send", ImVec2(px(90), 0));
        if ((enter || send) && s_input[0]) {
            if (smw_chat_send(s_name, s_input)) s_input[0] = '\0';
            ImGui::SetKeyboardFocusHere(-1);
        }
        ImGui::EndDisabled();
    }
    end_panel();
}

'''

NAV_BUTTON = '''            if (g_launcher_character_supported) {
                ImGui::SameLine(0, gap);
                if (ImGui::Button(ui_text("Chat"), ImVec2(w, px(34))))
                    launcher_model_set_view(m, LNG_VIEW_CHAT);
            }
            /* SMW_NAV_MORE */
'''


def read(p):
    return p.read_bytes().decode("utf-8")


def write(p, s):
    p.write_bytes(s.encode("utf-8"))


def eol_of(t):
    return "\r\n" if t.count("\r\n") > t.count("\n") / 2 else "\n"


def fx(snippet, text):
    return snippet.replace("\r\n", "\n").replace("\n", eol_of(text))


def sub_once(text, pattern, repl_fn, what, flags=0):
    ms = list(re.finditer(pattern, text, flags))
    if len(ms) != 1:
        raise SystemExit(
            "apply_launcher_chat: anchor for '%s' matched %d times (expected 1). "
            "This recomp-ui version differs from the one this patch was written for." % (what, len(ms)))
    m = ms[0]
    return text[:m.start()] + repl_fn(m) + text[m.end():]


def patch(root, check_only=False):
    model_h = root / "src/common/launcher_model.h"
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    cmake = root / "recomp_ui.cmake"
    for f in (model_h, imgui, cmake, HERE / "smw_launcher_assets/smw_chat.c", HERE / "smw_launcher_assets/smw_chat.h"):
        if not f.is_file():
            raise SystemExit("apply_launcher_chat: missing file: %s" % f)
    mh, g, c = read(model_h), read(imgui), read(cmake)
    if MARK in mh and MARK in c:
        print("apply_launcher_chat: already applied.")
        return 0
    if MARK in mh or MARK in g or MARK in c:
        raise SystemExit("apply_launcher_chat: partially applied; restore recomp-ui and retry.")
    if "LNG_VIEW_PLAYER" not in mh:
        raise SystemExit("apply_launcher_chat: run tools/apply_launcher_player.py first.")

    mh = sub_once(mh, r"([ \t]*)LNG_VIEW_PLAYER,[^\n]*\n",
                  lambda m: m.group(0) + m.group(1) + "LNG_VIEW_CHAT,   /* " + MARK + " */" + eol_of(mh),
                  "LNG_VIEW_PLAYER")
    c = sub_once(c, r"([ \t]*)\$\{RUI_SRC\}/common/launcher_udp_port\.c[^\n]*\n",
                 lambda m: m.group(0) + m.group(1) + "${RUI_SRC}/common/smw_chat.c  # " + MARK + eol_of(c),
                 "launcher_udp_port.c source")
    g = sub_once(g, r"#include \"launcher_udp_port\.h\"[^\n]*\n",
                 lambda m: m.group(0) + "#include \"smw_chat.h\"  // " + MARK + eol_of(g), "udp_port include")
    g = sub_once(g, r"static bool enabled_camera_controls\(const LauncherModel\* m\) \{",
                 lambda m: fx(PAGE, g) + m.group(0), "enabled_camera_controls")
    g = sub_once(g, r"\(g_launcher_character_supported \? 1 : 0\)",
                 lambda m: "(g_launcher_character_supported ? 2 : 0)", "nav count")
    g = sub_once(
        g, r"(launcher_model_set_view\(m, LNG_VIEW_PLAYER\);\r?\n            \}\r?\n)",
        lambda m: m.group(1) + fx(NAV_BUTTON, g), "Player nav button")
    g = sub_once(g, r"(        case LNG_VIEW_PLAYER:     draw_player_page\(m, th\);          break;\r?\n)",
                 lambda m: m.group(1) + "        case LNG_VIEW_CHAT:       draw_chat_page(m, th);            break;" + eol_of(g),
                 "view switch")
    g = sub_once(g, r"    \{   // right-aligned top-level navigation\r?\n",
                 lambda m: "    smw_chat_poll();  // " + MARK + eol_of(g) + m.group(0), "nav block")

    if check_only:
        print("apply_launcher_chat: all anchors found (no files written).")
        return 0
    write(model_h, mh)
    write(imgui, g)
    write(cmake, c)
    shutil.copyfile(HERE / "smw_launcher_assets/smw_chat.c", root / "src/common/smw_chat.c")
    shutil.copyfile(HERE / "smw_launcher_assets/smw_chat.h", root / "src/common/smw_chat.h")
    print("apply_launcher_chat: applied (Chat tab).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
