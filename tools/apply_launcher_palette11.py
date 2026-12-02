#!/usr/bin/env python3
"""SMW EXCOOP: Yoshi palette text warns that non-default colors carry the game's abilities. Idempotent."""
import sys
from pathlib import Path
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
a = "Default = the game's own Yoshi color (green)."
b = "Default = the game's own Yoshi color (green). Other colors also change the Yoshi's abilities (game rule: blue flies, red breathes fire, yellow stomps)."
if a not in g:
    print("apply_launcher_palette11: nothing to change."); raise SystemExit(0)
gi.write_bytes(g.replace(a, b).encode("utf-8", "surrogateescape"))
print("apply_launcher_palette11: applied.")
