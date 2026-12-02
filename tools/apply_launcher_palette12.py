#!/usr/bin/env python3
"""SMW EXCOOP: palette_extra.ini was read with a trailing CR/LF on the value, so every Fire Flower color
failed to parse and reset when the launcher reopened. Trim it. Idempotent (SMW_EXCOOP_PAL12)."""
import sys
from pathlib import Path
bc = Path(sys.argv[1]) / "src/common/launcher_binds.c"
c = bc.read_bytes().decode("utf-8", "surrogateescape")
if "SMW_EXCOOP_PAL12" in c:
    print("apply_launcher_palette12: nothing to change."); raise SystemExit(0)
crlf = c.count("\r\n") > c.count("\n") / 2
c = c.replace("\r\n", "\n")
a = "        while (*v == ' ') ++v;\n        if (smw_strnicmp(line, \"YoshiColor\", 10) == 0) {"
assert c.count(a) == 1, "anchor"
c = c.replace(a, "        while (*v == ' ') ++v;\n        {   // SMW_EXCOOP_PAL12: strip trailing CR/LF/spaces\n            char* ve = v + strlen(v);\n            while (ve > v && (ve[-1] == '\\r' || ve[-1] == '\\n' || ve[-1] == ' ' || ve[-1] == '\\t')) *--ve = '\\0';\n        }\n        if (smw_strnicmp(line, \"YoshiColor\", 10) == 0) {", 1)
if crlf: c = c.replace("\n", "\r\n")
bc.write_bytes(c.encode("utf-8", "surrogateescape"))
print("apply_launcher_palette12: applied.")
