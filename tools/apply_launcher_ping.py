#!/usr/bin/env python3
"""SMW EXCOOP: ping column shows '<1 ms' instead of a misleading '0 ms' (same-PC/LAN links round to 0). Idempotent.
Usage: python tools/apply_launcher_ping.py <recomp-ui>"""
import sys
from pathlib import Path
f = Path(sys.argv[1]) / "src/common/backends/imgui/launcher_imgui.cpp"
s = f.read_bytes().decode("utf-8", "surrogateescape")
MARK = "SMW_EXCOOP_PING"
if MARK in s:
    print("apply_launcher_ping: nothing to change."); raise SystemExit(0)
n = 0
for old in ('ImGui::Text("%d ms", row.latency_ms);', 'ImGui::Text("%d ms", row.latency_ms);'):
    pass
a = 'ImGui::Text("%d ms", row.latency_ms);'
n = s.count(a)
if n == 0:
    raise SystemExit("apply_launcher_ping: anchor not found")
s = s.replace(a, 'if (row.latency_ms == 0) ImGui::TextUnformatted("<1 ms"); else ImGui::Text("%d ms", row.latency_ms);   // ' + MARK)
f.write_bytes(s.encode("utf-8", "surrogateescape"))
print("apply_launcher_ping: applied (%d spots)." % n)
