#!/usr/bin/env bash
# SMW EXCOOP - official lobby server installer (Ubuntu/Debian VPS).
# Run on the VPS:   bash install_server.sh
# Result: a small server (lobby only, ~20 MB RAM) that starts by itself and restarts on crash.
# The game itself runs on the players' PCs; this server only lists rooms and introduces players.
set -e
PORT=8765

echo "[1/6] Packages..."
sudo apt-get update -y
sudo apt-get install -y build-essential pkg-config libssl-dev git curl

echo "[2/6] Swap (small VPS plans run out of RAM while compiling)..."
if [ ! -f /swapfile ]; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
fi

echo "[3/6] Rust..."
if ! command -v cargo >/dev/null 2>&1; then
  curl https://sh.rustup.rs -sSf | sh -s -- -y
fi
. "$HOME/.cargo/env"

echo "[4/6] Server source..."
cd "$HOME"
[ -d recomp-net-server ] || git clone https://github.com/RetroPortingToolKit/recomp-net-server
cd recomp-net-server
# Matches use direct peer-to-peer ICE (the same fix START_LOBBY_SERVER.bat applies).
sed -i 's|o.insert("relay".into(), Value::from("host"));|let _ = o.remove("relay");|; s|o.insert("relay_via".into(), Value::from("ice"));|let _ = o.remove("relay_via");|' src/ws_lobby.rs

echo "[5/6] Compiling (a few minutes)..."
cargo build --release

echo "[6/6] Service + firewall..."
sudo tee /etc/systemd/system/smw-excoop-lobby.service >/dev/null <<UNIT
[Unit]
Description=SMW EXCOOP lobby server
After=network.target
[Service]
WorkingDirectory=$HOME/recomp-net-server
Environment=BIND_ADDR=0.0.0.0:$PORT
Environment=REQUIRE_AUTH=false
Environment=CHAT_FILTER=0
ExecStart=$HOME/recomp-net-server/target/release/recomp-net-server
Restart=always
User=$USER
[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now smw-excoop-lobby
sudo iptables -I INPUT -p tcp --dport $PORT -j ACCEPT 2>/dev/null || true
command -v ufw >/dev/null 2>&1 && sudo ufw allow $PORT/tcp || true

IP=$(curl -s https://api.ipify.org || echo SEU_IP)
echo
echo "DONE. Official server address:  ws://$IP:$PORT"
echo "Put that line in official_server.txt (see GUIA_SERVIDOR_OFICIAL.md)."
echo "Also open TCP $PORT in your cloud provider's firewall / security list."
