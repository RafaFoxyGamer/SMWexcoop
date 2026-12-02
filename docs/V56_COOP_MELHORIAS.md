# v60
- Base v40 + conclusão cooperativa (padrão ligado; `coop.ini` com `CoopWaitAll=0` desliga).
- Luigi customizado de volta (aba Player > personagem): 12% mais alto e 4% mais fino, so visual. Ajuste em `LUIGI_HEIGHT_PCT` / `LUIGI_WIDTH_PCT` (coop_presentation.c).
- O visual do Luigi vai junto da mensagem de paleta (uma mensagem so), entao o outro jogador ve o Luigi.
- Chat LAN: quem ainda nao sabe o endereco do outro envia "hello" em broadcast e em 127.0.0.1.
- `/sync` so no debug.
- v61: sem Player 2 / Local 2 Controller no launcher (aba Player e aba de controles com um unico jogador).
- v64: so online (sem LAN / Direct IP), Luigi 7% mais fino.
- v66: fonte pixel em todo o menu, sem coming soon, servidor so IP+porta (sem senha), Luigi com cores do Luigi e mais fino pela frente, servidor em prioridade baixa.
- v67: Luigi usa a mesma paleta do Mario (so o sprite muda).
- v68: sprite do Luigi (assets/Luigi.bin -> compiled/assets/Luigi.bin, tambem aceita Luigi.bin na pasta de dados); com o arquivo o Luigi nao e mais esticado. Texto do menu mais apertado.
- v69: letras do launcher ainda mais juntas; cartao 'sem CMD / coming soon' escondido enquanto nao houver servidor oficial.
- v71: Toad como terceiro personagem (assets/Toad.bin, opcao 'Toad' na aba Player; o outro jogador ve a sua escolha).
- v72: sem o cartao 'no CMD' antigo, letras menos coladas (-2/-2/-3), convidado entra NOT READY.

## v73
- Wario (look 3, `assets/Wario.bin`) e Waluigi (look 4, `assets/Waluigi.bin`): launcher, look.ini, chat de paleta/look (W/X) e copia no BUILD.
- Ping 0 / 4 jogadores / espectadores: dependem da biblioteca de lobby (snesrecomp), fora deste repo; nao alterados.

## v74
- Fix: Wario/Waluigi voltavam para Mario porque a arvore do launcher ja tinha o patch de 3 looks (limite 2); toad.py agora alarga por regex.
- Coluna Spectators da lista de salas oculta (apply_launcher_nospec.py).

## v76
- Temas do launcher: Light (padrao), Dark, Classic, Odyssey; seletor THEME na aba Player; salvo em theme.ini.
- Descricoes: frases longas de ajuda nao sao mais desenhadas (apply_launcher_nodesc.py).

## v77
- Aba "Menu" no launcher: seletor de tema (movido da aba Player) + musica de fundo.
- Musica: so .wav que o PLAYER coloca na pasta music/ (ao lado do jogo); nada da Nintendo incluido. Para ao abrir o jogo. Salvo em music.ini.

## v78
- Card "Online (Player-hosted server)" renomeado para "Netplay (CMD)".
- Menu: lista visual "ROM MUSIC" (faixas principais) marcada "Not Available For Now" - placeholder; extracao da ROM ainda nao implementada.

## v79
- Tema Odyssey refeito como Super Mario Odyssey: fundo azul-macacao, acento vermelho (bone), destaque dourado (lua).

## v80
- Widescreen 16:9 volta ligado por padrao com spawn ORIGINAL do SMW (adaptive_spawns=false). `SMW_WIDESCREEN=0` desliga.
- 4 jogadores / interpolacao de movimento: NAO implementados (ver conversa): o nucleo coop aceita N jogadores, mas a entrada de controles (2 seats) e o netplay (snesrecomp, fora do repo) sao 2.

## v81 (EXPERIMENTAL)
- 2 a 4 jogadores no co-op nativo: `CoopPlayers=2..4` em coop.ini (seletor PLAYERS na aba Menu; reiniciar). Para 3/4 liga o multitap na porta 1 (seats 0..3) e `gi.num_players` acompanha. NAO testado: o nucleo coop ja e generico em N jogadores, mas entrada dos seats 2/3, netplay com mais de 2 e paletas dos jogadores 3/4 (usam Mario) sao incertos.
- Interpolacao de movimento: nao implementada (o renderer widescreen reconstroi sprites por slot; interpolar so a camera deixaria os sprites tremendo contra o fundo).

## v82 (EXPERIMENTAL)
- Numero de jogadores (2..4) agora e escolhido na criacao da sala (caixa "Max Players" do lobby); o seletor do Menu saiu.
- O jogo declara 4 como teto (gi.num_players=4) e o co-op usa `g_netplay_cfg.slot_count` da partida (SmwCoopSetSeatCount). Offline continua 2 (ou CoopPlayers em coop.ini).

## v83
- Fix de build: apply_launcher_repalette.py falhava (anchor matched 0 times) em arvores ja com a aba Menu; agora tolera. Cadeia completa testada 3x seguidas em copia.

## v84 (EXPERIMENTAL)
- Causa do "cade o 3 e 4": a cola de lobby do SMW (smw_netplay_lobby.c) fixava salas em 2 vagas (create ignorava max_slots, sem create_max_slots).
- Agora: create_max_slots = 4 online (LAN 2); Create envia 2..4 vagas ao servidor e, com mais de 2, liga o host-hub via ICE; FillLaunch repassa transport_host/ice_hub/force_input_relay/max_slots/player_count; main.c copia slot_count (player_count) e ice_hub para g_netplay_cfg.
- NAO testado online com 3/4 pessoas.

## v85
- Sala de 3/4: o launcher passou a saber se o host carrega a partida (relay_host_get / relay_via_ice_get) e mostra na sala uma linha de estado (relay_status): ICE disponivel ou nao. Antes a mensagem de erro sempre falava de porta/UPnP mesmo em modo ICE.

## v86
- CAUSA do erro "Couldn't start through the host" em salas de 3/4: snes_lobby_create() converte as caps SNES->RNet com memset e perde `relay_host`; o servidor so inicia sala de 3+ com caps relay=host (ICE so serve para 2). Agora Create chama rnet_lobby_create() com relay_host=1 quando ha mais de 2 vagas.

## v87
- RequestStart tambem perdia relay=host (a mensagem de start sobrescreve as caps da sala) -> servidor: "ice_needs_two_players". Agora envia relay_host=1 com 3+ jogadores.

## v88
- Linha de diagnostico na sala (3+ vagas): ICE disponivel, caps validas, relay_host, via_ice, estado/endpoint da porta UDP do host. O servidor so loga "ice_needs_two_players" e esconde o motivo real.

## v89
- Log `[netplay] request_start: members= valid= relay_host= ice_pref= ice_avail= rc=` no CMD do host ao apertar PLAY (diagnostico da recusa ice_needs_two_players).

## v90
- CAUSA REAL do `ice_needs_two_players` em salas 3/4: o START_LOBBY_SERVER.bat remendava o servidor para REMOVER relay/relay_via das caps (para forcar ICE p2p em 2 jogadores), o que impede qualquer sala 3+. Agora o remendo deixa as caps do cliente passarem (e desfaz o remendo antigo): 2 jogadores = ICE p2p, 3-4 = host carrega a partida.
- v91: smw_exit_trace.log (entering main loop / start_failed / process exit) para diagnosticar saída silenciosa.
- v92: tools/apply_rnet_hubretry.py — host retries ICE hub agent capture for up to 20s at launch (3+ players).
- v93: 3-4 players default to direct UDP host hub (SMW_NET_HUB=ice restores ICE hub); server patch skips path proof for 3+.
- v94: host hub clears peer_hostport for 3+ seats (direct UDP hub).
- v95: guest behind host's NAT dials local IP (no hairpin).
- v96: hub guests bind an ephemeral port (two guests on one PC shared 7778).
- v97: file-select no longer forces 2 players; uses the room's seat count (3-4 online).
- v98: tools/apply_snes_tapbank.py (menus/overworld read seat 0 with multitap).
- v99: per-frame IOBit force in SmwCoopHostFrame (belt and braces for menu/world seat 0).
- v100: idiomas English / Portugues (Brasil). tools/apply_launcher_i18n.py (traducao no ImGui, tela de idioma na primeira vez, seletor em Menu > Language),
  tools/smw_launcher_assets/smw_i18n.h + smw_i18n_pt.inc (tabela editavel), src/smw_i18n.c (chat e erros do jogo). Idioma salvo em smw_language.txt. A ROM continua em ingles.
- v105: idioma em AppData (SMW EXCOOP USERDATA; build debug usa 'SMW EXCOOP USERDATA (DEBUG)'), tela de idioma simplificada.
- v106: SMW_config.ini unico no AppData (idioma, musica, discord, lobby), pasta music no AppData, Discord (SMWexcoop / Debug Version, menu/lobby/partida), versao Beta/Beta (Debug) no launcher.
- v107: versao no canto inferior esquerdo do launcher, discord-rpc.dll opcional, sem pasta music no executavel.
- v108: discord-rpc.dll (win64) incluida em third_party/discord-rpc e copiada pelo build.
- v109: Discord Application ID embutido (pode ser sobrescrito em SMW_config.ini [discord] app_id).
- v110: Netplay_ID unico em SMW_config.ini ([netplay]), comando /players (/jogadores) lista nome + ID, /quitgame removido, comandos traduzidos (/ajuda, /jogadores, /cores).
- v111: /sync removido, vidas infinitas, contador de vidas removido da barra, caixas de reserva a esquerda (slots 0,1 em x=8/40, slot 2 em x=112, demais em 2a linha; ate 8 jogadores), bonus stars redesenhadas.
- v112: ate 8 players (multitap nas 2 portas, lobby 2..8, cores/tags para 8), inicial do nick no lugar de M/L/P3/P4 nas caixas e bolhas.
- v113: look Yoshi (assets/Yoshi.bin, look 5); mount cap do Yoshi original segue o numero de jogadores (ate 8).
- v114: coluna Version (Beta / Beta (Debug)) na lista de salas (rotulo viaja no nome da sala), versao no Discord.
- v115: EXPERIMENTAL segurar/lancar players: L perto de outro player levanta, L de novo lanca, Down+L solta (SMW_config.ini [coop] CarryPlayers=0 desliga).
- v116: carry em cima da cabeca; A/B do carregado solta ele (pulinho).
- v117: musica personalizada .wav convertida para float32 com headroom (corrige estouro/chiado).
- v118: quando qualquer player termina a fase todos terminam (WaitAll=0 padrao; [coop] WaitAll=1 volta a esperar todos).
- v119: players solidos entre si (SolidPlayers=0 desliga) e pisar na cabeca = kick com pulo, estrelinha e som.
- v120: efeito nativo (contact star do SMW) no pisao na cabeca; colisao lateral solida (quem anda contra o outro para, o parado nao e empurrado).
- v121: apos a partida o launcher abre na lista de salas do Netplay (sai da sala); player no Yoshi nao pega nem e pego com L.
- v122: Yoshi com a cor do dono (YoshiOwnerColor=0 desliga); lingua do Yoshi (X/Y) pega player a frente e X/Y cospe (YoshiTongueGrab=0 desliga).

## v124
- Multiplayer revertido para a base v122 (removido /regroup da v123).
- Launcher: botao "Spectate" ao lado do "Join" (habilitado so se a sala publica vaga de espectador). Exporta SMW_EXCOOP_SPECTATE=1; entrar de fato como espectador depende da lib recomp-net (limite 4 espectadores, sem hub ICE) - nao implementado no jogo.
- Flor de fogo: character.ini agora tem FireColor1..15 e Player2FireColor1..15 (RRGGBB ou None; None = cor do jogo). Usadas quando o jogador esta com a flor.
- Yoshi: SMW_config.ini [coop] YoshiColors = 8,4,6,10,8,4,6,10 (um valor por jogador 1..8; valores 4,6,8,10 = as 4 cores do Yoshi). YoshiOwnerColor=0 desliga.
- Interface no launcher para essas duas categorias: ainda nao feita (so por arquivo).
- Launcher (aba de paleta): categorias "Fire Flower palettes" e "Yoshi palettes" abaixo da paleta do jogador (tools/apply_launcher_palette5.py). Salvam em palette_extra.ini, lido pelo jogo.

## v126
- Botao Spectate removido (volta a 8 jogadores no maximo, sem espectadores; fica para depois).
- Pastas: smw_exit_trace.log e config.local.ini agora ficam na pasta de dados do usuario (AppData), nunca ao lado do executavel.

## v127
- Yoshi: so recebe a cor do jogador enquanto montado; ao desmontar volta a cor original.
- Jogador engolido pela lingua do Yoshi fica invisivel enquanto estiver na boca (jogadores nao-primarios; o primario e desenhado pelo proprio jogo e ainda aparece).

## v128
- Launcher: paleta da Flor de Fogo com Default / Custom (Default = cores do jogo; Custom = cores proprias, com sugestao inicial branco/vermelho). tools/apply_launcher_palette6.py.
- Traducoes PT-BR: Jogador 5..8, titulos e cores do Yoshi.

## v129
- Yoshi: no launcher agora e UMA escolha so (Default/Verde/Vermelho/Azul/Amarelo) = a cor do seu Yoshi (palette_extra.ini: YoshiColor). No netplay a cor e enviada junto da paleta (~PAL1~, 1 caractere a mais) e cada jogador ve o Yoshi de quem monta com a cor escolhida por ele. Default = cor automatica por jogador. tools/apply_launcher_palette7.py.

## v130
- Criar sala: "Max Players" agora aceita 1 (sala solo). Com 1, o host pode apertar PLAY sozinho; o jogo abre sem sessao de rede (modo local com seus personagens/paletas custom). tools/apply_launcher_solo.py + main.c (player_count==1 nao inicia netplay). Experimental: depende da lib liberar o lancamento com 1 membro.

## v131
- Yoshi "Default" = cor original do jogo (verde); so muda de cor se voce escolher uma.

## v132
- Launcher: corrigido o erro do Dear ImGui "conflicting ID" (botoes Padrao/Personalizado repetidos nas secoes Flor de Fogo e Yoshi): secoes agora tem PushID proprio.
- Flor de fogo, Default: mostra as cores originais do jogo (como a paleta normal). O jogo grava FireRef1..15 em palette_ref.ini ao jogar com a flor; Custom comeca dessas cores. tools/apply_launcher_palette9.py.

## v133
- Solo (Max Players = 1): o servidor de salas exige 2 vagas, entao nao cria sala: o botao de criar abre o jogo direto, local, 1 jogador (tools/apply_launcher_solo2.py).

## v134
- Jogador na boca do Yoshi: tambem some quando e o jogador principal (esconde os sprites da OAM, mesmo metodo do visual do Luigi).
- Solo (Max Players = 1): abre com 1 jogador so (SMW_EXCOOP_SOLO=1 + SetSeatCount(1)); modo jogo normal, sem 2o jogador. Limitacao: sem a maquina co-op, os "looks" (Toad/Wario/...) e a cor do Yoshi nao aparecem no solo; paletas custom sim.
- Nomes das cores do Yoshi corrigidos: Verde=10, Vermelho=8, Azul=6, Amarelo=4 (valores do jogo).
- Pendente: cor do Yoshi so visual (hoje usa o mecanismo do jogo e muda habilidade); Yoshi "segurando casco" na boca.

## v135
- Auditoria de arquivos: toda config/ini/log do jogo e do launcher fica em AppData (docs/ARQUIVOS_E_PASTAS.md). Nada e gravado ao lado do executavel.
- Texto da paleta do Yoshi avisa que cores nao-padrao mudam habilidades.

## v136
- Cor do Yoshi agora e SO VISUAL: a logica do jogo ($13C7, habilidades) nao e mais alterada. O Yoshi montado por outro jogador e redesenhado com a paleta da cor escolhida (so naquela captura); o Yoshi do jogador principal troca a linha de paleta so na exibicao. Efeito colateral possivel: outros sprites que usam a mesma linha de paleta mudam de cor enquanto houver Yoshi recolorido.
- Sistema de ban: o cliente envia o Netplay_ID no hello (tools/apply_rnet_netplayid.py); servidor oficial com bans.txt (tools/apply_server_bans.py; ver GUIA_SERVIDOR_OFICIAL.md). Launcher mostra mensagem de banido.
- Espectadores removidos da lista de afazeres.

## v137
- Sistema de ban DESATIVADO ate a publicacao: scripts movidos para tools/_ban_futuro/ (nao rodam no BUILD); o jogo nao envia mais o Netplay_ID ao servidor. Para reativar: aplicar os 3 scripts e reexportar SMW_NETPLAY_ID em smw_userdata.c (bloco removido na v137).

## v138
- Yoshi com o jogador na boca: aparece um casco verde (16x16, desenhado por codigo, so visual) onde o jogador estava, no lugar do jogador invisivel (coop_presentation.c: shell_picture).

## v139
- Cor do Yoshi: removida a troca da linha de CGRAM (recolria TODOS os Yoshis e nao revertia). Agora so o Yoshi montado e redesenhado, individualmente, com a cor do dono (so enquanto montado; Yoshi sem dono nunca e recolorido).
- Casco na boca: removido (sprite inventado). A boca fica sem sprite extra.
- Jogador engolido: invulneravel (nao leva dano) enquanto esta na boca.
- Solo: agora usa a maquina co-op completa com 1 jogador (nametags, personagens/looks, HUD). Saves de solo ficam na raiz do co-op.

## v140
- Renderizador padrao = o estavel (o que aparece ao apertar R): NewRenderer = 0. Aplicado uma vez em configs existentes (marca [video] StableRendererDefault em SMW_config.ini); depois disso a escolha no config.ini vale.
- Launcher: a paleta da Flor de Fogo (e o Yoshi) sumia ao reabrir: o valor lido em palette_extra.ini vinha com CR/LF e falhava no parse. Corrigido (tools/apply_launcher_palette12.py). Quem ja tinha salvo cores: o arquivo ja esta certo, so a leitura falhava.

## v141
- Flor de fogo: editor so tem Cap & shirt e Overalls (sem Skin/Extras); o jogo ignora essas cores no fogo (tools/apply_launcher_palette13.py).
- rom.cfg/disc.cfg/bios.cfg nao sao mais criados ao lado do executavel (gi.host_persists_paths=1; o caminho da ROM fica so em AppData).
- last_run_report.json (tools/apply_snes_reportdir.py) e crash_report/minidump (host_report_set_output_directory) agora vao para AppData.
- Castelos: qualquer fase com tileset de castelo ($1931==1) e concluida automaticamente ~1,5 s apos comecar (temporario, como o skip de boss).

## v142
- Renderizador automatico: Settings > "Automatic renderer" + "Target FPS" (Unlimited / Limited N, ex. 75), salvos em SMW_config.ini [video] AutoRenderer / TargetFps. O jogo compara os dois renderizadores pelo tempo de desenho (10% mais lentos, entao travadas contam): alvo N -> o que alcanca N; se os dois alcancam, fica o preciso (antigo); se nenhum, o mais rapido; Ilimitado -> o mais rapido. Teste de ~1,5 s do outro renderizador a cada 30 s (primeira comparacao ~6 s depois de jogar). Apertar R desliga a automacao na sessao. Log "[renderer] auto:" no console (Debug).
- Castelos: skip imediato (2 frames apos iniciar a fase).

## v143
- Launcher: a aba "Client Mods" do menu principal virou "Framerate" (Renderizador automatico + FPS alvo); as opcoes sairam das Settings (tools/apply_launcher_framerate.py, ja remove o bloco antigo se existir).
- Bug do renderizador: a migracao v140 so marcava a flag e nao gravava NewRenderer = 0, entao o config.ini antigo (NewRenderer = 1) voltava a cada abertura. Agora grava NewRenderer = 0 uma vez (chave [video] StableRendererSaved).

## v144
- Aba "Taxa de quadros" (antes Framerate): layout corrigido (linhas alinhadas a esquerda, os botoes nao saem mais da tela) e traduzida. apply_launcher_framerate.py atualiza tambem arvores ja patchadas na v143.
- Renderizador automatico: primeira comparacao agora ~2,5 s depois de entrar na fase (antes ~6 s), para nao ficar tanto tempo no renderizador lento ao abrir.

## v145
- Aba Taxa de quadros: "Renderizador manual" (Estavel = NewRenderer 0, padrao / Otimizado = 1). Escolher aqui grava direto no config.ini (AppData) e desliga o renderizador automatico.

## v146
- Aba "Render" (antes Taxa de quadros/Framerate): sem descricoes, sem botao Jogar (o footer some nessa aba), renderizador manual salvo em SMW_config.ini [video] Renderer (o jogo le) e na linha NewRenderer do config.ini. Sem escolha de API grafica (removida).
- Netplay: um unico card "Netplay" que conecta direto ao servidor fixo ws://thomas.proxy.rlwy.net:51215 (sem caixa de IP/porta; tools/apply_launcher_fixedserver.py). START_LOBBY_SERVER.bat removido do projeto e do pacote.
- Salas: minimo 2 jogadores de novo. Solo (1 jogador) virou card separado "Solo (1 Player)" na tela de modos (maquina co-op completa, sem rede).
- Ajustes: categoria EXCOOP com "Fundo das nametags" (SMW_config.ini [coop] NameTagBackground; tools/apply_launcher_excoopsettings.py). Beta sem Mods: botao Mods e resumo de mods do lobby escondidos.
- Nametags: agora ate 8 (antes cortava em 4).
- HUD: caixas de reserva numa grade unica (uma linha se couber ao lado do TIME, senao 4 por linha em 2 linhas); contador de estrelas segue as caixas.

## v148 (base v146; a v147 foi descartada, o servidor foi corrigido direto no GitHub)
- Crash "Native co-op attempted to transfer an owned carried sprite" (2 jogadores, frame ~2376 nos dois lados): quando outro jogador pega um sprite que o dono anterior largou no mesmo frame, a posse agora passa para quem pegou em vez de abortar a partida (coop_simulation.c claim_carried).
- Jogador carregado nao monta no Yoshi (mount_target ignora jogadores carregados).
- Personagens da beta: so Mario, Luigi e Toad no launcher (tools/apply_launcher_threechars.py); qualquer outro valor salvo volta para Mario no jogo.

## v149
- Colisao entre jogadores: andar um de frente para o outro no chao nao conta mais como "pisar na cabeca" (o pisao agora exige o jogador de cima no ar e descendo). coop_simulation.c players_collide.
- Salas: limite de 4 jogadores na beta. A lista Max Players mostra 5..8 em cinza (desativados), preparado para depois (tools/apply_launcher_max4.py).

## v150
- Assets de Wario, Waluigi e Yoshi (personagem) removidos (assets/*.bin e copia do BUILD). So Mario, Luigi e Toad.

## v151
- Chave (sprite 0x80) sumindo: hipotese: se a rotina do sprite falhava uma vez, o tipo inteiro entrava na lista de bloqueio para sempre e TODAS as chaves eram apagadas (coop_simulation.c run_normal_sprite). Chave, Yoshi e ovos/bebes agora so sao pulados naquele frame (estado restaurado), nunca apagados nem bloqueados. Na build Debug aparece "[coop] protected sprite 80 failed, kept".
