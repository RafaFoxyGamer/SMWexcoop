#!/usr/bin/env python3
"""SMW EXCOOP: pixel font with tight letter spacing + small text tidy-ups in the launcher.
Usage: python tools/apply_launcher_pixeltight.py <path-to-recomp-ui>   (run after apply_launcher_theme.py; idempotent)
"""
import sys
from pathlib import Path


def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_pixeltight: missing file: %s" % f)
    raw = f.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    before = g
    if "SMW_EXCOOP_PIXELTIGHT" in g:
        print("apply_launcher_pixeltight: already applied.")
        return
    # 1) tighter glyph advance: Press Start 2P glyphs fill their whole cell, so pull them together.
    g = g.replace("ImFontConfig pc; pc.OversampleH = 1; pc.OversampleV = 1; pc.PixelSnapH = true;",
                  "ImFontConfig pc; pc.OversampleH = 1; pc.OversampleV = 1; pc.PixelSnapH = true; pc.GlyphExtraAdvanceX = -1.0f;  // SMW_EXCOOP_PIXELTIGHT", 1)
    g = g.replace("ImFontConfig pc2; pc2.OversampleH = 1; pc2.OversampleV = 1; pc2.PixelSnapH = true;",
                  "ImFontConfig pc2; pc2.OversampleH = 1; pc2.OversampleV = 1; pc2.PixelSnapH = true; pc2.GlyphExtraAdvanceX = -2.0f;  // SMW_EXCOOP_PIXELTIGHT", 1)
    # 2) section headings were drawn letter by letter with extra tracking: remove most of it
    g = g.replace("x += ImGui::CalcTextSize(buf).x + px(2.2f);", "x += ImGui::CalcTextSize(buf).x + px(0.4f);", 1)
    # 3) Player tab wording (online only)
    g = g.replace("other players see it online and on LAN, and it shows above your character.",
                  "other players see it online, and it shows above your character.", 1)
    g = g.replace("Luigi is a temporary look (a little taller and thinner).",
                  "Luigi is a temporary look (a little taller and thinner). The other player sees your choice too.", 1)
    if g == before:
        print("apply_launcher_pixeltight: nothing to change.")
        return
    f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8"))
    print("apply_launcher_pixeltight: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
