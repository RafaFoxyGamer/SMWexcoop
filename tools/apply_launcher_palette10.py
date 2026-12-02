#!/usr/bin/env python3
"""SMW EXCOOP: (1) Yoshi color names fixed (game values: 4 Yellow, 6 Blue, 8 Red, 10 Green);
(2) solo launch exports SMW_EXCOOP_SOLO=1 so the game starts with ONE player. Idempotent (SMW_EXCOOP_PAL10)."""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_PAL10"
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
if MARK in g:
    print("apply_launcher_palette10: nothing to change."); raise SystemExit(0)
crlf = g.count("\r\n") > g.count("\n") / 2
g = g.replace("\r\n", "\n")
def rep(a, b):
    global g
    assert g.count(a) == 1, a[:70]
    g = g.replace(a, b, 1)
rep('static const int kYv[5] = { 0, 4, 6, 8, 10 };', 'static const int kYv[5] = { 0, 10, 8, 6, 4 };   // ' + MARK + ': Default, Green, Red, Blue, Yellow')
rep('                            request_mod_commit_launch(m);\n                        } else {\n                            std::snprintf(host_create_status, sizeof(host_create_status),\n                                          "Select your copy of the game first.");',
    '#ifdef _WIN32\n                            _putenv_s("SMW_EXCOOP_SOLO", "1");   // one-shot flag read by the game\n#else\n                            setenv("SMW_EXCOOP_SOLO", "1", 1);\n#endif\n                            request_mod_commit_launch(m);\n                        } else {\n                            std::snprintf(host_create_status, sizeof(host_create_status),\n                                          "Select your copy of the game first.");')
if crlf: g = g.replace("\n", "\r\n")
gi.write_bytes(g.encode("utf-8", "surrogateescape"))
print("apply_launcher_palette10: applied.")
