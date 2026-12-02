#ifndef SMW_COOP_MEMORY_GUARD_H
#define SMW_COOP_MEMORY_GUARD_H

#include <stdbool.h>

/* Transactional snapshot for the guest-facing graphics/DMA devices around a
 * native-co-op sprite routine. WRAM and CpuState are snapshotted by the caller;
 * this module covers the PPU's savestate image, its mid-frame rollback residue,
 * DMA channels/timer and the host HDMAEN mirror. It deliberately does not copy
 * host renderer pointers or presentation buffers. */
bool coop_memory_guard_begin_sprite(void);
bool coop_memory_guard_rollback_sprite(void);
void coop_memory_guard_commit_sprite(void);

#endif
