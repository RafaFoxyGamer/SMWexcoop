// SMW_EXCOOP_I18N: runtime language for the launcher (English / Portugues-BR).
// Header-only. The language lives in "smw_language.txt" next to the game ("en" or "pt-BR").
// Text is translated where Dear ImGui draws and measures it (ImFont::RenderText / CalcTextSizeA)
// and where it formats Text() strings (ImGui::TextV), so every label in the launcher is covered
// by one table (smw_i18n_pt.inc). Anything without an entry simply stays in English.
#pragma once
#include <cstdio>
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
    if (FILE* f = std::fopen("smw_language.txt", "rb")) {
        char buf[32] = {0};
        size_t n = std::fread(buf, 1, sizeof(buf) - 1, f);
        std::fclose(f);
        buf[n] = 0;
        if (!std::strncmp(buf, "pt", 2)) { s.lang = 1; s.has_choice = true; }
        else if (!std::strncmp(buf, "en", 2)) { s.lang = 0; s.has_choice = true; }
    }
}

inline int Lang() { Load(); return S().lang; }
inline bool HasChoice() { Load(); return S().has_choice; }

inline void SetLang(int lang) {
    State& s = S();
    Load();
    s.lang = lang ? 1 : 0;
    s.has_choice = true;
    if (FILE* f = std::fopen("smw_language.txt", "wb")) {
        std::fputs(s.lang ? "pt-BR\n" : "en\n", f);
        std::fclose(f);
    }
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
