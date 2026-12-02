// SMW_EXCOOP_I18N: runtime language for the launcher (English / Portugues-BR).
// Header-only. The language lives in "smw_language.txt" in the user-data folder ("en" or "pt-BR").
// Text is translated where Dear ImGui draws and measures it (ImFont::RenderText / CalcTextSizeA)
// and where it formats Text() strings (ImGui::TextV), so every label in the launcher is covered
// by one table (smw_i18n_pt.inc). Anything without an entry simply stays in English.
#pragma once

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
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <unordered_map>

namespace smw_i18n {

struct Entry { const char* en; const char* pt; };

inline const Entry* Table(size_t* n) {
    static const Entry k[] = {
#include "smw_i18n_pt.inc"
    };
    *n = sizeof(k) / sizeof(k[0]);
    return k;
}

struct State {
    int lang = 0;          // 0 = English, 1 = Portugues (Brasil)
    bool has_choice = false;
    bool loaded = false;
    std::unordered_map<std::string, const char*> map;
};

inline State& S() { static State s; return s; }

inline void Load() {
    State& s = S();
    if (s.loaded) return;
    s.loaded = true;
    std::string v;
    if (!smw_cfg::Get("language", "lang", v)) {          // older location: smw_language.txt
        std::string old = smw_cfg::Dir().empty() ? std::string() : smw_cfg::Dir() + "/smw_language.txt";
        FILE* f = old.empty() ? nullptr : std::fopen(old.c_str(), "rb");
        if (!f) f = std::fopen("smw_language.txt", "rb");
        if (f) { char buf[32] = {0}; size_t n = std::fread(buf, 1, sizeof(buf) - 1, f); std::fclose(f); buf[n] = 0; v = buf; }
    }
    if (!v.compare(0, 2, "pt")) { s.lang = 1; s.has_choice = true; }
    else if (!v.compare(0, 2, "en")) { s.lang = 0; s.has_choice = true; }
}

inline int Lang() { Load(); return S().lang; }
inline bool HasChoice() { Load(); return S().has_choice; }

inline void SetLang(int lang) {
    State& s = S();
    Load();
    s.lang = lang ? 1 : 0;
    s.has_choice = true;
    smw_cfg::Set("language", "lang", s.lang ? "pt-BR" : "en");
}

inline void BuildMap() {
    State& s = S();
    if (!s.map.empty()) return;
    size_t n = 0;
    const Entry* t = Table(&n);
    s.map.reserve(n * 2);
    for (size_t i = 0; i < n; ++i) s.map[t[i].en] = t[i].pt;
}

// Exact lookup of a whole string; returns the translation or nullptr.
inline const char* Find(const char* b, const char* e) {
    State& s = S();
    BuildMap();
    thread_local std::string key;
    key.assign(b, (size_t)(e - b));
    auto it = s.map.find(key);
    return it == s.map.end() ? nullptr : it->second;
}

// For text that is drawn or measured: rewrites [b,e) to the translation when there is one.
inline void Text(const char*& b, const char*& e) {
    if (!b || Lang() == 0) return;
    if (!e) e = b + std::strlen(b);
    if (e - b < 2 || e - b > 400) return;
    if (const char* t = Find(b, e)) { b = t; e = t + std::strlen(t); }
}

// For printf-style formats (ImGui::Text("...%d...")): the translation keeps the same specifiers.
inline const char* Fmt(const char* fmt) {
    if (!fmt || Lang() == 0) return fmt;
    size_t len = std::strlen(fmt);
    if (len < 2 || len > 400) return fmt;
    const char* t = Find(fmt, fmt + len);
    return t ? t : fmt;
}

}  // namespace smw_i18n
