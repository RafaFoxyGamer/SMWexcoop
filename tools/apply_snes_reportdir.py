"""SMW EXCOOP: last_run_report.json goes to the user-data folder (env SMW_EXCOOP_USERDATA_DIR), not the exe folder.
Idempotent. Usage: apply_snes_reportdir.py <root>"""
import sys, os
root = sys.argv[1] if len(sys.argv) > 1 else '.'
p = os.path.join(root, 'snesrecomp', 'runner', 'src', 'desktop', 'post_mortem.c')
if not os.path.exists(p):
    print('reportdir: post_mortem.c not found, skipped'); sys.exit(0)
raw = open(p, 'rb').read().decode('utf-8', 'replace')
if 'SMW_EXCOOP_REPORTDIR' in raw:
    print('reportdir: already applied'); sys.exit(0)
a = 'static const char *kReportPath = "last_run_report.json";'
if raw.count(a) != 1:
    print('reportdir: anchor not found, skipped'); sys.exit(0)
raw = raw.replace(a, '''/* SMW_EXCOOP_REPORTDIR: the report lives in the user-data folder when the game exported it. */
#include <stdlib.h>
static char g_smw_report_path[700];
static const char *smw_report_path(void) {
    if (!g_smw_report_path[0]) {
        const char *d = getenv("SMW_EXCOOP_USERDATA_DIR");
        if (d && d[0] && strlen(d) < 640) snprintf(g_smw_report_path, sizeof(g_smw_report_path), "%s/last_run_report.json", d);
        else snprintf(g_smw_report_path, sizeof(g_smw_report_path), "last_run_report.json");
    }
    return g_smw_report_path;
}
#define kReportPath smw_report_path()''', 1)
open(p, 'wb').write(raw.encode('utf-8'))
print('reportdir: applied')
