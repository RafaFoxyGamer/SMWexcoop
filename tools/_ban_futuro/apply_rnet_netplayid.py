#!/usr/bin/env python3
"""SMW EXCOOP: the lobby client sends its Netplay_ID (env SMW_NETPLAY_ID) in `hello`. Idempotent.
Usage: apply_rnet_netplayid.py <root>   (same root as apply_rnet_hubretry.py)"""
import sys, os
root = sys.argv[1] if len(sys.argv) > 1 else '.'
p = os.path.join(root, 'snesrecomp', 'lib', 'recomp-net', 'src', 'lobby', 'rnet_lobby_client.c')
if not os.path.exists(p):
    print('netplayid: lib not found, skipped'); sys.exit(0)
raw = open(p, 'rb').read().decode('utf-8', 'replace')
if 'SMW_EXCOOP_NETPLAYID' in raw:
    print('netplayid: already applied'); sys.exit(0)
nl = '\r\n' if '\r\n' in raw else '\n'
s = raw.replace('\r\n', '\n')
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b, 1)
rep('    const char *sess = rnet_account_session();\n    json_escape(g_lc.display_name, name_esc, sizeof(name_esc));',
    '    const char *sess = rnet_account_session();\n'
    '    char nid[96] = ""; /* SMW_EXCOOP_NETPLAYID */\n'
    '    {\n'
    '        const char *e = getenv("SMW_NETPLAY_ID");\n'
    '        size_t el = e ? strlen(e) : 0, k = 0;\n'
    '        for (; k < el; ++k) {\n'
    '            char ch = e[k];\n'
    '            if (!((ch >= \'0\' && ch <= \'9\') || (ch >= \'a\' && ch <= \'z\') || (ch >= \'A\' && ch <= \'Z\') || ch == \'-\' || ch == \'_\')) break;\n'
    '        }\n'
    '        if (el > 0 && el <= 64 && k == el) snprintf(nid, sizeof(nid), ",\\"netplay_id\\":\\"%s\\"", e);\n'
    '    }\n'
    '    json_escape(g_lc.display_name, name_esc, sizeof(name_esc));')
rep('"{\\"op\\":\\"hello\\",\\"display_name\\":\\"%s\\",\\"game_name\\":\\"%s\\","\n                 "\\"session\\":\\"%s\\"}",\n                 name_esc, game_esc, sess_esc);',
    '"{\\"op\\":\\"hello\\",\\"display_name\\":\\"%s\\",\\"game_name\\":\\"%s\\"%s,"\n                 "\\"session\\":\\"%s\\"}",\n                 name_esc, game_esc, nid, sess_esc);')
rep('"{\\"op\\":\\"hello\\",\\"display_name\\":\\"%s\\",\\"game_name\\":\\"%s\\"}",\n                 name_esc, game_esc);',
    '"{\\"op\\":\\"hello\\",\\"display_name\\":\\"%s\\",\\"game_name\\":\\"%s\\"%s}",\n                 name_esc, game_esc, nid);')
if nl == '\r\n': s = s.replace('\n', '\r\n')
open(p, 'wb').write(s.encode('utf-8'))
print('netplayid: applied')
