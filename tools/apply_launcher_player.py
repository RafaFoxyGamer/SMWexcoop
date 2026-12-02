#!/usr/bin/env python3
"""SMW EXCOOP base: "Player" tab in the recomp-ui launcher.

Usage:  python tools/apply_launcher_player.py <path-to-recomp-ui> [--check]

Run AFTER tools/apply_launcher_character.py. Idempotent (marker SMW_PC_PORT_PLAYER).

 * New launcher view LNG_VIEW_PLAYER with a "Player" button beside "Settings"
   on the main screen (only when the host sets g_launcher_character_supported).
 * The Player page holds: PLAYER (name, saved in player.ini beside config.ini;
   no multiplayer yet, so the name is only stored) and the existing CHARACTER
   card (Mario/Luigi + palette colors), which moves here from the Settings page.
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_PLAYER"

BINDS_C = r'''

/* ---- SMW_PC_PORT_PLAYER: player.ini (PlayerName), beside config.ini ---------- */
static int smw_player_path(char* out, size_t cap) {
    if (!g_launcher_config_path || !g_launcher_config_path[0]) return 0;
    size_t n = strlen(g_launcher_config_path), cut = n;
    while (cut > 0 && g_launcher_config_path[cut - 1] != '/' && g_launcher_config_path[cut - 1] != '\\') --cut;
    static const char kName[] = "player.ini";
    if (cut + sizeof(kName) > cap) return 0;
    memcpy(out, g_launcher_config_path, cut);
    memcpy(out + cut, kName, sizeof(kName));
    return 1;
}

void launcher_player_load(char* name, size_t cap) {
    char path[1024];
    if (!name || cap == 0) return;
    name[0] = '\0';
    if (!smw_player_path(path, sizeof(path))) return;
    FILE* f = fopen(path, "rb");
    if (!f) return;
    char line[256];
    while (fgets(line, sizeof(line), f)) {
        if (line[0] == ';' || line[0] == '#') continue;
        char* eq = strchr(line, '=');
        if (!eq) continue;
        *eq = '\0';
        char* k = line; char* v = eq + 1;
        while (*k == ' ' || *k == '\t') ++k;
        char* e = k + strlen(k);
        while (e > k && (e[-1] == ' ' || e[-1] == '\t')) *--e = '\0';
        if (smw_strnicmp(k, "PlayerName", 11) != 0) continue;
        while (*v == ' ' || *v == '\t') ++v;
        e = v + strlen(v);
        while (e > v && (e[-1] == ' ' || e[-1] == '\t' || e[-1] == '\r' || e[-1] == '\n')) *--e = '\0';
        snprintf(name, cap, "%s", v);
        break;
    }
    fclose(f);
}

int launcher_player_save(const char* name) {
    char path[1024];
    if (!smw_player_path(path, sizeof(path))) return 0;
    FILE* f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP - jogador. Editado pelo launcher.\r\nPlayerName = %s\r\n", name ? name : "");
    return fclose(f) == 0;
}
'''

HEADER_DECL = '''/* SMW_PC_PORT_PLAYER */
void launcher_player_load(char* name, size_t cap);
int  launcher_player_save(const char* name);
'''

PAGE = r'''// SMW_PC_PORT_PLAYER: the "Player" tab. Name (stored for later; no multiplayer
// yet) + the CHARACTER card (Mario/Luigi and palette colors).
void draw_player_page(LauncherModel* m, const LauncherTheme& th) {
    static bool s_loaded = false;
    static char s_name[17];
    if (!s_loaded) {
        launcher_player_load(s_name, sizeof(s_name));
        s_loaded = true;
    }
    if (begin_panel("cfg_player", 0)) {
        eyebrow("PLAYER");
        ImGui::AlignTextToFramePadding();
        ImGui::TextColored(col(th.text_muted), "Name");
        ImGui::SameLine();
        ImGui::SetNextItemWidth(px(260));
        if (ImGui::InputTextWithHint("##smw_player_name", "Player 1", s_name, sizeof(s_name)))
            launcher_player_save(s_name);
        ImGui::TextColored(col(th.text_muted),
            "Multiplayer is not available yet. The name is only saved for later.");
    }
    end_panel();
    ImGui::Spacing();
    draw_character_panel(m, th);
}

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
            "apply_launcher_player: anchor for '%s' matched %d times (expected 1). "
            "This recomp-ui version differs from the one this patch was written for." % (what, len(ms)))
    m = ms[0]
    return text[:m.start()] + repl_fn(m) + text[m.end():]


def patch(root, check_only=False):
    model_h = root / "src/common/launcher_model.h"
    binds_c = root / "src/common/launcher_binds.c"
    binds_h = root / "src/common/launcher_binds.h"
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    for f in (model_h, binds_c, binds_h, imgui):
        if not f.is_file():
            raise SystemExit("apply_launcher_player: missing file: %s" % f)
    mh, c, h, g = read(model_h), read(binds_c), read(binds_h), read(imgui)
    if all(MARK in x for x in (mh, c, h)):
        print("apply_launcher_player: already applied.")
        return 0
    if any(MARK in x for x in (mh, c, h, g)):
        raise SystemExit("apply_launcher_player: partially applied; restore recomp-ui and retry.")
    if "g_launcher_character_supported" not in h or "draw_character_panel" not in g:
        raise SystemExit("apply_launcher_player: run tools/apply_launcher_character.py first.")

    mh = sub_once(mh, r"([ \t]*)LNG_VIEW__COUNT,",
                  lambda m: m.group(1) + "LNG_VIEW_PLAYER,   /* " + MARK + " */" + eol_of(mh) + m.group(0),
                  "LNG_VIEW__COUNT")
    c = c.rstrip("\r\n") + fx(BINDS_C, c)
    h = sub_once(h, r"int launcher_character_save\([^\n]*\n",
                 lambda m: m.group(0) + fx(HEADER_DECL, h), "launcher_character_save decl")

    # the CHARACTER card moves from Settings to the Player page
    g = sub_once(
        g, r"    if \(g_launcher_character_supported\) draw_character_panel\(m, th\);\r?\n", lambda m: "",
        "settings character draw")
    g = sub_once(g, r"static bool enabled_camera_controls\(const LauncherModel\* m\) \{",
                 lambda m: fx(PAGE, g) + m.group(0), "enabled_camera_controls")
    # nav: count + button
    g = sub_once(g, r"const int count = 1 \+ \(m->mods \? 1 : 0\) \+",
                 lambda m: "const int count = 1 + (g_launcher_character_supported ? 1 : 0) + (m->mods ? 1 : 0) +",
                 "dashboard nav count")
    g = sub_once(
        g,
        r"(            if \(ImGui::Button\(ui_text\(\"Settings\"\), ImVec2\(w, px\(34\)\)\)\)\r?\n                launcher_model_set_view\(m, LNG_VIEW_SETTINGS\);\r?\n)",
        lambda m: m.group(1) + fx(
            "            if (g_launcher_character_supported) {\n"
            "                ImGui::SameLine(0, gap);\n"
            "                if (ImGui::Button(ui_text(\"Player\"), ImVec2(w, px(34))))\n"
            "                    launcher_model_set_view(m, LNG_VIEW_PLAYER);\n"
            "            }\n", g),
        "Settings nav button")
    g = sub_once(
        g, r"(        case LNG_VIEW_SETTINGS:   draw_settings\(m, th\);             break;\r?\n)",
        lambda m: m.group(1) + "        case LNG_VIEW_PLAYER:     draw_player_page(m, th);          break;" + eol_of(g),
        "view switch")

    if check_only:
        print("apply_launcher_player: all anchors found (no files written).")
        return 0
    write(model_h, mh)
    write(binds_c, c)
    write(binds_h, h)
    write(imgui, g)
    print("apply_launcher_player: applied (Player tab).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
