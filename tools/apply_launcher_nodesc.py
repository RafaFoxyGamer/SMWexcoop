#!/usr/bin/env python3
"""SMW EXCOOP: hide the launcher's explanatory text (long muted help lines / long literal TextWrapped).
Usage: python tools/apply_launcher_nodesc.py <recomp-ui>   (idempotent)"""
import sys
from pathlib import Path

BLOCK = r'''
/* SMW_EXCOOP_NODESC: launcher shows controls only - long explanatory sentences are not drawn. */
#include <cstdarg>
#include <cstring>
namespace ImGui {
static void SmwTextColored(const ImVec4& c, const char* fmt, ...) {
    if (fmt && std::strlen(fmt) >= 40 && std::strcmp(fmt, "%s") != 0) return;
    va_list a; va_start(a, fmt);
    PushStyleColor(ImGuiCol_Text, c); TextV(fmt, a); PopStyleColor();
    va_end(a);
}
static void SmwTextWrapped(const char* fmt, ...) {
    if (fmt && std::strlen(fmt) >= 40 && std::strchr(fmt, '%') == nullptr) return;
    va_list a; va_start(a, fmt);
    PushTextWrapPos(0.0f); TextV(fmt, a); PopTextWrapPos();
    va_end(a);
}
}
#define TextColored SmwTextColored
#define TextWrapped SmwTextWrapped
'''
def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file(): raise SystemExit("apply_launcher_nodesc: missing %s" % f)
    raw = f.read_bytes().decode("utf-8"); crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    if "SMW_EXCOOP_NODESC" in g:
        print("apply_launcher_nodesc: nothing to change."); return
    marker = "const LauncherTheme* volatile g_th = nullptr;"
    assert marker in g
    g = g.replace(marker, BLOCK + "\n" + marker, 1)
    f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8"))
    print("apply_launcher_nodesc: applied.")
if __name__ == "__main__":
    patch(Path(sys.argv[1]))
