"""Host ICE-hub launch: retry the agent capture instead of refusing at once.
Idempotent. Usage: apply_rnet_hubretry.py <root>"""
import sys, os
root = sys.argv[1] if len(sys.argv) > 1 else '.'
p = os.path.join(root, 'snesrecomp', 'lib', 'recomp-net', 'src', 'lobby', 'rnet_lobby_client.c')
if not os.path.exists(p):
    print('hubretry: lib not found, skipped'); sys.exit(0)
raw = open(p, 'rb').read().decode('utf-8', 'replace')
if 'SMW_HUBRETRY' in raw:
    print('hubretry: already applied'); sys.exit(0)
nl = '\r\n' if '\r\n' in raw else '\n'
s = raw.replace('\r\n', '\n')
a = 'static void host_ice_step(void)\n{\n    RNetHostIceView v;'
assert s.count(a) == 1, 'anchor1'
s = s.replace(a, '''/* SMW_HUBRETRY: a host whose guests' agents are still settling when the launch
 * arrives retries for a few seconds instead of refusing the whole match. */
static char g_hubretry_json[16384];
static unsigned g_hubretry_until, g_hubretry_next;
static int g_hubretry_on;
static void handle_server_json(const char *json);
static void host_ice_step(void)
{
    RNetHostIceView v;''', 1)
b = '    if (!g_host_ice) {\n        g_host_ice = rnet_host_ice_create();\n        if (!g_host_ice) return;\n    }\n'
assert s.count(b) == 1, 'anchor2'
s = s.replace(b, b + '''    if (g_hubretry_on) {
        unsigned now_r = lobby_mono_ms();
        if ((int)(now_r - g_hubretry_until) > 0) {
            g_hubretry_on = 0;
            fprintf(stderr, "rnet_lobby: hub launch retry gave up\\n");
        } else if ((int)(now_r - g_hubretry_next) >= 0) {
            g_hubretry_next = now_r + 250u;
            handle_server_json(g_hubretry_json);
        }
    }
''', 1)
c = '''            ice_launch_capture();
            if (g_il.error[0]) {
'''
assert s.count(c) == 1, 'anchor3'
s = s.replace(c, '''            ice_launch_capture();
            if (g_il.error[0] && g_lc.is_host) {
                unsigned now_r = lobby_mono_ms();
                if (!g_hubretry_on) {
                    g_hubretry_on = 1;
                    g_hubretry_until = now_r + 20000u;
                    g_hubretry_next = now_r + 250u;
                    snprintf(g_hubretry_json, sizeof(g_hubretry_json), "%s", json);
                    fprintf(stderr, "rnet_lobby: hub launch waiting - %s\\n", g_il.error);
                }
                if (g_hubretry_on && (int)(now_r - g_hubretry_until) <= 0) {
                    g_lc.launch_pending = 0;
                    return;
                }
            }
            if (!g_il.error[0]) g_hubretry_on = 0;
            if (g_il.error[0]) {
''', 1)
open(p, 'wb').write(s.replace('\n', nl).encode('utf-8'))
print('hubretry: applied')
