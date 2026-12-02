# Onde ficam os arquivos (SMW EXCOOP)

## Pasta de dados do usuario (nunca ao lado do executavel)
`%APPDATA%\SMW EXCOOP USERDATA\`  (build Debug: `SMW EXCOOP USERDATA (DEBUG)`)

| Arquivo | Conteudo |
|---|---|
| SMW_config.ini | Configuracoes do port: idioma, musica, Discord, lobby, Netplay_ID, [coop] |
| config.ini / keybinds.ini | Configuracao do motor e teclas/controles |
| rom.cfg | Caminho da sua ROM (a ROM nunca e copiada) |
| character.ini | Paleta do Jogador 1 e 2 |
| palette_extra.ini | Paleta da Flor de Fogo e cor do Yoshi |
| palette_ref.ini | Cores originais observadas no jogo (automatico) |
| look.ini / player.ini / excoop.ini / coop.ini | Aparencia, nomes, multiplayer |
| config.local.ini, smw_exit_trace.log | Opcionais / diagnostico |
| saves\ | Saves (solo e multiplayer separados) |
| music\ | Musicas do menu |

## Ao lado do executavel (somente leitura, distribuido junto)
`assets\`, `mods\preloaded\`, `discord-rpc.dll`, `Yoshi.bin` e demais `.bin` de personagem.
O jogo nao grava nada nessa pasta. Arquivos antigos (config.ini, keybinds.ini, rom.cfg, saves) sao copiados uma vez para a pasta de dados.

## Antes da beta: teste manual sugerido
1. Pasta do executavel limpa -> abrir launcher -> nenhum .ini/.log novo aparece ali.
2. Trocar idioma, paleta, Yoshi, Flor de Fogo -> fechar e reabrir: tudo continua.
3. Solo (Max Players = 1), 2 jogadores locais, netplay 2+ jogadores.
4. Yoshi: montar/desmontar, lingua pegando jogador (invisivel na boca), cor.
