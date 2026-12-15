#pragma bank 255

#include <string.h>
#include "actor.h"
#include "campaign.h"
#include "coop.h"
#include "linked_list.h"
#include "palette.h"
#include "service_fx.h"
#include "service_tiles.h"

// Two chefs and three effects fit on the same scanline (two 8x16 OBJs each).
// Kitchen scenes have no NPCs. GB Studio draws the chefs first, in front.
#define STATION_COUNT 2
#define TICKET_ACTOR (2 + STATION_COUNT)
#define CLOCK_ACTOR (TICKET_ACTOR + 1)
static const metasprite_t warm[] = {{16,8,0,2}, {0,8,2,2}, {metasprite_end}};
static const metasprite_t green[] = {{16,8,0,3}, {0,8,2,3}, {metasprite_end}};
// The six clock columns occupy only the bottom 16 lines, below the tickets.
static const metasprite_t clock_on[] = {
    {16,8,0,4}, {0,8,2,4}, {0,8,4,4}, {0,8,6,4}, {0,8,8,4}, {0,8,10,4}, {metasprite_end}
};
static const metasprite_t * const frames[] = {warm, green, clock_on};
static const spritesheet_t sheet = {.n_metasprites = 3, .metasprites = frames};
static const palette_entry_t fx_colors[] = {
    {0, RGB(31,29,22), RGB(27,18,10), RGB(6,6,8)},
    {0, RGB(29,29,22), RGB(18,23,12), RGB(4,7,8)},
    {0, RGB(29,13,9), 0, 0}
};

typedef struct {
    UBYTE cell, remaining;
} notice_t;
static notice_t notices[STATION_COUNT];
static UBYTE ticket_frames;
UBYTE service_fx_active;

void service_fx_init(void) BANKED {
    memcpy(&SprPalette[2], fx_colors, sizeof(fx_colors));
    // Cover the previous time in the HUD's own blue when the sprites appear.
    // Clearing the background before the next OAM update would leave a blank frame.
    SprPalette[4].c2 = BkgPalette[0].c3;
    memset(notices, 0, sizeof(notices));
    ticket_frames = service_fx_active = 0;
    for (UBYTE i = 2; i <= CLOCK_ACTOR; i++) {
        actor_t *a = &actors[i];
        a->flags = ACTOR_FLAG_PINNED;
        a->base_tile = allocated_sprite_tiles;
        allocated_sprite_tiles += i == CLOCK_ACTOR ? 12 : 4;
        a->anim_tick = 255;
        a->collision_group = 0;
        a->sprite.bank = CURRENT_BANK;
        a->sprite.ptr = (void *)&sheet;
    }
}

void clock_alert(UBYTE seconds) BANKED {
    actor_t *a = &actors[CLOCK_ACTOR];
    if (!(a->flags & ACTOR_FLAG_ACTIVE)) {
        set_sprite_data(a->base_tile+4, 4, clock_tiles[12]); // Fixed "0:" prefix.
        a->frame = 2;
        a->pos.x = 0;
        a->pos.y = PX_TO_SUBPX(128u);
        a->flags |= ACTOR_FLAG_ACTIVE;
        DL_PUSH_HEAD(actors_active_head, a);
    }
    set_sprite_data(a->base_tile, 4, clock_tiles[10]);
    set_sprite_data(a->base_tile+8, 2, clock_tiles[seconds / 10]);
    set_sprite_data(a->base_tile+10, 2, clock_tiles[seconds % 10]);
}

void clock_hide_face(void) BANKED {
    set_sprite_data(actors[CLOCK_ACTOR].base_tile, 4, clock_tiles[14]);
}

static void show_icon(actor_t *a, UBYTE x, UBYTE y, UBYTE item) {
    // Load only the two OBJ columns that are about to appear.
    UBYTE tile = dish_tiles[item];
    set_sprite_data(a->base_tile, 4, service_tiles + (UINT16)tile * 16);
    a->frame = item == SALAD || item == SIDE_SALAD;
    a->pos.x = PX_TO_SUBPX((UINT16)x);
    a->pos.y = PX_TO_SUBPX((UINT16)y);
    if (!(a->flags & ACTOR_FLAG_ACTIVE)) {
        a->flags |= ACTOR_FLAG_ACTIVE;
        DL_PUSH_HEAD(actors_active_head, a);
        service_fx_active++;
    }
}

static void hide_icon(actor_t *a) {
    DL_REMOVE_ITEM(actors_active_head, a);
    a->flags &= ~ACTOR_FLAG_ACTIVE;
    service_fx_active--;
}

void station_clear(UBYTE cell) BANKED {
    for (UBYTE i = 0; i < STATION_COUNT; i++) {
        if (notices[i].remaining && notices[i].cell == cell) {
            notices[i].remaining = 0;
            hide_icon(&actors[2+i]);
        }
    }
}

static UBYTE chef_above(UBYTE x, UBYTE y) {
    for (UBYTE i = 0; i < (coop_role ? 2 : 1); i++) {
        if (actors[i].pos.x == PX_TO_SUBPX((UINT16)x) &&
            actors[i].pos.y == PX_TO_SUBPX((UINT16)y - 8)) return TRUE;
    }
    return FALSE;
}

void station_ready(UBYTE cell, UBYTE item) BANKED {
    UBYTE slot = notices[0].remaining <= notices[1].remaining ? 0 : 1;
    notice_t *notice = &notices[slot];
    UBYTE x = cell % 10 * 16, y = cell / 10 * 16;
    notice->cell = cell;
    notice->remaining = 26;
    // Keep the ticket on the fixture if the space above is occupied.
    if (y && !chef_above(x, y)) y -= 16;
    else if (y < 96) y += 4;
    show_icon(&actors[2+slot], x, y, item);
}

void ticket_lift(UBYTE x, UBYTE dish) BANKED {
    show_icon(&actors[TICKET_ACTOR], x, 112, dish);
    ticket_frames = 8;
}

UBYTE service_fx_tick(void) BANKED {
    for (UBYTE i = 0; i < STATION_COUNT; i++) {
        if (!notices[i].remaining) continue;
        UBYTE left = --notices[i].remaining;
        actor_t *a = &actors[2+i];
        if (!left) hide_icon(a);
        else if (left >= 22 && a->pos.y) a->pos.y -= PX_TO_SUBPX(1);
        else if ((left == 20 || left == 19) && a->pos.y) a->pos.y += PX_TO_SUBPX(1);
    }
    if (!ticket_frames) return FALSE;
    actors[TICKET_ACTOR].pos.y -= PX_TO_SUBPX(1);
    if (--ticket_frames) return FALSE;
    hide_icon(&actors[TICKET_ACTOR]);
    return TRUE;
}
