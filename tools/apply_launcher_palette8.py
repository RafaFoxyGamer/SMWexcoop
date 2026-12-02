#!/usr/bin/env python3
"""SMW EXCOOP: Yoshi "Default" text = game color. Idempotent. Run after palette7."""
import sys
from pathlib import Path
gi = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
g = gi.read_bytes().decode("utf-8", "surrogateescape")
a = 'Your Yoshi color (the Yoshi takes it while you ride it; synced to the other players in netplay). Default = automatic color by player.'
b = "Your Yoshi color (the Yoshi takes it while you ride it; synced to the other players in netplay). Default = the game's own Yoshi color (green)."
if a not in g:
    print("apply_launcher_palette8: nothing to change."); raise SystemExit(0)
gi.write_bytes(g.replace(a, b).encode("utf-8", "surrogateescape"))
print("apply_launcher_palette8: applied.")
