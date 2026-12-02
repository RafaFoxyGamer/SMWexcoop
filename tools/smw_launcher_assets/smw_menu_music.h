/* SMW EXCOOP: launcher background music. Plays .wav files the PLAYER puts in a "music" folder (no bundled game audio). */
#ifndef SMW_MENU_MUSIC_H
#define SMW_MENU_MUSIC_H
#ifndef SMW_LAUNCHER_CFG_DEFINED
#define SMW_LAUNCHER_CFG_DEFINED
// SMW_config.ini in the user-data folder ([section] / key = value) - same format as smw_userdata.c.
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>
namespace smw_cfg {
struct Ent { std::string sec, key, val; };
inline std::string Dir() { const char* d = std::getenv("SMW_EXCOOP_USERDATA_DIR"); return (d && d[0]) ? std::string(d) : std::string(); }
inline std::string File() { std::string d = Dir(); return d.empty() ? std::string("SMW_config.ini") : d + "/SMW_config.ini"; }
inline std::vector<Ent> Load() {
    std::vector<Ent> v; std::string sec;
    FILE* f = std::fopen(File().c_str(), "rb"); if (!f) return v;
    char line[400];
    while (std::fgets(line, sizeof(line), f)) {
        std::string l(line);
        while (!l.empty() && (l.back() == '\r' || l.back() == '\n' || l.back() == ' ')) l.pop_back();
        size_t a = l.find_first_not_of(' '); if (a == std::string::npos) continue; l = l.substr(a);
        if (l[0] == ';' || l[0] == '#') continue;
        if (l[0] == '[') { size_t q = l.find(']'); if (q != std::string::npos) sec = l.substr(1, q - 1); continue; }
        size_t eq = l.find('='); if (eq == std::string::npos) continue;
        std::string k = l.substr(0, eq), val = l.substr(eq + 1);
        while (!k.empty() && k.back() == ' ') k.pop_back();
        size_t b = val.find_first_not_of(' '); val = (b == std::string::npos) ? std::string() : val.substr(b);
        v.push_back({sec, k, val});
    }
    std::fclose(f); return v;
}
inline bool Get(const char* sec, const char* key, std::string& out) {
    for (auto& e : Load()) if (e.sec == sec && e.key == key) { out = e.val; return true; }
    return false;
}
inline bool Set(const char* sec, const char* key, const std::string& val) {
    std::vector<Ent> v = Load(); bool found = false;
    for (auto& e : v) if (e.sec == sec && e.key == key) { e.val = val; found = true; }
    if (!found) v.push_back({sec, key, val});
    FILE* f = std::fopen(File().c_str(), "wb"); if (!f) return false;
    std::fputs("; SMW EXCOOP settings (edited by the launcher and the game)\r\n", f);
    for (size_t i = 0; i < v.size(); i++) {
        bool first = true; for (size_t j = 0; j < i; j++) if (v[j].sec == v[i].sec) first = false;
        if (!first) continue;
        std::fprintf(f, "\r\n[%s]\r\n", v[i].sec.c_str());
        for (auto& e : v) if (e.sec == v[i].sec) std::fprintf(f, "%s = %s\r\n", e.key.c_str(), e.val.c_str());
    }
    return std::fclose(f) == 0;
}
}  // namespace smw_cfg
#endif
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <string>
#include <vector>

namespace smwmusic {
struct State {
    std::vector<std::string> files;     /* full paths */
    std::string current;                /* full path playing, "" = off */
    std::string want;                   /* file name from music.ini */
    int volume = 60;
    bool scanned = false, prefs = false;
    uint8_t* buf = nullptr; Uint32 len = 0; SDL_AudioSpec spec{};
#if defined(LNG_SDL3)
    SDL_AudioStream* stream = nullptr;
#else
    SDL_AudioDeviceID dev = 0; Uint32 pos = 0;
#endif
};
inline State& S() { static State s; return s; }

inline std::string MusicDir() { std::string d = smw_cfg::Dir(); return d.empty() ? std::string("music") : d + "/music"; }
inline void LoadPrefs() {
    State& s = S(); if (s.prefs) return; s.prefs = true;
    std::string v;
    if (smw_cfg::Get("music", "volume", v)) s.volume = std::max(0, std::min(100, atoi(v.c_str())));
    if (smw_cfg::Get("music", "track", v)) s.want = v;
}
inline void SavePrefs() {
    State& s = S();
    std::string t = s.current.empty() ? "" : std::filesystem::path(s.current).filename().string();
    smw_cfg::Set("music", "track", t);
    smw_cfg::Set("music", "volume", std::to_string(s.volume));
}
inline void Scan() {
    State& s = S(); s.scanned = true; s.files.clear();
    std::string md = MusicDir();
    std::error_code mkec; std::filesystem::create_directories(md, mkec);
    std::vector<std::string> legacy = { "music" };
    if (const char* b = SDL_GetBasePath()) legacy.push_back(std::string(b) + "music");
    if (md != "music") {          // one-time: bring .wav files from the old folders into AppData (copy if absent)
        for (auto& d : legacy) {
            std::error_code ec;
            for (auto& e : std::filesystem::directory_iterator(d, ec)) {
                if (!e.is_regular_file() || e.path().extension() != ".wav") continue;
                std::filesystem::path dst = std::filesystem::path(md) / e.path().filename();
                std::error_code cec; if (!std::filesystem::exists(dst)) std::filesystem::copy_file(e.path(), dst, cec);
            }
        }
    }
    std::vector<std::string> dirs = { md };
    for (auto& d : dirs) {
        std::error_code ec;
        for (auto& e : std::filesystem::directory_iterator(d, ec)) {
            if (!e.is_regular_file()) continue;
            std::string ext = e.path().extension().string();
            for (auto& ch : ext) ch = (char)tolower((unsigned char)ch);
            if (ext == ".wav") s.files.push_back(e.path().string());
        }
    }
    std::sort(s.files.begin(), s.files.end());
    s.files.erase(std::unique(s.files.begin(), s.files.end()), s.files.end());
}
#if !defined(LNG_SDL3)
inline void Callback(void*, Uint8* out, int n) {
    State& s = S(); SDL_memset(out, 0, n);
    if (!s.buf || !s.len) return;
    int done = 0;
    while (done < n) {
        Uint32 k = std::min<Uint32>((Uint32)(n - done), s.len - s.pos);
        SDL_MixAudioFormat(out + done, s.buf + s.pos, s.spec.format, k, s.volume * SDL_MIX_MAXVOLUME / 100);
        s.pos = (s.pos + k) % s.len; done += (int)k;
    }
}
#endif
inline void Stop() {
    State& s = S();
#if defined(LNG_SDL3)
    if (s.stream) { SDL_DestroyAudioStream(s.stream); s.stream = nullptr; }
    if (s.buf) { SDL_free(s.buf); s.buf = nullptr; }
#else
    if (s.dev) { SDL_CloseAudioDevice(s.dev); s.dev = 0; }
    if (s.buf) { SDL_FreeWAV(s.buf); s.buf = nullptr; }
    s.pos = 0;
#endif
    s.len = 0; s.current.clear();
}
inline bool Play(const std::string& path) {
    State& s = S(); Stop();
    if (!SDL_WasInit(SDL_INIT_AUDIO)) SDL_InitSubSystem(SDL_INIT_AUDIO);
#if defined(LNG_SDL3)
    if (!SDL_LoadWAV(path.c_str(), &s.spec, &s.buf, &s.len)) return false;
    {   // Any WAV (8/16/24/32-bit, float, ADPCM) -> 32-bit float, then keep the peak below clipping.
        SDL_AudioSpec dst = s.spec; dst.format = SDL_AUDIO_F32;
        Uint8* conv = nullptr; int convlen = 0;
        if (s.spec.format != SDL_AUDIO_F32 && SDL_ConvertAudioSamples(&s.spec, s.buf, (int)s.len, &dst, &conv, &convlen) && conv) {
            SDL_free(s.buf); s.buf = conv; s.len = (Uint32)convlen; s.spec = dst;
        }
        if (s.spec.format == SDL_AUDIO_F32) {
            float* f = reinterpret_cast<float*>(s.buf); size_t n = s.len / sizeof(float);
            float peak = 0.0f;
            for (size_t i = 0; i < n; ++i) { if (f[i] != f[i]) f[i] = 0.0f; float a2 = f[i] < 0 ? -f[i] : f[i]; if (a2 > peak) peak = a2; }
            const float target = 0.6f;   // headroom: loud masters no longer crackle
            float k = peak > target ? target / peak : 1.0f;
            for (size_t i = 0; i < n; ++i) { float v = f[i] * k; f[i] = v > 1.0f ? 1.0f : (v < -1.0f ? -1.0f : v); }
        }
    }
    s.stream = SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &s.spec, nullptr, nullptr);
    if (!s.stream) { SDL_free(s.buf); s.buf = nullptr; return false; }
    SDL_SetAudioStreamGain(s.stream, s.volume / 100.0f);
    SDL_ResumeAudioStreamDevice(s.stream);
#else
    if (!SDL_LoadWAV(path.c_str(), &s.spec, &s.buf, &s.len)) return false;
    SDL_AudioSpec want = s.spec, have; want.callback = Callback; want.userdata = nullptr;
    s.dev = SDL_OpenAudioDevice(nullptr, 0, &want, &have, 0);
    if (!s.dev) { SDL_FreeWAV(s.buf); s.buf = nullptr; return false; }
    SDL_PauseAudioDevice(s.dev, 0);
#endif
    s.current = path; return true;
}
/* Called every frame: first call starts the saved track; SDL3 keeps the stream fed (loop). */
inline void Tick() {
    State& s = S();
    if (!s.scanned) { Scan(); LoadPrefs();
        if (!s.want.empty()) for (auto& f : s.files) if (std::filesystem::path(f).filename().string() == s.want) { Play(f); break; } }
#if defined(LNG_SDL3)
    if (s.stream && s.buf && s.len && SDL_GetAudioStreamQueued(s.stream) < (int)s.len)
        SDL_PutAudioStreamData(s.stream, s.buf, (int)s.len);
#endif
}
inline void SetVolume(int v) {
    State& s = S(); s.volume = v;
#if defined(LNG_SDL3)
    if (s.stream) SDL_SetAudioStreamGain(s.stream, v / 100.0f);
#endif
}
inline void Shutdown() {
    Stop();
    if (SDL_WasInit(SDL_INIT_AUDIO)) SDL_QuitSubSystem(SDL_INIT_AUDIO);
}
}  /* namespace smwmusic */
#endif
