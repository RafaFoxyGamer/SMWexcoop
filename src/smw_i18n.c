#include "smw_i18n.h"
#include <stdio.h>
#include <string.h>
#include <time.h>
#include "smw_userdata.h"

static int g_lang;
static clock_t g_checked;
static int g_checked_once;

int SmwI18n_Lang(void) {
  clock_t now = clock();
  if (!g_checked_once || (now - g_checked) > CLOCKS_PER_SEC) {   /* the launcher can change it between matches */
    char b[16] = {0}, path[600];
    FILE *f = NULL;
    int got = SmwUserData_CfgGet("language", "lang", b, sizeof(b));
    if (!got && SmwUserData_Path("smw_language.txt", path, sizeof(path))) f = fopen(path, "rb");   /* older files */
    if (!got && !f) f = fopen("smw_language.txt", "rb");
    g_checked_once = 1; g_checked = now;
    g_lang = 0;
    if (f) { size_t n = fread(b, 1, sizeof(b) - 1, f); fclose(f); b[n] = 0; }
    if (!strncmp(b, "pt", 2)) g_lang = 1;
  }
  return g_lang;
}

static const struct { const char *en, *pt; } kPt[] = {
  {"Closing the game...", "Fechando o jogo..."},
  {"Commands:", "Comandos:"},
  {"/help - list all commands", "/ajuda - lista os comandos"},
  {"Players:", "Jogadores:"},
  {"No players found.", "Nenhum jogador encontrado."},
  {"/players - list the players and their IDs", "/jogadores - lista os jogadores e seus IDs"},
  {"Unknown command. Type /help.", "Comando desconhecido. Digite /ajuda."},
  {"Chat needs an online or LAN match. Commands: /help", "O chat precisa de partida online ou LAN. Comandos: /ajuda"},
  {"Waiting for the other player's chat link. Try again in a few seconds.", "Esperando a conexao de chat do outro jogador. Tente de novo em alguns segundos."},
  {"Chat unavailable (could not open the chat port).", "Chat indisponivel (nao foi possivel abrir a porta do chat)."},
  {"No messages yet.", "Nenhuma mensagem ainda."},
  {"SMW Co-op Netplay Connection Failed", "Falha na conex\303\243o do Netplay do SMW Co-op"},
  {"Online netplay could not start because ICE/NAT traversal is unavailable or failed to initialize.\n\nCheck the log and firewall settings, then rejoin the lobby and retry.",
   "O netplay online n\303\243o p\303\264de iniciar porque a travessia ICE/NAT est\303\241 indispon\303\255vel ou falhou ao iniciar.\n\nConfira o log e o firewall, depois entre na sala de novo e tente outra vez."},
  {"Netplay could not start (error %d).\n\nCheck the log, then rejoin the lobby and retry.",
   "O netplay n\303\243o p\303\264de iniciar (erro %d).\n\nConfira o log, depois entre na sala de novo e tente outra vez."},
  {"Could not establish an online connection to the other player within 30 seconds.\n\nAllow the game through the Windows firewall, make sure both players are still in the lobby, then rejoin and retry.",
   "N\303\243o foi poss\303\255vel estabelecer a conex\303\243o online com o outro jogador em 30 segundos.\n\nLibere o jogo no firewall do Windows, confira se os dois jogadores ainda est\303\243o na sala, depois entre de novo e tente outra vez."},
  {"Could not establish a direct connection to the other player within 30 seconds.\n\nCheck the lobby address, firewall, and that both players are still connected, then rejoin and retry.",
   "N\303\243o foi poss\303\255vel estabelecer a conex\303\243o direta com o outro jogador em 30 segundos.\n\nConfira o endere\303\247o da sala, o firewall e se os dois jogadores ainda est\303\243o conectados, depois entre de novo e tente outra vez."},
  {"The other player stopped responding.\n\nReturn to the lobby, rejoin the room, and try again.",
   "O outro jogador parou de responder.\n\nVolte \303\240 sala, entre de novo e tente outra vez."},
};

const char *SmwTr(const char *en) {
  size_t i;
  if (!en || SmwI18n_Lang() == 0) return en;
  for (i = 0; i < sizeof(kPt) / sizeof(kPt[0]); i++)
    if (!strcmp(kPt[i].en, en)) return kPt[i].pt;
  return en;
}

void SmwI18n_Ascii(const char *s, char *out, size_t n) {
  /* UTF-8 Latin-1 letters -> plain ASCII (the in-game overlay font has no accents) */
  static const char map[] = "AAAAAAACEEEEIIIIDNOOOOOxOUUUUYTsaaaaaaaceeeeiiiidnooooo/ouuuuyty";
  size_t o = 0;
  if (!out || !n) return;
  while (s && *s && o + 1 < n) {
    unsigned char c = (unsigned char)*s;
    if (c == 0xC3 && s[1]) { unsigned char d = (unsigned char)s[1]; out[o++] = (d >= 0x80 && d <= 0xBF) ? map[d - 0x80] : '?'; s += 2; }
    else if (c == 0xE2 && s[1] && s[2]) { out[o++] = '-'; s += 3; }
    else if (c >= 0x80) { s++; }
    else { out[o++] = (char)c; s++; }
  }
  out[o] = 0;
}
