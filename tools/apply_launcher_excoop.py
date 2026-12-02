#!/usr/bin/env python3
"""SMW EXCOOP base: "Remade Multiplayer" option in Settings.

Usage:  python tools/apply_launcher_excoop.py <path-to-recomp-ui> [--check]
Run AFTER apply_launcher_trim.py. Idempotent (marker SMW_PC_PORT_EXCOOP).

Settings page gets a MULTIPLAYER card with one checkbox: Remade Multiplayer.
ON  = simultaneous co-op (both players at once, 2 Player forced).
OFF = the standard SMW rules (alternating players).
Stored in excoop.ini (RemadeMultiplayer = 1|0) beside config.ini; the game reads it.
"""
import re
import sys
from pathlib import Path

MARK = "SMW_PC_PORT_EXCOOP"

BINDS_C = r'''

/* ---- SMW_PC_PORT_EXCOOP: excoop.ini (RemadeMultiplayer), beside config.ini ---- */
int launcher_excoop_load(void) {
    char path[1024];
    int on = 1;
    if (!smw_ini_path2("excoop.ini", path, sizeof(path))) return on;
    FILE* f = fopen(path, "rb");
    if (!f) return on;
    char line[128];
    while (fgets(line, sizeof(line), f)) {
        if (smw_strnicmp(line, "RemadeMultiplayer", 17) != 0) continue;
        char* eq = strchr(line, '=');
        if (eq) on = atoi(eq + 1) != 0;
    }
    fclose(f);
    return on;
}

int launcher_excoop_save(int on) {
    char path[1024];
    if (!smw_ini_path2("excoop.ini", path, sizeof(path))) return 0;
    FILE* f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP - options. Edited by the launcher.\r\nRemadeMultiplayer = %d\r\n", on ? 1 : 0);
    return fclose(f) == 0;
}
'''

HEADER_DECL = '''/* SMW_PC_PORT_EXCOOP */
int launcher_excoop_load(void);
int launcher_excoop_save(int on);
'''

PANEL = r'''// SMW_PC_PORT_EXCOOP: Remade Multiplayer option (Settings page).
static void draw_excoop_panel(LauncherModel* m, const LauncherTheme& th) {
    (void)m;
    static bool s_loaded = false;
    static bool s_on = true;
    if (!s_loaded) { s_on = launcher_excoop_load() != 0; s_loaded = true; }
    if (begin_panel("excoop_multiplayer")) {
        eyebrow("MULTIPLAYER");
        if (ImGui::Checkbox("Remade Multiplayer", &s_on)) launcher_excoop_save(s_on ? 1 : 0);
        ImGui::TextColored(col(th.text_muted),
            s_on ? "ON: both players play at the same time on the same screen (2 Player is forced)."
                 : "OFF: standard Super Mario World rules (players take turns).");
    }
    end_panel();
}

'''


def read(p): return p.read_bytes().decode("utf-8")
def write(p, s): p.write_bytes(s.encode("utf-8"))
def eol_of(t): return "\r\n" if t.count("\r\n") > t.count("\n") / 2 else "\n"
def fx(s, text): return s.replace("\r\n", "\n").replace("\n", eol_of(text))


def patch(root, check_only=False):
    binds_c = root / "src/common/launcher_binds.c"
    binds_h = root / "src/common/launcher_binds.h"
    imgui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    for f in (binds_c, binds_h, imgui):
        if not f.is_file():
            raise SystemExit("apply_launcher_excoop: missing file: %s" % f)
    c, h, g = read(binds_c), read(binds_h), read(imgui)
    if MARK in c and MARK in h:
        print("apply_launcher_excoop: already applied.")
        return 0
    if any(MARK in x for x in (c, h, g)):
        raise SystemExit("apply_launcher_excoop: partially applied; restore recomp-ui and retry.")
    if "smw_ini_path2" not in c:
        raise SystemExit("apply_launcher_excoop: run tools/apply_launcher_palette3.py first.")
    pat = r"(void draw_settings\(LauncherModel\* m, const LauncherTheme& th\) \{\r?\n)"
    ms = list(re.finditer(pat, g))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_excoop: draw_settings matched %d times (expected 1)." % len(ms))
    nl = eol_of(g)
    g = g[:ms[0].start()] + fx(PANEL, g) + ms[0].group(1) + "    draw_excoop_panel(m, th);  // " + MARK + nl + g[ms[0].end():]
    ms = list(re.finditer(r"void launcher_palette_ref_load\(int ref\[15\]\);\r?\n", h))
    if len(ms) != 1:
        raise SystemExit("apply_launcher_excoop: header anchor not found.")
    h = h[:ms[0].end()] + fx(HEADER_DECL, h) + h[ms[0].end():]
    c = c.rstrip("\r\n") + fx(BINDS_C, c)
    if check_only:
        print("apply_launcher_excoop: all anchors found (no files written).")
        return 0
    write(binds_c, c); write(binds_h, h); write(imgui, g)
    print("apply_launcher_excoop: applied (Remade Multiplayer option).")
    return 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    sys.exit(patch(Path(args[0]), "--check" in sys.argv))
