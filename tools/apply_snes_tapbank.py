"""With a multitap on port 1 the game's $4218 must read seat 0 (player 1), not the second pad pair.
Forces IOBit 6 high on $4201 writes only while a tap is on port 1. Idempotent. Usage: <root>"""
import sys, os
root = sys.argv[1] if len(sys.argv) > 1 else '.'
p = os.path.join(root, 'snesrecomp', 'runner', 'src', 'snes', 'snes.c')
if not os.path.exists(p):
    print('tapbank: snes.c not found, skipped'); sys.exit(0)
raw = open(p, 'rb').read().decode('utf-8', 'replace')
if 'SMW_TAPBANK' in raw:
    print('tapbank: already applied'); sys.exit(0)
a = 'joypad_write_iobit(snes, val);'
if raw.count(a) != 1:
    print('tapbank: anchor not found, skipped'); sys.exit(0)
raw = raw.replace(a, 'joypad_write_iobit(snes, (uint8_t)(val | (joypad_get_multitap(0) ? 0x40u : 0u))); /* SMW_TAPBANK */', 1)
open(p, 'wb').write(raw.encode('utf-8'))
print('tapbank: applied')
