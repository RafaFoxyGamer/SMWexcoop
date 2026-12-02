#!/usr/bin/env python3
"""SMW EXCOOP: ban list for the official lobby server (recomp-net-server). Idempotent (SMW_EXCOOP_BANS).
Usage: python tools/apply_server_bans.py <path-to-recomp-net-server>     (the folder with Cargo.toml)

Admins edit `bans.txt` next to the server (or the file named by env SMW_BANS_FILE), one entry per line:
    netplay:<Netplay_ID>      # the id a game client sends in `hello`
    discord:<discord user id> # strongest: needs the server's Discord login (require_login)
Lines may carry '# comments'. The file is re-read on every `hello`: no restart needed.
A banned connection gets {"op":"error","code":"banned"} and every op except ping is refused."""
import sys
from pathlib import Path
MARK = "SMW_EXCOOP_BANS"
f = Path(sys.argv[1]) / "src/ws_lobby.rs"
s = f.read_bytes().decode("utf-8", "surrogateescape")
if MARK in s:
    print("apply_server_bans: nothing to change."); raise SystemExit(0)
crlf = s.count("\r\n") > s.count("\n") / 2
s = s.replace("\r\n", "\n")
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:70]
    s = s.replace(a, b, 1)

rep('    #[serde(default)]\n    session: Option<String>,\n',
    '    #[serde(default)]\n    session: Option<String>,\n    /// SMW_EXCOOP_BANS: the client\'s Netplay_ID (optional; older clients omit it).\n    #[serde(default)]\n    netplay_id: Option<String>,\n')

rep('async fn send_to(hub: &WsLobbyHub, player_id: &str, msg: String) {', '''/* SMW_EXCOOP_BANS ---------------------------------------------------------------- */
fn banned_conns() -> &'static std::sync::Mutex<std::collections::HashSet<String>> {
    static S: std::sync::OnceLock<std::sync::Mutex<std::collections::HashSet<String>>> =
        std::sync::OnceLock::new();
    S.get_or_init(Default::default)
}
async fn ban_entries() -> Vec<String> {
    let path = std::env::var("SMW_BANS_FILE").unwrap_or_else(|_| "bans.txt".to_string());
    match tokio::fs::read_to_string(&path).await {
        Ok(t) => t
            .lines()
            .map(|l| l.split('#').next().unwrap_or("").trim().to_ascii_lowercase())
            .filter(|l| !l.is_empty())
            .collect(),
        Err(_) => Vec::new(),
    }
}
async fn send_to(hub: &WsLobbyHub, player_id: &str, msg: String) {''')

rep('    if hub.require_login && !matches!(msg.op.as_str(), "hello" | "ping") {',
    '''    /* SMW_EXCOOP_BANS: a banned connection may only ping. */
    if msg.op != "ping" && banned_conns().lock().map(|g| g.contains(player_id)).unwrap_or(false) {
        send_to(hub, player_id, json!({ "op": "error", "code": "banned", "ok": false }).to_string()).await;
        return Ok(());
    }
    if hub.require_login && !matches!(msg.op.as_str(), "hello" | "ping") {''')

rep('            let (accepted_name, renamed_in, signed_in) = {',
    '''            /* SMW_EXCOOP_BANS: netplay id and Discord account against bans.txt. */
            {
                let entries = ban_entries().await;
                let mut hit = false;
                if let Some(id) = msg.netplay_id.as_deref().map(str::trim).filter(|x| !x.is_empty() && x.len() <= 64) {
                    let key = format!("netplay:{}", id.to_ascii_lowercase());
                    hit |= entries.iter().any(|b| *b == key);
                }
                let did = {
                    let g = hub.inner.lock().await;
                    g.clients
                        .get(player_id)
                        .and_then(|c| c.account.as_ref())
                        .map(|a| format!("discord:{}", a.discord_id.to_ascii_lowercase()))
                };
                if let Some(d) = did {
                    hit |= entries.iter().any(|b| *b == d);
                }
                if hit {
                    warn!(%player_id, %peer_ip, "SMW_EXCOOP_BANS: banned id tried to connect");
                    if let Ok(mut g) = banned_conns().lock() {
                        g.insert(player_id.to_string());
                    }
                    send_to(hub, player_id, json!({ "op": "error", "code": "banned", "ok": false }).to_string()).await;
                    return Ok(());
                }
            }
            let (accepted_name, renamed_in, signed_in) = {''')
if crlf: s = s.replace("\n", "\r\n")
f.write_bytes(s.encode("utf-8", "surrogateescape"))
print("apply_server_bans: applied.")
