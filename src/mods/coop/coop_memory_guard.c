#include "coop_memory_guard.h"

#include "common_rtl.h"
#include "snes/dma.h"
#include "snes/ppu.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

/* SaveLoadInfo is the PPU/DMA core's existing guest-state serialization seam.
 * Use it instead of memcpy(Ppu): Ppu also owns host renderer pointers, output
 * surfaces and worker-facing presentation state that must never be rolled back
 * as guest memory. */
typedef struct CoopGuardStream {
    SaveLoadInfo base;
    uint8_t *bytes;
    size_t capacity;
    size_t position;
    bool saving;
    bool error;
} CoopGuardStream;

static uint8_t *device_snapshot;
static size_t device_snapshot_size;
static PpuRollbackResidue ppu_residue_snapshot;
static uint8_t hdma_pending_snapshot;
static uint8_t last_hdmaen_snapshot;
static bool snapshot_active;

static void coop_guard_stream_func(SaveLoadInfo *base, void *data, size_t size) {
    CoopGuardStream *stream = (CoopGuardStream *)base;
    if (stream->error || size > SIZE_MAX - stream->position) {
        stream->error = true;
        return;
    }

    if (stream->bytes) {
        if (stream->position > stream->capacity ||
            size > stream->capacity - stream->position) {
            stream->error = true;
            return;
        }
        if (stream->saving)
            memcpy(stream->bytes + stream->position, data, size);
        else
            memcpy(data, stream->bytes + stream->position, size);
    } else if (!stream->saving) {
        stream->error = true;
        return;
    }

    stream->position += size;
}

static void coop_guard_stream_init(CoopGuardStream *stream, uint8_t *bytes,
                                   size_t capacity, bool saving) {
    memset(stream, 0, sizeof(*stream));
    stream->base.func = coop_guard_stream_func;
    stream->bytes = bytes;
    stream->capacity = capacity;
    stream->saving = saving;
}

static bool coop_guard_devices_available(void) {
    return g_ppu != NULL && g_dma != NULL;
}

static bool coop_guard_ensure_snapshot_buffer(void) {
    if (device_snapshot)
        return device_snapshot_size != 0;

    if (!coop_guard_devices_available())
        return false;

    /* Count the current serialization layout. This keeps the guard aligned
     * with PPU/DMA savestate changes without hard-coding private struct sizes. */
    CoopGuardStream measure;
    coop_guard_stream_init(&measure, NULL, 0, true);
    ppu_saveload(g_ppu, &measure.base);
    dma_saveload(g_dma, &measure.base);
    if (measure.error || measure.position == 0 ||
        measure.position > 1024u * 1024u)
        return false;

    device_snapshot = (uint8_t *)malloc(measure.position);
    if (!device_snapshot)
        return false;
    device_snapshot_size = measure.position;
    return true;
}

bool coop_memory_guard_begin_sprite(void) {
    if (snapshot_active || !coop_guard_devices_available() ||
        !coop_guard_ensure_snapshot_buffer())
        return false;

    ppu_rb_residue_get(g_ppu, &ppu_residue_snapshot);
    hdma_pending_snapshot = dma_hdma_pending_init_get(g_dma);
    last_hdmaen_snapshot = g_snesrecomp_last_hdmaen;

    CoopGuardStream stream;
    coop_guard_stream_init(&stream, device_snapshot, device_snapshot_size, true);
    ppu_saveload(g_ppu, &stream.base);
    dma_saveload(g_dma, &stream.base);
    if (stream.error || stream.position != device_snapshot_size)
        return false;

    snapshot_active = true;
    return true;
}

bool coop_memory_guard_rollback_sprite(void) {
    if (!snapshot_active || !coop_guard_devices_available() ||
        !device_snapshot || !device_snapshot_size)
        return false;

    CoopGuardStream stream;
    coop_guard_stream_init(&stream, device_snapshot, device_snapshot_size, false);
    ppu_saveload(g_ppu, &stream.base);
    dma_saveload(g_dma, &stream.base);
    if (stream.error || stream.position != device_snapshot_size) {
        snapshot_active = false;
        return false;
    }

    /* ppu_saveload restores the PPU register window and CGRAM/OAM/VRAM image.
     * The rollback residue carries port latches and OAM write position that are
     * intentionally outside ordinary savestates but matter mid-frame. */
    ppu_rb_residue_set(g_ppu, &ppu_residue_snapshot);
    dma_hdma_pending_init_set(g_dma, hdma_pending_snapshot);
    g_snesrecomp_last_hdmaen = last_hdmaen_snapshot;
    snapshot_active = false;
    return true;
}

void coop_memory_guard_commit_sprite(void) {
    snapshot_active = false;
}
