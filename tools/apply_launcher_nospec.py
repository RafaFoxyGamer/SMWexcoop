#!/usr/bin/env python3
"""SMW EXCOOP: hide the Spectators column of the lobby browser. Usage: python tools/apply_launcher_nospec.py <recomp-ui> (idempotent)"""
import sys
from pathlib import Path

def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_nospec: missing %s" % f)
    raw = f.read_bytes().decode("utf-8")
    old = 'ImGui::TableSetupColumn("Spectators", ImGuiTableColumnFlags_WidthFixed, px(82));'
    new = 'ImGui::TableSetupColumn("Spectators", ImGuiTableColumnFlags_WidthFixed | ImGuiTableColumnFlags_Disabled, px(82));'
    if old in raw:
        f.write_bytes(raw.replace(old, new).encode("utf-8")); print("apply_launcher_nospec: applied.")
    else:
        print("apply_launcher_nospec: nothing to change.")

if __name__ == "__main__":
    patch(Path(sys.argv[1]))
