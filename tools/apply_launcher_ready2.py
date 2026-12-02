#!/usr/bin/env python3
"""SMW EXCOOP: a guest starts NOT ready each time the room screen opens (READY must be pressed on purpose).
Usage: python tools/apply_launcher_ready2.py <path-to-recomp-ui>   (run after apply_launcher_ready.py; idempotent)
"""
import sys
from pathlib import Path

MARK = "SMW_EXCOOP_READY_INIT"
OLD = "        const bool me_ready = np->local_ready ? (np->local_ready(np->ctx) != 0) : true;\n"
NEW = ("        static int s_ready_frame = -100;   // " + MARK + "\n"
       "        const int ready_fr = ImGui::GetFrameCount();\n"
       "        if (ready_fr - s_ready_frame > 3 && np->set_ready) (void)np->set_ready(np->ctx, 0);   // fresh room screen: NOT ready\n"
       "        s_ready_frame = ready_fr;\n" + OLD)


def patch(root):
    f = root / "src/common/backends/imgui/launcher_imgui.cpp"
    if not f.is_file():
        raise SystemExit("apply_launcher_ready2: missing file: %s" % f)
    raw = f.read_bytes().decode("utf-8")
    if MARK in raw:
        print("apply_launcher_ready2: already applied.")
        return
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = raw.replace("\r\n", "\n")
    if OLD not in g:
        raise SystemExit("apply_launcher_ready2: READY button not found (run apply_launcher_ready.py first)")
    g = g.replace(OLD, NEW, 1)
    f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8"))
    print("apply_launcher_ready2: applied.")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    patch(Path(sys.argv[1]))
