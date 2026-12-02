# Servidor oficial do SMW EXCOOP (sem CMD para os jogadores)

O servidor so lista salas e apresenta os jogadores. O jogo roda no PC de cada um,
entao uma VPS pequena basta (1 CPU, 512 MB a 1 GB).

## 1. Criar a VPS
Qualquer Ubuntu 22.04/24.04. Opcoes: Oracle Cloud "Always Free" (gratis), ou qualquer plano barato.
No painel do provedor, libere a porta **TCP 8765** (Security List / Firewall / Security Group).

## 2. Instalar
Conecte por SSH, copie `tools/vps/install_server.sh` e rode:

    bash install_server.sh

Demora alguns minutos (compila o servidor). No fim ele mostra `ws://SEU_IP:8765`.
O servidor inicia sozinho com a VPS e reinicia se cair.
Ver o estado:  `sudo systemctl status smw-excoop-lobby`

## 3. Ligar o card "Online (Official SMW EXCOOP server)"
Crie o arquivo `official_server.txt` na pasta do projeto, com uma unica linha:

    ws://SEU_IP:8765

Rode o BUILD de novo: o arquivo e copiado para `compiled\`. Tambem da para colocar o arquivo
direto em `compiled\` ao lado do .exe. Sem o arquivo, o card do servidor oficial nao aparece.

## Observacoes
- Todos precisam da mesma versao BETA.
- Se quiser senha/moderacao no servidor, veja o repositorio recomp-net-server.

## Banir jogadores (bans.txt) — DESATIVADO ate a publicacao
Os scripts estao em `tools/_ban_futuro/` e NAO sao aplicados pelo BUILD. Para ativar: rode `apply_rnet_netplayid.py` (cliente) e `apply_server_bans.py` (servidor), e exporte SMW_NETPLAY_ID no jogo (ver docs/V56).
O jogo envia o Netplay_ID ao servidor oficial; o ban e so por esse ID (sem conta Discord).
No servidor (pasta com `Cargo.toml`), aplique uma vez e recompile:

    python tools/apply_server_bans.py /caminho/recomp-net-server
    cargo build --release

Crie `bans.txt` ao lado do servidor (ou aponte `SMW_BANS_FILE`). Uma entrada por linha, `#` comenta:

    netplay:0123456789abcdef   # Netplay_ID do jogador (esta no SMW_config.ini dele)

O arquivo e relido a cada conexao: nao precisa reiniciar. O banido recebe "banned" e nao lista nem entra em salas.
O ID e gerado no PC do jogador e pode ser trocado por quem editar o arquivo (igual a outros jogos coop).
