#!/usr/bin/env python3
"""SMW EXCOOP: language support (English / Portugues-BR) for the launcher.
 - header-only translator hooked into Dear ImGui (ImFont::RenderText, CalcTextSizeA, ImGui::TextV)
 - accents in the pixel font, first-run language prompt, LANGUAGE selector in the Menu tab
Usage: python tools/apply_launcher_i18n.py <recomp-ui>   (run after apply_launcher_menulist.py; idempotent)"""
import re, shutil, sys
from pathlib import Path

MARK = "SMW_EXCOOP_I18N"

PROMPT = r'''
/* SMW_EXCOOP_I18N: first-run language prompt (modal, in front of everything). */
static void smw_lang_prompt() {
    if (smw_i18n::HasChoice()) return;
    static bool s_opened = false;
    if (!s_opened) { ImGui::OpenPopup("Language / Idioma"); s_opened = true; }
    const ImVec2 ds = ImGui::GetIO().DisplaySize;
    ImGui::SetNextWindowPos(ImVec2(ds.x * 0.5f, ds.y * 0.5f), ImGuiCond_Always, ImVec2(0.5f, 0.5f));
    if (ImGui::BeginPopupModal("Language / Idioma", nullptr,
                               ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoMove | ImGuiWindowFlags_NoSavedSettings)) {
        ImGui::TextUnformatted("Which language do you want to use?");
        ImGui::TextUnformatted("Qual idioma voc\303\252 quer usar?");
        ImGui::Dummy(ImVec2(0, px(10)));
        static int s_pick = -1;
        if (ImGui::RadioButton("English", s_pick == 0)) s_pick = 0;
        ImGui::Dummy(ImVec2(0, px(4)));
        if (ImGui::RadioButton("Portugu\303\252s (Brasil)", s_pick == 1)) s_pick = 1;
        ImGui::Dummy(ImVec2(0, px(10)));
        if (s_pick < 0) ImGui::BeginDisabled();
        if (ImGui::Button("OK / Confirmar", ImVec2(px(300), px(40)))) { smw_i18n::SetLang(s_pick); ImGui::CloseCurrentPopup(); }
        if (s_pick < 0) ImGui::EndDisabled();
        ImGui::Dummy(ImVec2(0, px(6)));
        ImGui::TextUnformatted("You can change it later: Menu > Language");
        ImGui::TextUnformatted("Depois voc\303\252 muda em: Menu > Idioma");
        ImGui::EndPopup();
    }
}

'''

LANG_SEL = r'''    eyebrow("LANGUAGE");   // SMW_EXCOOP_I18N
    {
        static const char* const kLangNames[2] = { "English", "Portugu\303\252s (Brasil)" };
        const int cur_lang = smw_i18n::Lang();
        ImGui::SetNextItemWidth(px(260));
        if (ImGui::BeginCombo("##smw_lang", kLangNames[cur_lang])) {
            for (int k = 0; k < 2; ++k)
                if (ImGui::Selectable(kLangNames[k], cur_lang == k)) smw_i18n::SetLang(k);
            ImGui::EndCombo();
        }
    }
    ImGui::Dummy(ImVec2(0, px(10)));
'''


def rw(f, fn):
    raw = f.read_bytes().decode("utf-8")
    crlf = raw.count("\r\n") > raw.count("\n") / 2
    g = fn(raw.replace("\r\n", "\n"))
    if g != raw.replace("\r\n", "\n"):
        f.write_bytes((g.replace("\n", "\r\n") if crlf else g).encode("utf-8"))
        return True
    return False


def patch(root):
    here = Path(__file__).resolve().parent
    imgui = root / "src/third_party/imgui"
    ui = root / "src/common/backends/imgui/launcher_imgui.cpp"
    draw, widgets = imgui / "imgui_draw.cpp", imgui / "imgui_widgets.cpp"
    for f in (draw, widgets, ui):
        if not f.is_file():
            raise SystemExit("apply_launcher_i18n: missing %s" % f)
    for n in ("smw_launcher_i18n.h", "smw_i18n_pt.inc"):
        shutil.copyfile(here / "smw_launcher_assets" / n, imgui / n)

    def fdraw(s):
        if MARK in s:
            return s
        s = s.replace('#include "imgui_internal.h"', '#include "imgui_internal.h"\n#include "smw_launcher_i18n.h"   // SMW_EXCOOP_I18N', 1)
        a = "    if (!text_end)\n        text_end = text_begin + ImStrlen(text_begin); // ImGui:: functions generally already provides a valid text_end, so this is merely to handle direct calls.\n"
        assert s.count(a) == 1, "RenderText anchor"
        s = s.replace(a, a + "    smw_i18n::Text(text_begin, text_end);   // SMW_EXCOOP_I18N\n", 1)
        b = "    if (!text_end)\n        text_end = text_begin + ImStrlen(text_begin); // FIXME-OPT: Need to avoid this.\n"
        i = s.index("ImVec2 ImFont::CalcTextSizeA(")
        j = s.index(b, i)
        s = s[:j] + b + "    if (!remaining) smw_i18n::Text(text_begin, text_end);   // SMW_EXCOOP_I18N\n" + s[j + len(b):]
        return s

    def fwid(s):
        if MARK in s:
            return s
        s = s.replace('#include "imgui_internal.h"', '#include "imgui_internal.h"\n#include "smw_launcher_i18n.h"   // SMW_EXCOOP_I18N', 1)
        a = "    const char* text, *text_end;\n    ImFormatStringToTempBufferV(&text, &text_end, fmt, args);\n    TextEx(text, text_end, ImGuiTextFlags_NoWidthForLargeClippedText);"
        assert s.count(a) == 1, "TextV anchor"
        s = s.replace(a, "    fmt = smw_i18n::Fmt(fmt);   // SMW_EXCOOP_I18N\n" + a, 1)
        return s

    def fui(s):
        s = re.sub(r"(static const ImWchar kPixBase\[\] = \{ 0x0020, 0x007E,)( 0 \};)", r"\1 0x00A0, 0x00FF,\2", s)
        s = re.sub(r"(static const ImWchar kPixRanges\[\] = \{ 0x0020, 0x007E,)( 0 \};)", r"\1 0x00A0, 0x00FF,\2", s)
        if MARK in s:
            return s
        s = s.replace('#include "smw_menu_music.h"   // SMW_EXCOOP_MENU',
                      '#include "smw_menu_music.h"   // SMW_EXCOOP_MENU\n#include "smw_launcher_i18n.h"   // SMW_EXCOOP_I18N', 1)
        assert "smw_launcher_i18n.h" in s, "include anchor"
        k = s.index("/* SMW_EXCOOP_MENU: the \"Menu\" tab")
        s = s[:k] + PROMPT + s[k:]
        a = '    (void)m;\n    eyebrow("THEME");'
        assert s.count(a) == 1, "menu page anchor"
        s = s.replace(a, '    (void)m;\n' + LANG_SEL + '    eyebrow("THEME");', 1)
        b = "    smw_chat_poll();  // SMW_PC_PORT_CHAT\n    smwmusic::Tick();\n"
        assert s.count(b) == 1, "frame anchor"
        s = s.replace(b, b + "    smw_lang_prompt();   // SMW_EXCOOP_I18N\n", 1)
        return s

    ch = rw(draw, fdraw)
    ch |= rw(widgets, fwid)
    ch |= rw(ui, fui)
    for f in (draw, widgets, ui):   # migrate trees patched before the header was renamed
        t = f.read_text(encoding="utf-8", errors="surrogateescape")
        if '#include "smw_i18n.h"' in t:
            f.write_bytes(t.replace('#include "smw_i18n.h"', '#include "smw_launcher_i18n.h"').encode("utf-8", "surrogateescape")); ch = True
    t = ui.read_bytes().decode("utf-8", "surrogateescape")   # migrate the old button prompt to the quiz-style one
    if "static void smw_lang_prompt() {" in t:
        i = t.index("static void smw_lang_prompt() {")
        j = t.index("\n}\n", i) + 3
        k0 = PROMPT.index("static void smw_lang_prompt() {")
        k1 = PROMPT.index("\n}\n", k0) + 3
        if t[i:j] != PROMPT[k0:k1]:
            ui.write_bytes((t[:i] + PROMPT[k0:k1] + t[j:]).encode("utf-8", "surrogateescape")); ch = True
    print("apply_launcher_i18n: applied." if ch else "apply_launcher_i18n: nothing to change.")


if __name__ == "__main__":
    patch(Path(sys.argv[1]))
