/*
 * smw_userdata.c - SMW_EXCOOP player-data location (see smw_userdata.h).
 */
#include "smw_userdata.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>

#ifdef _WIN32
#  define WIN32_LEAN_AND_MEAN
#  include <windows.h>
#  include <shlobj.h>
#  include <direct.h>
#  ifdef _MSC_VER
#    pragma comment(lib, "shell32.lib")
#  endif
#  define SU_MKDIR(p) _mkdir(p)
#else
#  include <dirent.h>
#  include <unistd.h>
#  define SU_MKDIR(p) mkdir((p), 0755)
#endif

#define SU_PATH 1024

static char s_dir[SU_PATH];
static char s_saves[SU_PATH];
static char s_mods[SU_PATH];
static char s_notice[512];
static int  s_state; /* 0 = not initialised, 1 = initialised */
static int  s_result = -1;

/* ---- small helpers ----------------------------------------------------- */

static void to_slashes(char *p) {
    for (; *p; ++p) if (*p == '\\') *p = '/';
}

static void trim_trailing_slash(char *p) {
    size_t n = strlen(p);
    while (n > 1 && p[n - 1] == '/') p[--n] = '\0';
}

static int is_dir(const char *p) {
    struct stat st;
    return stat(p, &st) == 0 && (st.st_mode & S_IFMT) == S_IFDIR;
}

static int exists(const char *p) {
    struct stat st;
    return stat(p, &st) == 0;
}

/* mkdir -p. Returns 1 when the directory exists afterwards. */
static int make_dirs(const char *path) {
    char tmp[SU_PATH];
    size_t n = strlen(path);
    if (n == 0 || n >= sizeof(tmp)) return 0;
    memcpy(tmp, path, n + 1);
    for (size_t i = 1; i < n; ++i) {
        if (tmp[i] != '/') continue;
        if (i == 2 && tmp[1] == ':') continue; /* "C:/" */
        tmp[i] = '\0';
        if (!is_dir(tmp)) SU_MKDIR(tmp);
        tmp[i] = '/';
    }
    if (!is_dir(tmp)) SU_MKDIR(tmp);
    return is_dir(tmp);
}

/* Probe by creating a file: access(W_OK) is unreliable on Windows. */
static int dir_writable(const char *dir) {
    char probe[SU_PATH];
    if (snprintf(probe, sizeof(probe), "%s/.smw_write_probe", dir) >= (int)sizeof(probe))
        return 0;
    FILE *f = fopen(probe, "wb");
    if (!f) return 0;
    fclose(f);
    remove(probe);
    return 1;
}

/* Copy one file. Never overwrites: fails when dst exists. */
static int copy_file_if_absent(const char *src, const char *dst) {
    if (exists(dst)) return 0;
    FILE *in = fopen(src, "rb");
    if (!in) return 0;
    FILE *out = fopen(dst, "wb");
    if (!out) { fclose(in); return 0; }
    char buf[65536];
    size_t n;
    int ok = 1;
    while ((n = fread(buf, 1, sizeof(buf), in)) > 0)
        if (fwrite(buf, 1, n, out) != n) { ok = 0; break; }
    fclose(in);
    if (fclose(out) != 0) ok = 0;
    if (!ok) remove(dst); /* only ever removes the partial file we just made */
    return ok;
}

static long file_size(const char *p) {
    struct stat st;
    return stat(p, &st) == 0 ? (long)st.st_size : -1;
}

/* Directory listing, one name at a time, '.' and '..' excluded. */
typedef void (*EntryFn)(const char *dir, const char *name, void *ctx);

static void for_each_entry(const char *dir, EntryFn fn, void *ctx) {
#ifdef _WIN32
    char pat[SU_PATH];
    if (snprintf(pat, sizeof(pat), "%s/*", dir) >= (int)sizeof(pat)) return;
    WIN32_FIND_DATAA fd;
    HANDLE h = FindFirstFileA(pat, &fd);
    if (h == INVALID_HANDLE_VALUE) return;
    do {
        if (!strcmp(fd.cFileName, ".") || !strcmp(fd.cFileName, "..")) continue;
        fn(dir, fd.cFileName, ctx);
    } while (FindNextFileA(h, &fd));
    FindClose(h);
#else
    DIR *d = opendir(dir);
    if (!d) return;
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
        fn(dir, e->d_name, ctx);
    }
    closedir(d);
#endif
}

typedef struct {
    const char *dst_root;
    int overwrite_if_size_differs; /* program-owned files only, never saves */
    int skip_multiplayer;
    const char *src_root;
} CopyCtx;

static void copy_tree_entry(const char *dir, const char *name, void *vctx);

static void copy_tree(const char *src, const char *dst, const CopyCtx *base) {
    if (!make_dirs(dst)) return;
    CopyCtx c = *base;
    c.src_root = src;
    c.dst_root = dst;
    for_each_entry(src, copy_tree_entry, &c);
}

static int is_multiplayer_name(const char *name) {
    return strstr(name, "native-coop") || strstr(name, "netplay") ||
           strstr(name, "multiplayer");
}

static void copy_tree_entry(const char *dir, const char *name, void *vctx) {
    const CopyCtx *c = (const CopyCtx *)vctx;
    char s[SU_PATH], d[SU_PATH];
    if (snprintf(s, sizeof(s), "%s/%s", dir, name) >= (int)sizeof(s)) return;
    if (snprintf(d, sizeof(d), "%s/%s", c->dst_root, name) >= (int)sizeof(d)) return;
    if (c->skip_multiplayer && is_multiplayer_name(name)) return;
    if (is_dir(s)) {
        copy_tree(s, d, c);
        return;
    }
    if (c->overwrite_if_size_differs && exists(d) && file_size(s) != file_size(d)) {
        /* Preloaded catalog files are program data, not player data. */
        remove(d);
    }
    copy_file_if_absent(s, d);
}

/* ---- location ---------------------------------------------------------- */

#ifdef _WIN32
/* Convert a wide path to the ANSI code page the rest of the code base uses
 * with fopen(). A name that is not representable (non-ASCII user name) goes
 * through its 8.3 short path, which is always ASCII. */
static int wide_to_ansi_path(const wchar_t *w, char *out, size_t cap) {
    wchar_t shortw[SU_PATH];
    const wchar_t *use = w;
    int ascii = 1;
    for (const wchar_t *p = w; *p; ++p) if (*p > 127) { ascii = 0; break; }
    if (!ascii) {
        DWORD n = GetShortPathNameW(w, shortw, SU_PATH);
        if (n == 0 || n >= SU_PATH) return 0;
        use = shortw;
        for (const wchar_t *p = use; *p; ++p) if (*p > 127) return 0;
    }
    int n = WideCharToMultiByte(CP_ACP, 0, use, -1, out, (int)cap, NULL, NULL);
    return n > 0;
}

static int known_folder(int csidl, char *out, size_t cap) {
    wchar_t w[SU_PATH];
    if (SHGetFolderPathW(NULL, csidl | CSIDL_FLAG_CREATE, NULL, 0, w) != S_OK)
        return 0;
    return wide_to_ansi_path(w, out, cap);
}
#endif

/* Try base\SMW EXCOOP USERDATA. 1 when usable. */
static int try_base(const char *base) {
    char dir[SU_PATH], saves[SU_PATH];
    if (!base || !base[0]) return 0;
    if (snprintf(dir, sizeof(dir), "%s/" SMW_USERDATA_DIRNAME, base) >= (int)sizeof(dir))
        return 0;
    to_slashes(dir);
    trim_trailing_slash(dir);
    if (!make_dirs(dir) || !dir_writable(dir)) return 0;
    if (snprintf(saves, sizeof(saves), "%s/saves", dir) >= (int)sizeof(saves)) return 0;
#ifdef _WIN32
    /* The engine's save root buffer is 96 bytes. A long profile path falls
     * back to the 8.3 form of the directory, which is far shorter. */
    if (strlen(saves) > SMW_SAVE_ROOT_MAX) {
        char shortp[SU_PATH];
        DWORD n = GetShortPathNameA(dir, shortp, sizeof(shortp));
        if (n == 0 || n >= sizeof(shortp)) return 0;
        to_slashes(shortp);
        snprintf(dir, sizeof(dir), "%s", shortp);
        snprintf(saves, sizeof(saves), "%s/saves", dir);
    }
#endif
    if (strlen(saves) > SMW_SAVE_ROOT_MAX) return 0;
    if (!make_dirs(saves)) return 0;
    snprintf(s_dir, sizeof(s_dir), "%s", dir);
    snprintf(s_saves, sizeof(s_saves), "%s", saves);
    snprintf(s_mods, sizeof(s_mods), "%s/mods", dir);
    return make_dirs(s_mods);
}

static void get_env_path(const char *name, char *out, size_t cap) {
    const char *v = getenv(name);
    out[0] = '\0';
    if (v && v[0] && strlen(v) < cap) snprintf(out, cap, "%s", v);
}

static void export_dir_env(void) {   /* the launcher (C++) finds the same folder through this */
    if (!s_dir[0]) return;
#ifdef SMW_NO_CONSOLE
#  define SMW_VERLABEL "Beta"
#else
#  define SMW_VERLABEL "Beta (Debug)"
#endif
#ifdef _WIN32
    _putenv_s("SMW_EXCOOP_VERSION_LABEL", SMW_VERLABEL);
    _putenv_s("SMW_EXCOOP_USERDATA_DIR", s_dir);
#else
    setenv("SMW_EXCOOP_VERSION_LABEL", SMW_VERLABEL, 1);
    setenv("SMW_EXCOOP_USERDATA_DIR", s_dir, 1);
#endif
}

static int SmwUserData_InitImpl(void);
int SmwUserData_Init(void) {
    if (s_state) return s_result;
    int r = SmwUserData_InitImpl();
    export_dir_env();
    return r;
}

static int SmwUserData_InitImpl(void) {
    s_state = 1;
    s_notice[0] = '\0';
    char base[SU_PATH];

    /* 1. %APPDATA% (Roaming). */
    base[0] = '\0';
#ifdef _WIN32
    if (!known_folder(CSIDL_APPDATA, base, sizeof(base)))
        get_env_path("APPDATA", base, sizeof(base));
#else
    get_env_path("APPDATA", base, sizeof(base)); /* tests / non-Windows dev */
#endif
    if (try_base(base)) return s_result = 1;

    /* 2. Fallbacks that are still outside the installation directory. */
    static const char *const kEnv[] = { "LOCALAPPDATA", "USERPROFILE", "TEMP" };
    for (size_t i = 0; i < sizeof(kEnv) / sizeof(kEnv[0]); ++i) {
        get_env_path(kEnv[i], base, sizeof(base));
        if (try_base(base)) {
            snprintf(s_notice, sizeof(s_notice),
                     "A pasta AppData\\Roaming n\xC3\xA3o est\xC3\xA1 dispon\xC3\xADvel. "
                     "Seus dados foram guardados em: %s", s_dir);
            fprintf(stderr, "[userdata] %s\n", s_notice);
            return s_result = 0;
        }
    }
    snprintf(s_notice, sizeof(s_notice),
             "N\xC3\xA3o foi poss\xC3\xADvel criar uma pasta de dados grav\xC3\xA1vel "
             "(AppData, LocalAppData, perfil ou Temp). Salvamentos e "
             "configura\xC3\xA7\xC3\xB5" "es ficar\xC3\xA3o na pasta do programa nesta sess\xC3\xA3o.");
    fprintf(stderr, "[userdata] %s\n", s_notice);
    return s_result = -1;
}

const char *SmwUserData_Dir(void)      { return s_dir; }
const char *SmwUserData_SavesDir(void) { return s_saves; }
const char *SmwUserData_ModsDir(void)  { return s_mods; }
const char *SmwUserData_Notice(void)   { return s_notice[0] ? s_notice : NULL; }

int SmwUserData_Path(const char *leaf, char *out, size_t cap) {
    if (!s_dir[0] || !leaf || !out || !cap) return 0;
    return snprintf(out, cap, "%s/%s", s_dir, leaf) < (int)cap;
}

/* ---- migration --------------------------------------------------------- */

typedef struct { const char *exe_dir; } MigCtx;

static void migrate_saves_entry(const char *dir, const char *name, void *vctx) {
    (void)vctx;
    char s[SU_PATH], d[SU_PATH];
    if (is_multiplayer_name(name)) return; /* co-op / netplay namespaces */
    if (snprintf(s, sizeof(s), "%s/%s", dir, name) >= (int)sizeof(s)) return;
    if (snprintf(d, sizeof(d), "%s/%s", s_saves, name) >= (int)sizeof(d)) return;
    if (is_dir(s)) {
        CopyCtx c = { 0 };
        c.skip_multiplayer = 1;
        copy_tree(s, d, &c);
    } else {
        copy_file_if_absent(s, d);
    }
}

void SmwUserData_MigrateLegacy(const char *exe_dir) {
    char marker[SU_PATH], s[SU_PATH], d[SU_PATH], old_saves[SU_PATH];
    if (!s_dir[0] || !exe_dir || !exe_dir[0]) return;
    if (snprintf(marker, sizeof(marker), "%s/.migrated_v1", s_dir) >= (int)sizeof(marker))
        return;
    if (exists(marker)) return; /* once: a save the player deleted must stay deleted */

    char exe[SU_PATH];
    snprintf(exe, sizeof(exe), "%s", exe_dir);
    to_slashes(exe);
    trim_trailing_slash(exe);

    static const char *const kFiles[] = { "config.ini", "keybinds.ini", "rom.cfg" };
    for (size_t i = 0; i < sizeof(kFiles) / sizeof(kFiles[0]); ++i) {
        snprintf(s, sizeof(s), "%s/%s", exe, kFiles[i]);
        snprintf(d, sizeof(d), "%s/%s", s_dir, kFiles[i]);
        if (exists(s) && copy_file_if_absent(s, d))
            fprintf(stderr, "[userdata] migrated %s\n", kFiles[i]);
    }

    snprintf(old_saves, sizeof(old_saves), "%s/saves", exe);
    if (is_dir(old_saves) && strcmp(old_saves, s_saves) != 0) {
        MigCtx m = { exe };
        for_each_entry(old_saves, migrate_saves_entry, &m);
        fprintf(stderr, "[userdata] migrated saves/ from the install folder\n");
    }

    snprintf(s, sizeof(s), "%s/mods/preloaded/state.toml", exe);
    snprintf(d, sizeof(d), "%s/state.toml", s_mods);
    if (exists(s) && copy_file_if_absent(s, d))
        fprintf(stderr, "[userdata] migrated mod state\n");

    FILE *f = fopen(marker, "wb");
    if (f) { fputs("1\n", f); fclose(f); }
}

static void rm_tree_entry(const char *dir, const char *name, void *ctx);
static void rm_tree(const char *path) {
    for_each_entry(path, rm_tree_entry, NULL);
#ifdef _WIN32
    RemoveDirectoryA(path);
#else
    rmdir(path);
#endif
}
static void rm_tree_entry(const char *dir, const char *name, void *ctx) {
    (void)ctx;
    char p[SU_PATH];
    if (snprintf(p, sizeof(p), "%s/%s", dir, name) >= (int)sizeof(p)) return;
    if (is_dir(p)) rm_tree(p); else remove(p);
}
static void purge_native_coop_entry(const char *dir, const char *name, void *ctx) {
    (void)ctx;
    char p[SU_PATH];
    if (!strstr(name, "native-coop") && !strstr(name, "captain-falcon") && !strstr(name, "enhancement.widescreen")) return;
    if (snprintf(p, sizeof(p), "%s/%s", dir, name) >= (int)sizeof(p)) return;
    if (is_dir(p)) rm_tree(p);
}

void SmwUserData_SyncPreloadedMods(const char *exe_dir) {
    char src[SU_PATH], dst[SU_PATH];
    if (!s_mods[0] || !exe_dir) return;
    /* Co-op is built in now: drop the old mod package copied by earlier builds. */
    { char old[SU_PATH]; snprintf(old, sizeof(old), "%s/packages", s_mods); for_each_entry(old, purge_native_coop_entry, NULL); }
    if (snprintf(src, sizeof(src), "%s/mods/preloaded/packages", exe_dir) >= (int)sizeof(src))
        return;
    to_slashes(src);
    if (!is_dir(src)) return;
    snprintf(dst, sizeof(dst), "%s/packages", s_mods);
    CopyCtx c = { 0 };
    c.overwrite_if_size_differs = 1;
    copy_tree(src, dst, &c);
}

/* ---- rom.cfg ----------------------------------------------------------- */

int SmwUserData_ReadRomCfg(char *out, size_t cap) {
    char p[SU_PATH];
    if (!out || !cap) return 0;
    out[0] = '\0';
    if (!SmwUserData_Path("rom.cfg", p, sizeof(p))) return 0;
    FILE *f = fopen(p, "r");
    if (!f) return 0;
    char *got = fgets(out, (int)cap, f);
    fclose(f);
    if (!got) { out[0] = '\0'; return 0; }
    size_t n = strlen(out);
    while (n && (out[n - 1] == '\n' || out[n - 1] == '\r')) out[--n] = '\0';
    return n != 0;
}

int SmwUserData_WriteRomCfg(const char *rom_path) {
    char p[SU_PATH];
    if (!rom_path || !rom_path[0]) return 0;
    if (!SmwUserData_Path("rom.cfg", p, sizeof(p))) return 0;
    FILE *f = fopen(p, "w");
    if (!f) return 0;
    int ok = fprintf(f, "%s\n", rom_path) >= 0;
    if (fclose(f) != 0) ok = 0;
    return ok;
}

/* ---- SMW_config.ini: one file for the port's own settings ([section] / key = value) ----
 * language, music, discord, lobby. (The engine's config.ini / keybinds.ini / character.ini keep their own formats.) */
#define CFG_MAX 64
typedef struct { char sec[24], key[32], val[300]; } CfgEnt;

static int cfg_load(CfgEnt *e) {
    char path[SU_PATH], line[400], sec[24] = "";
    int n = 0;
    if (!SmwUserData_Path("SMW_config.ini", path, sizeof(path))) return 0;
    FILE *f = fopen(path, "rb");
    if (!f) return 0;
    while (fgets(line, sizeof(line), f) && n < CFG_MAX) {
        char *p = line;
        size_t l = strlen(p);
        while (l && (p[l - 1] == '\r' || p[l - 1] == '\n' || p[l - 1] == ' ')) p[--l] = 0;
        while (*p == ' ') p++;
        if (*p == ';' || *p == '#' || !*p) continue;
        if (*p == '[') { char *q = strchr(p, ']'); if (q) { *q = 0; snprintf(sec, sizeof(sec), "%s", p + 1); } continue; }
        char *eq = strchr(p, '=');
        if (!eq) continue;
        *eq = 0;
        char *k = p, *v = eq + 1;
        size_t kl = strlen(k);
        while (kl && k[kl - 1] == ' ') k[--kl] = 0;
        while (*v == ' ') v++;
        snprintf(e[n].sec, sizeof(e[n].sec), "%s", sec);
        snprintf(e[n].key, sizeof(e[n].key), "%s", k);
        snprintf(e[n].val, sizeof(e[n].val), "%s", v);
        n++;
    }
    fclose(f);
    return n;
}

int SmwUserData_CfgGet(const char *section, const char *key, char *out, size_t cap) {
    CfgEnt e[CFG_MAX];
    int n = cfg_load(e);
    for (int i = 0; i < n; i++)
        if (!strcmp(e[i].sec, section) && !strcmp(e[i].key, key)) { snprintf(out, cap, "%s", e[i].val); return 1; }
    return 0;
}

int SmwUserData_CfgSet(const char *section, const char *key, const char *value) {
    CfgEnt e[CFG_MAX];
    char path[SU_PATH];
    int n = cfg_load(e), found = 0;
    for (int i = 0; i < n; i++)
        if (!strcmp(e[i].sec, section) && !strcmp(e[i].key, key)) { snprintf(e[i].val, sizeof(e[i].val), "%s", value); found = 1; }
    if (!found && n < CFG_MAX) {
        snprintf(e[n].sec, sizeof(e[n].sec), "%s", section);
        snprintf(e[n].key, sizeof(e[n].key), "%s", key);
        snprintf(e[n].val, sizeof(e[n].val), "%s", value);
        n++;
    }
    if (!SmwUserData_Path("SMW_config.ini", path, sizeof(path))) return 0;
    FILE *f = fopen(path, "wb");
    if (!f) return 0;
    fprintf(f, "; SMW EXCOOP settings (edited by the launcher and the game)\r\n");
    for (int s = 0; s < n; s++) {
        int first = 1;
        for (int j = 0; j < s; j++) if (!strcmp(e[j].sec, e[s].sec)) first = 0;
        if (!first) continue;
        fprintf(f, "\r\n[%s]\r\n", e[s].sec);
        for (int i = 0; i < n; i++)
            if (!strcmp(e[i].sec, e[s].sec)) fprintf(f, "%s = %s\r\n", e[i].key, e[i].val);
    }
    return fclose(f) == 0;
}

#include <time.h>
static unsigned long long mix64(unsigned long long z) {
    z += 0x9E3779B97F4A7C15ULL;
    z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ULL;
    z = (z ^ (z >> 27)) * 0x94D049BB133111EBULL;
    return z ^ (z >> 31);
}

int SmwUserData_NetplayId(char *out, size_t cap) {
    char v[40];
    if (!out || cap < 20) return 0;
    if (SmwUserData_CfgGet("netplay", "Netplay_ID", v, sizeof(v)) && strlen(v) == 16) {
        snprintf(out, cap, "%s", v); return 1;
    }
    int local = 0;
    unsigned long long a = (unsigned long long)time(NULL), b = (unsigned long long)clock();
    unsigned long long c = (unsigned long long)(size_t)&local, d = (unsigned long long)(size_t)out;
    unsigned long long r = mix64(a) ^ mix64(b + 1) ^ mix64(c + 2) ^ mix64(d + 3) ^ mix64((unsigned long long)rand());
#ifdef _WIN32
    { LARGE_INTEGER q; if (QueryPerformanceCounter(&q)) r ^= mix64((unsigned long long)q.QuadPart + 4); r ^= mix64((unsigned long long)GetCurrentProcessId() + 5); }
#else
    { FILE *u = fopen("/dev/urandom", "rb"); if (u) { unsigned long long x = 0; if (fread(&x, sizeof(x), 1, u) == 1) r ^= x; fclose(u); } }
#endif
    snprintf(out, cap, "%016llX", r);
    SmwUserData_CfgSet("netplay", "Netplay_ID", out);
    return 1;
}
