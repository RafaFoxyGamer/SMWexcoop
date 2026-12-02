#!/usr/bin/env python3
"""SMW_PC_PORT: adjust the vendored recomp-ui launcher.

Usage:  python tools/apply_launcher_patch.py <path-to-recomp-ui> [--check]

Two changes, both applied in place and idempotent (a marker comment makes a
second run a no-op):

 1. launcher_binds.c: the generic (SNES) controller store called
    recompui_keybinds_init(NULL), which ignored the keybinds path the host
    passes in GameInfo.keybinds_path. The launcher therefore read and wrote
    keybinds.ini beside the executable while the game read the user-data copy,
    so remaps never reached the game. It now honours the host's path.
 2. A "MOUSE (PLAYER 1)" panel on the controller page: an enable checkbox plus
    one dropdown per mouse button (left / right click -> SNES button). The
    choice is written to config.ini [General] (MouseEnabled/MouseLeft/
    MouseRight), which the game re-reads after the launcher closes. The panel
    only shows when the host sets g_launcher_mouse_supported = 1.

Each edit is anchored on exact upstream text. If an anchor is missing (a
different recomp-ui version), nothing is written and the script exits with 2.
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT"

# --------------------------------------------------------------------------
# C code appended to launcher_binds.c
# --------------------------------------------------------------------------
MOUSE_C = r'''

/* ---- SMW_PC_PORT: mouse-button mapping, stored in config.ini [General] ----
 * Keys: MouseEnabled (0/1), MouseLeft, MouseRight. The values are SNES button
 * names (B Y A X L R Start Select Up Down Left Right None). Only these keys
 * are touched; every other line of the file is preserved byte for byte. */
int g_launcher_mouse_supported = 0;

static char* smw_ini_read_all(const char* path, size_t* out_len) {
    FILE* f = fopen(path, "rb");
    if (!f) return NULL;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 0, SEEK_SET);
    if (sz < 0) { fclose(f); return NULL; }
    char* buf = (char*)malloc((size_t)sz + 1);
    if (!buf) { fclose(f); return NULL; }
    size_t got = sz > 0 ? fread(buf, 1, (size_t)sz, f) : 0;
    fclose(f);
    buf[got] = '\0';
    if (out_len) *out_len = got;
    return buf;
}

/* Does the text at s (up to n bytes) start with `key`, then optional blanks,
 * then '='?  Case-insensitive.  On success *val points after the '='. */
static int smw_ini_key_at(const char* s, size_t n, const char* key, const char** val) {
    size_t k = strlen(key), i = 0;
    if (n < k) return 0;
    for (; i < k; ++i)
        if (tolower((unsigned char)s[i]) != tolower((unsigned char)key[i])) return 0;
    while (i < n && (s[i] == ' ' || s[i] == '\t')) ++i;
    if (i >= n || s[i] != '=') return 0;
    if (val) *val = s + i + 1;
    return 1;
}

/* Value of `key` inside [General], trimmed, comments cut. 1 when found. */
static int smw_ini_get(const char* data, const char* key, char* out, size_t cap) {
    int in_general = 0;
    const char* p = data;
    while (*p) {
        const char* le = p;
        while (*le && *le != '\n') ++le;
        const char* ce = le;
        if (ce > p && ce[-1] == '\r') --ce;
        const char* s = p;
        while (s < ce && (*s == ' ' || *s == '\t')) ++s;
        if (s < ce && *s == '[') {
            in_general = (size_t)(ce - s) >= 9 && smw_strnicmp(s, "[General]", 9) == 0;
        } else if (in_general && s < ce) {
            const char* v = NULL;
            if (smw_ini_key_at(s, (size_t)(ce - s), key, &v)) {
                while (v < ce && (*v == ' ' || *v == '\t')) ++v;
                size_t n = 0;
                while (v + n < ce && v[n] != '#' && v[n] != ';') ++n;
                while (n > 0 && (v[n - 1] == ' ' || v[n - 1] == '\t')) --n;
                if (n >= cap) n = cap - 1;
                memcpy(out, v, n);
                out[n] = '\0';
                return 1;
            }
        }
        p = *le ? le + 1 : le;
    }
    return 0;
}

/* Set `key = value` in [General], creating the section/key when missing. */
static int smw_ini_set(const char* path, const char* key, const char* value) {
    size_t len = 0;
    char* data = smw_ini_read_all(path, &len);
    if (!data) { data = (char*)malloc(1); if (!data) return 0; data[0] = '\0'; len = 0; }
    const char* eol = strstr(data, "\r\n") ? "\r\n" : "\n";

    size_t found_s = (size_t)-1, found_e = 0, gen_end = (size_t)-1;
    int in_general = 0, gen_seen = 0;
    size_t pos = 0;
    while (pos < len) {
        size_t le = pos;
        while (le < len && data[le] != '\n') ++le;
        size_t next = le < len ? le + 1 : le;
        size_t ce = le;
        if (ce > pos && data[ce - 1] == '\r') --ce;
        size_t s = pos;
        while (s < ce && (data[s] == ' ' || data[s] == '\t')) ++s;
        if (s < ce && data[s] == '[') {
            in_general = (ce - s) >= 9 && smw_strnicmp(data + s, "[General]", 9) == 0;
            if (in_general) { gen_seen = 1; gen_end = next; }
        } else if (in_general && s < ce) {
            gen_end = next;
            if (found_s == (size_t)-1 && smw_ini_key_at(data + s, ce - s, key, NULL)) {
                found_s = pos;
                found_e = next;
            }
        }
        pos = next;
    }

    char line[160];
    snprintf(line, sizeof(line), "%s = %s%s", key, value, eol);
    size_t line_len = strlen(line), eol_len = strlen(eol);
    size_t cap = len + line_len + 64 + 16;
    char* out = (char*)malloc(cap);
    if (!out) { free(data); return 0; }
    size_t o = 0;
    if (found_s != (size_t)-1) {
        memcpy(out, data, found_s); o = found_s;
        memcpy(out + o, line, line_len); o += line_len;
        memcpy(out + o, data + found_e, len - found_e); o += len - found_e;
    } else if (gen_seen) {
        memcpy(out, data, gen_end); o = gen_end;
        if (o > 0 && out[o - 1] != '\n') { memcpy(out + o, eol, eol_len); o += eol_len; }
        memcpy(out + o, line, line_len); o += line_len;
        memcpy(out + o, data + gen_end, len - gen_end); o += len - gen_end;
    } else {
        memcpy(out, data, len); o = len;
        if (o > 0 && out[o - 1] != '\n') { memcpy(out + o, eol, eol_len); o += eol_len; }
        memcpy(out + o, "[General]", 9); o += 9;
        memcpy(out + o, eol, eol_len); o += eol_len;
        memcpy(out + o, line, line_len); o += line_len;
    }
    FILE* f = fopen(path, "wb");
    int ok = 0;
    if (f) {
        ok = fwrite(out, 1, o, f) == o;
        if (fclose(f) != 0) ok = 0;
    }
    free(out);
    free(data);
    return ok;
}

void launcher_binds_mouse_get(int* enabled, char* left, char* right, size_t cap) {
    char tmp[32];
    size_t len = 0;
    char* data = (g_launcher_config_path && g_launcher_config_path[0])
                     ? smw_ini_read_all(g_launcher_config_path, &len) : NULL;
    if (enabled) *enabled = 1;
    if (left && cap)  snprintf(left, cap, "B");
    if (right && cap) snprintf(right, cap, "Y");
    if (!data) return;
    if (enabled && smw_ini_get(data, "MouseEnabled", tmp, sizeof(tmp))) {
        *enabled = !(tmp[0] == '0' || tmp[0] == 'f' || tmp[0] == 'F' ||
                     tmp[0] == 'n' || tmp[0] == 'N' ||
                     smw_strnicmp(tmp, "off", 3) == 0);
    }
    if (left && cap && smw_ini_get(data, "MouseLeft", tmp, sizeof(tmp)) && tmp[0])
        snprintf(left, cap, "%s", tmp);
    if (right && cap && smw_ini_get(data, "MouseRight", tmp, sizeof(tmp)) && tmp[0])
        snprintf(right, cap, "%s", tmp);
    free(data);
}

int launcher_binds_mouse_set(int enabled, const char* left, const char* right) {
    if (!g_launcher_config_path || !g_launcher_config_path[0]) return 0;
    return smw_ini_set(g_launcher_config_path, "MouseEnabled", enabled ? "1" : "0") &&
           smw_ini_set(g_launcher_config_path, "MouseLeft", left && left[0] ? left : "None") &&
           smw_ini_set(g_launcher_config_path, "MouseRight", right && right[0] ? right : "None");
}
'''

# portable case-insensitive compare, defined before use
MOUSE_C_PRE = r'''
/* SMW_PC_PORT: portable strnicmp (MSVC and POSIX name it differently). */
static int smw_strnicmp(const char* a, const char* b, size_t n) {
    for (size_t i = 0; i < n; ++i) {
        int ca = tolower((unsigned char)a[i]), cb = tolower((unsigned char)b[i]);
        if (ca != cb) return ca < cb ? -1 : 1;
        if (!ca) return 0;
    }
    return 0;
}
'''

HEADER_DECL = '''extern const char* g_launcher_keybinds_path;
/* SMW_PC_PORT: host opt-in for the "Mouse" panel + its config.ini accessors. */
extern int g_launcher_mouse_supported;
void launcher_binds_mouse_get(int* enabled, char* left, char* right, size_t cap);
int  launcher_binds_mouse_set(int enabled, const char* left, const char* right);'''

# --------------------------------------------------------------------------
# ImGui panel inserted into the controller page
# --------------------------------------------------------------------------
PANEL = r'''    /* SMW_PC_PORT: mouse buttons -> SNES buttons. Stored in config.ini
     * [General]; the game re-reads them when the launcher closes. */
    if (g_launcher_mouse_supported) {
        static const char* const kTargets[] = {
            "B", "Y", "A", "X", "L", "R", "Start", "Select",
            "Up", "Down", "Left", "Right", "None"};
        static const int kTargetCount = (int)(sizeof(kTargets) / sizeof(kTargets[0]));
        static bool s_loaded = false;
        static int s_enabled = 1, s_left = 0, s_right = 1;
        auto index_of = [&](const char* name, int fallback) {
            for (int i = 0; i < kTargetCount; ++i)
                if (!strcasecmp_smw(name, kTargets[i])) return i;
            return fallback;
        };
        if (!s_loaded) {
            char l[32], r[32];
            launcher_binds_mouse_get(&s_enabled, l, r, sizeof(l));
            s_left = index_of(l, 0);
            s_right = index_of(r, 1);
            s_loaded = true;
        }
        if (begin_panel("cfg_mouse_buttons", 0)) {
            ImGui::PushStyleColor(ImGuiCol_Text, col(th.accent));
            ImGui::TextUnformatted("MOUSE (PLAYER 1)");
            ImGui::PopStyleColor(); ImGui::Spacing();
            ImGui::TextColored(col(th.text_muted),
                "Pick which SNES button each mouse click presses while the game window is focused.");
            ImGui::Dummy(ImVec2(0, px(4)));
            bool changed = false;
            bool en = s_enabled != 0;
            if (ImGui::Checkbox("Use the mouse buttons", &en)) { s_enabled = en ? 1 : 0; changed = true; }
            ImGui::BeginDisabled(!en);
            const char* labels[2] = {"Left click ", "Right click"};
            int* targets[2] = {&s_left, &s_right};
            for (int b = 0; b < 2; ++b) {
                ImGui::PushID(b);
                ImGui::AlignTextToFramePadding();
                ImGui::TextColored(col(th.text_muted), "%s", labels[b]);
                ImGui::SameLine();
                ImGui::SetNextItemWidth(px(140));
                if (ImGui::BeginCombo("##mouse_target", kTargets[*targets[b]])) {
                    for (int i = 0; i < kTargetCount; ++i) {
                        const bool sel = (*targets[b] == i);
                        if (ImGui::Selectable(kTargets[i], sel)) { *targets[b] = i; changed = true; }
                        if (sel) ImGui::SetItemDefaultFocus();
                    }
                    ImGui::EndCombo();
                }
                ImGui::PopID();
            }
            if (ImGui::Button("Reset mouse buttons")) {
                s_enabled = 1; s_left = 0; s_right = 1; changed = true;
            }
            ImGui::EndDisabled();
            if (changed)
                launcher_binds_mouse_set(s_enabled, kTargets[s_left], kTargets[s_right]);
        } end_panel();
    }

'''
PANEL_PRE = r'''
/* SMW_PC_PORT: portable case-insensitive compare for the Mouse panel. */
static int strcasecmp_smw(const char* a, const char* b) {
    for (;; ++a, ++b) {
        int ca = std::tolower((unsigned char)*a), cb = std::tolower((unsigned char)*b);
        if (ca != cb) return ca < cb ? -1 : 1;
        if (!ca) return 0;
    }
}
'''


def read(p):
    return p.read_bytes().decode("utf-8")


def write(p, s):
    p.write_bytes(s.encode("utf-8"))


def sub_once(text, pattern, repl_fn, what, flags=0):
    ms = list(re.finditer(pattern, text, flags))
    if len(ms) != 1:
        raise SystemExit(
            "apply_launcher_patch: anchor for '%s' matched %d times (expected 1). "
            "This recomp-ui version differs from the one this patch was written for."
            % (what, len(ms)))
    m = ms[0]
    return text[:m.start()] + repl_fn(m) + text[m.end():]


def eol_of(text):
    return "\r\n" if text.count("\r\n") > text.count("\n") / 2 else "\n"


def fix_eol(snippet, text):
    return snippet.replace("\r\n", "\n").replace("\n", eol_of(text))


def patch(root, check_only=False):
    binds_c = root / "src/common/launcher_binds.c"
    binds_h = root / "src/common/launcher_binds.h"
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    for f in (binds_c, binds_h, imgui):
        if not f.is_file():
            raise SystemExit("apply_launcher_patch: missing file: %s" % f)

    c, h, g = read(binds_c), read(binds_h), read(imgui)
    if MARK in c and MARK in h and MARK in g:
        print("apply_launcher_patch: already applied.")
        return 0
    if MARK in c or MARK in h or MARK in g:
        raise SystemExit("apply_launcher_patch: partially applied; restore recomp-ui and retry.")

    # 1) keybinds path fix + mouse accessors (launcher_binds.c)
    c = sub_once(
        c, r"recompui_keybinds_init\(NULL\);[^\n]*",
        lambda m: fix_eol(
            "/* SMW_PC_PORT: honour the host's keybinds path (user-data folder), not the exe folder. */\n"
            "        recompui_keybinds_init((keybinds_path_in && keybinds_path_in[0]) ? keybinds_path_in : NULL);",
            c),
        "recompui_keybinds_init(NULL)")
    c = c.rstrip("\r\n") + fix_eol(MOUSE_C, c)
    # the case-insensitive helper must exist before first use: right after the includes
    c = sub_once(
        c, r"#include <string\.h>[^\n]*\n",
        lambda m: m.group(0) + fix_eol(MOUSE_C_PRE, c),
        "#include <string.h>")

    # 2) header
    h = sub_once(h, re.escape("extern const char* g_launcher_keybinds_path;"),
                 lambda m: fix_eol(HEADER_DECL, h), "g_launcher_keybinds_path decl")
    if "<stddef.h>" not in h:
        h = sub_once(h, r"#include \"launcher_model\.h\"[^\n]*\n",
                     lambda m: m.group(0) + "#include <stddef.h>" + eol_of(h), "launcher_model.h include")

    # 3) ImGui panel, just before the "Named host actions" block
    g = sub_once(
        g,
        r"[ \t]*/\* Named host actions stand on their own; see the note in\s*\n\s*\* draw_assist_binding_editor\. \*/",
        lambda m: fix_eol(PANEL, g) + m.group(0),
        "Named host actions block")
    g = sub_once(
        g, r"\nvoid draw_hotkeys_controls\(LauncherModel\* m, const LauncherTheme& th\) \{",
        lambda m: fix_eol(PANEL_PRE, g) + m.group(0),
        "draw_hotkeys_controls")
    if "#include <cctype>" not in g:
        g = sub_once(g, r"#include \"launcher_binds\.h\"[^\n]*\n",
                     lambda m: m.group(0) + "#include <cctype>" + eol_of(g), "launcher_binds.h include")

    if check_only:
        print("apply_launcher_patch: all anchors found (no files written).")
        return 0
    write(binds_c, c)
    write(binds_h, h)
    write(imgui, g)
    print("apply_launcher_patch: applied (keybinds path fix + Mouse panel).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
