#pragma bank 255
#include <string.h>
#include "design_store.h"

// Two complete revisions fit in bank zero after the original campaign medals.
// Mark the next revision valid only after all data and its checksum are written.
typedef struct {
    UBYTE used, order[WORKSHOP_SLOTS];
    kitchen_design_t slots[WORKSHOP_SLOTS];
} library_t;
typedef struct {
    UBYTE committed, version, generation;
    UINT16 checksum;
    library_t data;
} revision_t;
#define REVISIONS ((volatile revision_t *)0xA100u)
#define VALID_REVISION 0xC7
static UBYTE current, has_library;
UBYTE design_slot;
kitchen_design_t design;
UBYTE workshop_play, workshop_elapsed;

static UINT16 checksum(volatile revision_t *r) {
    UINT16 sum = 0x5931u + r->generation;
    volatile UBYTE *p = (volatile UBYTE *)&r->data;
    for (UINT16 i = 0; i < sizeof(library_t); i++) {
        sum = (sum << 5) | (sum >> 11);
        sum += *p++;
    }
    return sum;
}

static UBYTE valid(UBYTE index) {
    volatile revision_t *r = &REVISIONS[index];
    return r->committed == VALID_REVISION && r->version == 1 &&
        r->data.used <= WORKSHOP_SLOTS && r->checksum == checksum(r);
}

void library_load(void) BANKED {
    SWITCH_RAM(0);
    current = 0;
    has_library = valid(0);
    if (valid(1) && (!has_library || (UBYTE)(REVISIONS[1].generation - REVISIONS[0].generation) == 1)) {
        current = has_library = 1;
    }
    workshop_play = BUILTIN_SERVICE;
}

static volatile revision_t *begin_revision(void) {
    SWITCH_RAM(0);
    volatile revision_t *next = &REVISIONS[current ^ 1];
    next->committed = 0;
    next->version = 1;
    next->generation = has_library ? REVISIONS[current].generation + 1 : 0;
    if (has_library) memcpy((void *)&next->data, (const void *)&REVISIONS[current].data, sizeof(library_t));
    else memset((void *)&next->data, 0, sizeof(library_t));
    return next;
}

static void commit(volatile revision_t *r) {
    r->checksum = checksum(r);
    r->committed = VALID_REVISION;
    current ^= 1;
    has_library = TRUE;
}

UBYTE library_count(UBYTE published_only) BANKED {
    if (!has_library) return 0;
    SWITCH_RAM(0);
    volatile library_t *lib = &REVISIONS[current].data;
    if (!published_only) return lib->used;
    UBYTE count = 0;
    for (UBYTE i = 0; i < lib->used; i++) count += lib->slots[lib->order[i]].published;
    return count;
}

UBYTE library_slot(UBYTE index, UBYTE published_only) BANKED {
    SWITCH_RAM(0);
    volatile library_t *lib = &REVISIONS[current].data;
    for (UBYTE i = 0; has_library && i < lib->used; i++) {
        UBYTE slot = lib->order[i];
        if ((!published_only || lib->slots[slot].published) && !index--) return slot;
    }
    return NO_CELL;
}

void library_read(UBYTE slot) BANKED {
    SWITCH_RAM(0);
    design_slot = slot;
    memcpy(&design, (const void *)&REVISIONS[current].data.slots[slot], sizeof(design));
}

void library_save(void) BANKED {
    SWITCH_RAM(0);
    if (!memcmp(&design, (const void *)&REVISIONS[current].data.slots[design_slot], sizeof(design))) return;
    volatile revision_t *r = begin_revision();
    memcpy((void *)&r->data.slots[design_slot], &design, sizeof(design));
    commit(r);
}

void library_append(void) BANKED {
    volatile revision_t *r = begin_revision();
    UBYTE occupied = 0;
    for (UBYTE i = 0; i < r->data.used; i++) occupied |= 1u << r->data.order[i];
    for (design_slot = 0; occupied & (1u << design_slot); design_slot++) {}
    r->data.order[r->data.used++] = design_slot;
    memcpy((void *)&r->data.slots[design_slot], &design, sizeof(design));
    commit(r);
}

static UBYTE position(volatile library_t *lib) {
    UBYTE i = 0;
    while (i < lib->used && lib->order[i] != design_slot) i++;
    return i;
}

void library_remove(void) BANKED {
    volatile revision_t *r = begin_revision();
    UBYTE i = position(&r->data);
    while (++i < r->data.used) r->data.order[i-1] = r->data.order[i];
    r->data.used--;
    commit(r);
}

void library_move(INT8 direction) BANKED {
    volatile revision_t *r = begin_revision();
    UBYTE i = position(&r->data), dest = i + direction;
    if (dest >= r->data.used) return;
    r->data.order[i] = r->data.order[dest];
    r->data.order[dest] = design_slot;
    commit(r);
}

void workshop_medal(UBYTE stars) BANKED {
    if (workshop_play == DESIGN_SERVICE && stars > design.stars) {
        design.stars = stars;
        library_save();
    }
}
