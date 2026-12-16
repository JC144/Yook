#pragma bank 255
#include <string.h>
#include <stddef.h>
#include "design_store.h"
#include "kitchen_rules.h"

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
// Keep the two v1 revisions intact until a complete v2 revision is committed.
typedef struct {
    UBYTE used, order[WORKSHOP_SLOTS], slots[WORKSHOP_SLOTS][offsetof(kitchen_design_t, cabinet)];
} legacy_library_t;
typedef struct {
    UBYTE committed, version, generation;
    UINT16 checksum;
    legacy_library_t data;
} legacy_revision_t;
#define LEGACY ((volatile legacy_revision_t *)0xA100u)
#define REVISIONS ((volatile revision_t *)0xA900u)
typedef char check_save_bounds[(0xA100u+2*sizeof(legacy_revision_t) <= 0xA900u &&
                                0xA900u+2*sizeof(revision_t) <= MEDAL_REVISIONS_ADDR) ? 1 : -1];
#define VALID_REVISION 0xC7
static UBYTE current, has_library;
UBYTE design_slot;
kitchen_design_t design;
UBYTE workshop_play, workshop_elapsed;

static UINT16 checksum(UBYTE generation, volatile void *data, UINT16 size) {
    UINT16 sum = 0x5931u + generation;
    volatile UBYTE *p = data;
    for (UINT16 i = 0; i < size; i++) {
        sum = (sum << 5) | (sum >> 11);
        sum += *p++;
    }
    return sum;
}

// Drafts may be unfinished. Check the storage invariants needed for safe
// editing and drawing before following any index, including during import.
static UBYTE valid_library(volatile UBYTE *data, UBYTE stride) {
    static const UBYTE dishes[] = DISHES;
    UBYTE used = *data++, seen = 0;
    if (used > WORKSHOP_SLOTS) return FALSE;
    for (UBYTE i = 0; i < used; i++) {
        UBYTE slot = data[i];
        if (slot >= WORKSHOP_SLOTS || (seen & (1u << slot))) return FALSE;
        seen |= 1u << slot;
        volatile kitchen_design_t *d = (volatile kitchen_design_t *)
            (data + WORKSHOP_SLOTS + (UWORD)slot * stride);
        UBYTE n = 0;
        while (n <= NAME_LENGTH && d->name[n]) {
            char c = d->name[n++];
            if (c != ' ' && !(c >= 'A' && c <= 'Z') && !(c >= '0' && c <= '9')) return FALSE;
        }
        if (!n || n > NAME_LENGTH || d->published > 1 || d->stars > 3 ||
            !d->level.three_stars || d->level.three_stars > d->level.two_stars ||
            d->level.two_stars > d->level.seconds || d->level.count > sizeof(d->level.orders) ||
            d->recipes >= (1u << DISH_COUNT)) return FALSE;
        if (stride == sizeof(kitchen_design_t) &&
            (d->cabinet >= 4 || d->floor >= 4 || d->wall > 4)) return FALSE;
        for (UBYTE j = 0; j < d->level.count; j++) {
            UBYTE recipe = 0;
            while (recipe < DISH_COUNT && dishes[recipe] != d->level.orders[j]) recipe++;
            if (recipe == DISH_COUNT || !(d->recipes & (1u << recipe))) return FALSE;
        }
        for (UBYTE j = 0; j < CELL_COUNT; j++) {
            char code = d->cells[j];
            const char *tool = PLAN_TOOLS;
            while (*tool && *tool != code) tool++;
            if (!*tool) return FALSE;
            if (stride == sizeof(kitchen_design_t) && code == '#' &&
                ((d->details[j >> 2] >> ((j & 3)*2)) & 3) == 3) return FALSE;
        }
    }
    return TRUE;
}

static UBYTE valid(UBYTE index) {
    volatile revision_t *r = &REVISIONS[index];
    return r->committed == VALID_REVISION && r->version == 2 &&
        r->checksum == checksum(r->generation,&r->data,sizeof(r->data)) &&
        valid_library(&r->data.used, sizeof(kitchen_design_t));
}

static void import_legacy(void) {
    volatile legacy_revision_t *latest = NULL;
    for (UBYTE i = 0; i < 2; i++) {
        volatile legacy_revision_t *r = &LEGACY[i];
        if (r->committed != VALID_REVISION || r->version != 1 ||
            r->checksum != checksum(r->generation,&r->data,sizeof(r->data)) ||
            !valid_library(&r->data.used, sizeof(r->data.slots[0]))) continue;
        if (!latest || (UBYTE)(r->generation-latest->generation) == 1) latest = r;
    }
    if (!latest) return;
    volatile revision_t *r = &REVISIONS[0];
    r->committed = 0;
    r->version = 2;
    r->generation = 0;
    memset((void *)&r->data,0,sizeof(r->data));
    r->data.used = latest->data.used;
    memcpy((void *)r->data.order,(const void *)latest->data.order,WORKSHOP_SLOTS);
    for (UBYTE i = 0; i < WORKSHOP_SLOTS; i++) {
        memcpy((void *)&r->data.slots[i],(const void *)latest->data.slots[i],sizeof(latest->data.slots[i]));
        r->data.slots[i].cabinet = r->data.slots[i].floor = 2;
    }
    r->checksum = checksum(0,&r->data,sizeof(r->data));
    r->committed = VALID_REVISION;
    has_library = TRUE;
}

void library_load(void) BANKED {
    SWITCH_RAM(0);
    current = 0;
    has_library = valid(0);
    if (valid(1) && (!has_library || (UBYTE)(REVISIONS[1].generation - REVISIONS[0].generation) == 1)) {
        current = has_library = 1;
    }
    if (!has_library) import_legacy();
    workshop_play = BUILTIN_SERVICE;
}

static volatile revision_t *begin_revision(void) {
    SWITCH_RAM(0);
    volatile revision_t *next = &REVISIONS[current ^ 1];
    next->committed = 0;
    next->version = 2;
    next->generation = has_library ? REVISIONS[current].generation + 1 : 0;
    if (has_library) memcpy((void *)&next->data, (const void *)&REVISIONS[current].data, sizeof(library_t));
    else memset((void *)&next->data, 0, sizeof(library_t));
    return next;
}

static void commit(volatile revision_t *r) {
    r->checksum = checksum(r->generation,&r->data,sizeof(r->data));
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
