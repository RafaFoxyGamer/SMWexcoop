#!/usr/bin/env python3
"""SERVER (Rust, recomp-net-server): accept the host's advertised UDP endpoint even when it differs from the address
the server sees for the WebSocket. Needed behind a TCP proxy (Railway): the server sees the proxy, not the host,
so 3+ player rooms (host relay) failed with `bad_host_endpoint`.
Set RNET_STRICT_ENDPOINTS=1 on the server to restore the old strict check.
Usage: python apply_server_trust_endpoint.py <recomp-net-server dir>   (idempotent). NOT part of the game build."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "src/ws_lobby.rs"
s = p.read_bytes().decode("utf-8")
if "RNET_STRICT_ENDPOINTS" in s:
    print("already applied"); raise SystemExit(0)
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
a = '''    let Ok(ep_ip) = host.parse::<std::net::IpAddr>() else {
        return false;
    };
    let peer = peer_ip.trim();'''
assert s.count(a) == 1, "anchor"
s = s.replace(a, '''    let Ok(ep_ip) = host.parse::<std::net::IpAddr>() else {
        return false;
    };
    /* Behind a TCP proxy the server sees the proxy, never the host: trust a well-formed endpoint unless strict. */
    if std::env::var("RNET_STRICT_ENDPOINTS").map(|v| v != "1").unwrap_or(true) {
        return true;
    }
    let peer = peer_ip.trim();''', 1)
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("applied")
