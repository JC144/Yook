#pragma bank 255

#include <gbdk/platform.h>
#include "actor.h"
#include "campaign.h"
#include "coop.h"
#include "linked_list.h"
#include "data/game_globals.h"
#include "screen_tiles.h"
#include "collision.h"
#include "data_manager.h"
#include "input.h"
#include "kitchen_menu.h"
#include "kitchen_neighbors.h"
#include "workshop.h"
#include "worktop.h"
#include "drawer_map.h"
#include "service_fx.h"
#include "yook_music.h"

// One service tick per vertical blank. The CGB refresh rate is 59.7275 Hz.
#define FRAMES(s) ((UINT16)(((s) * 5973UL + 50UL) / 100UL))
#define CHOP_FRAMES FRAMES(1)
#define STEP_FRAMES 9
#define HUD_DIGITS_ROW 28
#define HUD_ROW 16
#define HUD_ALERT_COL 17
#define CLOCK_ALERT_SECONDS 10

enum station { NONE = 0, TOMATO_BIN = 'T', BOARD = 'D', CUCUMBER_BIN = 'C', BOWL_STACK = 'B',
    POT = 'M', COUNTER = 'S', PLATE_STACK = 'A', WINDOW = 'G', BIN = 'X', ISLAND_LEFT = 'I',
    ISLAND_RIGHT = 'J', BUN_BIN = 'N', STEAK_BIN = 'K', LETTUCE_BIN = 'L', BURGER_COUNTER = 'U',
    PANINI_BIN = 'P', MIX_BIN = 'F', PANINI_PRESS = 'H', WAFFLE_IRON = 'W', GRILL = 'R', MIXER = 'V' };
enum counter_stage { BARE_COUNTER, PLATE_ON_COUNTER, PLATED_TOMATO, PLATED_CUCUMBER, PLATED_SALAD };

typedef struct {
    UBYTE raw, vessel, cooked;
    UINT16 ready, warn, burnt;
} cook_rule_t;
static const cook_rule_t soup_pot = {CUT_TOMATO, EMPTY_BOWL, SOUP, FRAMES(8), FRAMES(17), FRAMES(20)};
static const cook_rule_t grill = {RAW_STEAK, EMPTY, GRILLED_STEAK, FRAMES(6), FRAMES(15), FRAMES(18)};
static const cook_rule_t press = {COLD_PANINI, EMPTY, HOT_PANINI, FRAMES(4), FRAMES(11), FRAMES(14)};
static const cook_rule_t iron = {BATTER, EMPTY, WAFFLE, FRAMES(6), FRAMES(13), FRAMES(16)};

typedef struct {
    const cook_rule_t *rule;
    UINT16 age;
    UBYTE active, picture, cell;
} cooker_t;
enum appliance { SOUP_POT, STEAK_GRILL, SANDWICH_PRESS, IRON, APPLIANCES };
static cooker_t cookers[APPLIANCES];
static const char * const layout = design.cells;
typedef struct { UBYTE cell, item, frames; } prep_t;
static prep_t cutting, mixing;
static UBYTE salad_cell, burger_cell, shelves[2], burger_stage, salad_dish;
static UBYTE first_dish, second_dish;

UBYTE service_state;
static UBYTE served, seconds_left, next_ticket, tickets[2];
static UINT16 second_phase;
static UBYTE counter_stage;
static UBYTE island_dishes[2];
typedef struct {
    actor_t *actor;
    UBYTE cell_x, cell_y, step, facing, hand;
    INT8 step_x, step_y;
} chef_t;
static chef_t chefs[2], *chef;
static UBYTE alert_frames, warning_frames;
static UBYTE delivery_frames, reject_frames;
volatile UBYTE music_hurry;
static void stamp_cell(UBYTE sx, UBYTE sy, UBYTE cell) {
    kitchen_blit(sx, sy, (cell % 10)*2, (cell / 10)*2, 2, 2);
}

static void digit(UBYTE value, UBYTE row, UBYTE x, UBYTE y) {
    // Centered HUD digits span two tile rows. Result digits fit in one.
    if (row == HUD_DIGITS_ROW) kitchen_blit(value, row, x, y, 1, 2);
    else stamp(value, row, x, y, 1, 1);
}

static void clock_digits(UBYTE seconds, UBYTE row, UBYTE x, UBYTE y) {
    UBYTE minutes = 0;
    while (seconds >= 60) { minutes++; seconds -= 60; }
    digit(minutes, row, x, y);
    digit(seconds / 10, row, x+2, y);
    digit(seconds % 10, row, x+3, y);
}

static void draw_hud_clock(UBYTE initial) {
    music_hurry = seconds_left <= CLOCK_ALERT_SECONDS;
    if (seconds_left <= CLOCK_ALERT_SECONDS) clock_alert(seconds_left);
    else {
        // Leave time for an appliance animation and a music row on the
        // same frame. Only upload digits that rolled over this second.
        UBYTE seconds = seconds_left % 60;
        if (initial || seconds == 59) digit(seconds_left / 60, HUD_DIGITS_ROW, 2, HUD_ROW);
        if (initial || seconds % 10 == 9) digit(seconds / 10, HUD_DIGITS_ROW, 4, HUD_ROW);
        digit(seconds % 10, HUD_DIGITS_ROW, 5, HUD_ROW);
    }
}

static void draw_item(UBYTE item, UBYTE x, UBYTE y) {
    if (item < BUN) kitchen_blit(item * 2, 18, x, y, 2, 2);
    else {
        UBYTE i = item - BUN;
        kitchen_blit((i % 10)*2, 30+(i / 10)*2, x, y, 2, 2);
    }
}

static void draw_tickets(void) {
    for (UBYTE i = 0; i != 2; i++) {
        UBYTE dish = tickets[i], x = i ? 14 : 7;
        if (restaurant == CUSTOM_KITCHEN && dish >= BURGER) {
            UBYTE index = dish == BURGER ? 0 : dish == SIDE_SALAD ? 1 : dish == HOT_PANINI ? 2 : 3;
            kitchen_blit(index%3 * 6, 50 + index/3 * 2, x, 14, 6, 2);
        } else {
            UBYTE type = dish == first_dish ? 1 : dish == second_dish ? 2 : 0;
            kitchen_blit(type * 6, 26, x, 14, 6, 2);
        }
    }
}

static void draw_board(prep_t *p) {
    UBYTE picture = 0;
    if (p->item) {
        picture = p->item == CUCUMBER ? 5 : 1;
        if (p->frames >= CHOP_FRAMES) picture += 3;
        else picture += p->frames / 20;
    }
    worktop_fixture(p->cell, picture);
}

static void draw_cooker(cooker_t *c) {
    UBYTE picture = 0;
    if (c->active) {
        if (c->age >= c->rule->burnt) picture = 5;
        else if (c == &cookers[STEAK_GRILL] && c->age >= c->rule->warn)
            picture = 6 + ((c->age >> 3) & 1);
        else if (c->age >= c->rule->ready)
            picture = 3 + ((c->age >> (c->age >= c->rule->warn ? 2 : 4)) & 1);
        else picture = 1 + ((c->age >> 4) & 1);
    }
    if (picture != c->picture) {
        c->picture = picture;
        worktop_fixture(c->cell, picture);
    }
}

// In service the kitchen supplies the percussion. The two pulse channels
// temporarily yield to their respective cues while the wave bass continues.
// hUGE still processes the score's tempo effects on the muted noise channel.
// The lead peaks at 10/15. Keep the cues above it for the first few ticks.
// A two-tick envelope drops one volume step every 1/32 s. Round its hold
// time up to whole frames so the driver never cuts off the fade.
#define REJECT_VOLUME 14u
#define DELIVERY_VOLUME 13u
#define WARNING_VOLUME 13u
#define CUE_ENVELOPE(volume) (((volume) << 4) | 2u)
#define CUE_FRAMES(volume) (((volume) * 60u + 31u) / 32u)

static void chime(UBYTE pitch, UBYTE octave) {
    hUGE_mute_mask |= MUSIC_CH_2;
    reject_frames = CUE_FRAMES(REJECT_VOLUME);
    NR52_REG = 0x80;
    NR50_REG = 0x77;
    NR51_REG |= 0x22;
    NR21_REG = 0x88;
    NR22_REG = CUE_ENVELOPE(REJECT_VOLUME);
    NR23_REG = pitch;
    NR24_REG = 0x80 | octave;
}

static void noise(UBYTE envelope, UBYTE pitch, UBYTE length) {
    if (warning_frames) return;
    NR52_REG = 0x80;
    NR50_REG = 0x77;
    NR51_REG |= 0x88;
    NR41_REG = length;
    NR42_REG = envelope;
    NR43_REG = pitch;
    NR44_REG = length ? 0xc0 : 0x80;
}

// Use pulse 1 for delivery notes and pulse 2 for rejected actions.
static void delivery_note(UBYTE pitch) {
    hUGE_mute_mask |= MUSIC_CH_1;
    delivery_frames = CUE_FRAMES(DELIVERY_VOLUME);
    NR52_REG = 0x80;
    NR50_REG = 0x77;
    NR51_REG |= 0x11;
    NR10_REG = 0;
    NR11_REG = 0x80;
    NR12_REG = CUE_ENVELOPE(DELIVERY_VOLUME);
    NR13_REG = pitch;
    NR14_REG = 0x87;
}

static void reject(void) {
    chime(0x20, 3);
    kitchen_blit(10, HUD_DIGITS_ROW, HUD_ALERT_COL, HUD_ROW, 1, 2);
    alert_frames = 12;
}

static void advance_cooker(cooker_t *c) {
    if (c->active && c->age < c->rule->burnt) {
        c->age++;
        // Upload the fixture before the sprite so the LCD sees a complete
        // cooking frame even on the first scanlines of a custom kitchen.
        draw_cooker(c);
        if (c->age == c->rule->ready && c != &cookers[STEAK_GRILL]) {
            station_ready(c->cell, c->rule->cooked);
        }
        if (c->age == c->rule->warn) {
            noise(CUE_ENVELOPE(WARNING_VOLUME), 0x37, 0);
            warning_frames = CUE_FRAMES(WARNING_VOLUME);
        }
    }
}

static UBYTE front_station(void) {
    INT8 x = chef->cell_x, y = chef->cell_y;
    if (chef->facing == DIR_UP) y--;
    if (chef->facing == DIR_DOWN) y++;
    if (chef->facing == DIR_LEFT) x--;
    if (chef->facing == DIR_RIGHT) x++;
    if ((UBYTE)x >= 10 || (UBYTE)y >= 7) return NONE;
    return layout[(UBYTE)y * 10 + (UBYTE)x];
}

static void move_chef(UBYTE direction) {
    if (!chef->step) {
        if ((direction & J_UP)) chef->facing = DIR_UP;
        else if ((direction & J_DOWN)) chef->facing = DIR_DOWN;
        else if ((direction & J_LEFT)) chef->facing = DIR_LEFT;
        else if ((direction & J_RIGHT)) chef->facing = DIR_RIGHT;
        else return;
        actor_set_dir(chef->actor, chef->facing, FALSE);
        chef->step_x = (chef->facing == DIR_RIGHT) - (chef->facing == DIR_LEFT);
        chef->step_y = (chef->facing == DIR_DOWN) - (chef->facing == DIR_UP);
        UBYTE x = chef->cell_x + chef->step_x, y = chef->cell_y + chef->step_y;
        if (y >= 7 || x >= 10) return;
        UBYTE target = layout[y*10+x];
        if (target != '.' && target != '@') return;
        chef->step = STEP_FRAMES;
    }
    // Eight 2 px increments and a one-frame landing give a 0.15 s cadence.
    if (chef->step > 1) {
        chef->actor->pos.x += chef->step_x * PX_TO_SUBPX(2);
        chef->actor->pos.y += chef->step_y * PX_TO_SUBPX(2);
    }
    if (--chef->step == 0) {
        chef->cell_x += chef->step_x;
        chef->cell_y += chef->step_y;
    }
}

static UBYTE board_transfer(prep_t *p) {
    if (!p->item && (p == &mixing ? chef->hand == WAFFLE_MIX : chef->hand == TOMATO || chef->hand == CUCUMBER)) {
        p->item = chef->hand;
        chef->hand = EMPTY;
        p->frames = 0;
    } else if (!chef->hand && p->item && p->frames == CHOP_FRAMES) {
        chef->hand = p->item == TOMATO ? CUT_TOMATO : p->item == WAFFLE_MIX ? BATTER : CUT_CUCUMBER;
        p->item = EMPTY;
        p->frames = 0;
    } else return FALSE;
    draw_board(p);
    return TRUE;
}

static UBYTE cooker_transfer(cooker_t *c) {
    if (!c->active && chef->hand == c->rule->raw) {
        chef->hand = EMPTY;
        c->active = TRUE;
        c->age = 0;
        if (c == &cookers[STEAK_GRILL]) noise(0xb2, 0x15, 16);
    } else if (c->active && chef->hand == c->rule->vessel && c->age >= c->rule->ready && c->age < c->rule->burnt) {
        chef->hand = c->rule->cooked;
        c->active = FALSE;
        station_clear(c->cell);
    } else if (c->active && !chef->hand && c->age >= c->rule->burnt) {
        c->active = FALSE;
    } else return FALSE;
    draw_cooker(c);
    return TRUE;
}

static UBYTE counter_transfer(void) {
    if (chef->hand == EMPTY_PLATE && counter_stage == BARE_COUNTER) {
        counter_stage = PLATE_ON_COUNTER;
        chef->hand = EMPTY;
    } else if (chef->hand == CUT_TOMATO && (counter_stage == PLATE_ON_COUNTER || counter_stage == PLATED_CUCUMBER)) {
        counter_stage = counter_stage == PLATE_ON_COUNTER ? PLATED_TOMATO : PLATED_SALAD;
        chef->hand = EMPTY;
    } else if ((chef->hand == LETTUCE || chef->hand == CUT_CUCUMBER) &&
               (counter_stage == PLATE_ON_COUNTER || counter_stage == PLATED_TOMATO)) {
        salad_dish = chef->hand == LETTUCE ? SIDE_SALAD : SALAD;
        counter_stage = counter_stage == PLATE_ON_COUNTER ? PLATED_CUCUMBER : PLATED_SALAD;
        chef->hand = EMPTY;
    } else if (!chef->hand && (counter_stage == PLATE_ON_COUNTER || counter_stage == PLATED_SALAD)) {
        chef->hand = counter_stage == PLATED_SALAD ? salad_dish : EMPTY_PLATE;
        station_clear(salad_cell);
        counter_stage = BARE_COUNTER;
    } else return FALSE;
    UBYTE frame = counter_stage;
    if (salad_dish == SIDE_SALAD && frame >= PLATED_CUCUMBER) frame += 2;
    worktop_fixture(salad_cell, frame);
    if (counter_stage == PLATED_SALAD) station_ready(salad_cell, salad_dish);
    return TRUE;
}

static UBYTE burger_transfer(void) {
    enum { NO_BUN, OPEN_BUN, WITH_STEAK, WITH_TOMATO, COMPLETE };
    if (chef->hand == BUN && burger_stage == NO_BUN) burger_stage = OPEN_BUN;
    else if (chef->hand == GRILLED_STEAK && (burger_stage == OPEN_BUN || burger_stage == WITH_TOMATO))
        burger_stage = burger_stage == OPEN_BUN ? WITH_STEAK : COMPLETE;
    else if (chef->hand == CUT_TOMATO && (burger_stage == OPEN_BUN || burger_stage == WITH_STEAK))
        burger_stage = burger_stage == OPEN_BUN ? WITH_TOMATO : COMPLETE;
    else if (!chef->hand && (burger_stage == COMPLETE || burger_stage == OPEN_BUN)) {
        chef->hand = burger_stage == COMPLETE ? BURGER : BUN;
        station_clear(burger_cell);
        burger_stage = NO_BUN;
        worktop_fixture(burger_cell,0);
        return TRUE;
    } else return FALSE;
    chef->hand = EMPTY;
    worktop_fixture(burger_cell,burger_stage);
    if (burger_stage == COMPLETE) station_ready(burger_cell, BURGER);
    return TRUE;
}

static UBYTE ready_dish(UBYTE item) {
    return item == SOUP || item == SALAD || item == BURGER || item == SIDE_SALAD || item == HOT_PANINI || item == WAFFLE;
}

static UBYTE island_transfer(UBYTE slot) {
    UBYTE cell = shelves[slot];
    if (ready_dish(chef->hand) && island_dishes[slot] == EMPTY) {
        island_dishes[slot] = chef->hand;
        static const UBYTE frame[] = {1,2,0,0,0,0,0,0,3,4,0,5,0,0,6};
        worktop_fixture(cell, frame[chef->hand-SOUP]);
        chef->hand = EMPTY;
    } else if (chef->hand == EMPTY && island_dishes[slot] != EMPTY) {
        chef->hand = island_dishes[slot];
        island_dishes[slot] = EMPTY;
        worktop_fixture(cell, 0);
    } else return FALSE;
    return TRUE;
}

static UBYTE deliver(void) {
    UBYTE dish = chef->hand;
    if (!ready_dish(dish)) return FALSE;
    UBYTE slot = tickets[0] == dish ? 0 : 1;
    if (tickets[slot] != dish) return FALSE;
    if (!slot) tickets[0] = tickets[1];
    tickets[1] = next_ticket < active_level.count ? active_level.orders[next_ticket++] : EMPTY;
    chef->hand = EMPTY;
    served++;
    digit(served, HUD_DIGITS_ROW, 8, HUD_ROW);
    delivery_note(0x83);
    // The logical queue advances immediately, including for a second chef
    // serving in the same tick. Only the paper stub lingers on screen.
    UBYTE x = slot ? 14 : 7;
    kitchen_blit(0, 26, x, 14, 6, 2);
    if (served == active_level.count) service_state = SERVICE_WON;
    else ticket_lift(x * 8, dish);
    return TRUE;
}

static UBYTE transfer(UBYTE station) {
    UBYTE supply;
    switch (station) {
        case TOMATO_BIN: supply = TOMATO; break;
        case CUCUMBER_BIN: supply = CUCUMBER; break;
        case PLATE_STACK: supply = EMPTY_PLATE; break;
        case BOWL_STACK: supply = EMPTY_BOWL; break;
        case BUN_BIN: supply = BUN; break;
        case STEAK_BIN: supply = RAW_STEAK; break;
        case LETTUCE_BIN: supply = LETTUCE; break;
        case PANINI_BIN: supply = COLD_PANINI; break;
        case MIX_BIN: supply = WAFFLE_MIX; break;
        case BOARD: return board_transfer(&cutting);
        case MIXER: return board_transfer(&mixing);
        case POT: return cooker_transfer(&cookers[SOUP_POT]);
        case GRILL: return cooker_transfer(&cookers[STEAK_GRILL]);
        case PANINI_PRESS: return cooker_transfer(&cookers[SANDWICH_PRESS]);
        case WAFFLE_IRON: return cooker_transfer(&cookers[IRON]);
        case BURGER_COUNTER: return burger_transfer();
        case COUNTER: return counter_transfer();
        case ISLAND_LEFT: return island_transfer(0);
        case ISLAND_RIGHT: return island_transfer(1);
        case WINDOW: return deliver();
        case BIN:
            if (!chef->hand) return FALSE;
            chef->hand = EMPTY;
            return TRUE;
        default: return FALSE;
    }
    if (chef->hand) return FALSE;
    chef->hand = supply;
    return TRUE;
}

static void chop(UBYTE station, UBYTE pressed) {
    prep_t *p = station == MIXER ? &mixing : &cutting;
    if ((station == BOARD || station == MIXER) && !chef->hand && p->item && p->frames < CHOP_FRAMES) {
        p->frames++;
        if (p->frames == 20 || p->frames == 40 || p->frames == CHOP_FRAMES) {
            draw_board(p);
            if (station == MIXER) noise(0xa1, 0x5b, 46);
            else noise(0xd1, 0x42, 51); // 13/256 s per chop.
        }
    } else if (pressed & J_B) reject();
}

static UBYTE is_wall(char code) {
    return code == '#' || (code >= '1' && code <= '4');
}

static void setup_kitchen(void) {
    first_dish = SOUP;
    second_dish = SALAD;
    cookers[SOUP_POT].rule = &soup_pot;
    cookers[STEAK_GRILL].rule = &grill;
    cookers[SANDWICH_PRESS].rule = &press;
    cookers[IRON].rule = &iron;
    if (restaurant == FAST_FOOD) {
        first_dish = BURGER;
        second_dish = SIDE_SALAD;
    } else if (restaurant == FOOD_TRUCK) {
        first_dish = HOT_PANINI;
        second_dish = WAFFLE;
    }
    for (UBYTE i = 0; i < APPLIANCES; i++) {
        cookers[i].active = cookers[i].picture = 0;
    }
    worktop_init();
    // The ticket cells are fully drawn after the queue is initialized.
    kitchen_blit(0,14,0,14,7,2);
    kitchen_blit(19,14,19,14,1,2);
    kitchen_blit(0,16,0,16,20,2);
    for (UBYTE i = 0; i < CELL_COUNT; i++) {
        char tile = layout[i];
        if (tile == '.' && !terrain_detail(i)) {
            i = draw_floor_run(i);
            continue;
        }
        if (tile == '#' && !terrain_detail(i) && restaurant != CUSTOM_KITCHEN) {
            if (restaurant == HALLES && (i == 62 || i == 65 || i == 68)) stamp_cell(18,18,i);
            else stamp_cell(i%10*2,i/10*2,i);
        } else if (is_wall(tile)) {
            draw_terrain(i,tile == '#' ? design.wall : tile-'0',WALL_TERRAIN);
        } else if (tile == '.' || tile == '@') {
            draw_terrain(i,design.floor,FLOOR_TERRAIN);
        } else worktop_fixture(i,0);
        switch (tile) {
            case '@': chef->cell_x = i % 10; chef->cell_y = i / 10; break;
            case BOARD: cutting.cell = i; break;
            case MIXER: mixing.cell = i; break;
            case POT: cookers[SOUP_POT].cell = i; break;
            case GRILL: cookers[STEAK_GRILL].cell = i; break;
            case PANINI_PRESS: cookers[SANDWICH_PRESS].cell = i; break;
            case WAFFLE_IRON: cookers[IRON].cell = i; break;
            case COUNTER: salad_cell = i; break;
            case BURGER_COUNTER: burger_cell = i; break;
            case ISLAND_LEFT: shelves[0] = i; break;
            case ISLAND_RIGHT: shelves[1] = i; break;
        }
    }
}

static void place_chef(void) {
    chef->hand = chef->step = 0;
    chef->facing = DIR_UP;
    chef->actor->pos.x = PX_TO_SUBPX((UINT16)chef->cell_x*16);
    chef->actor->pos.y = PX_TO_SUBPX((UINT16)chef->cell_y*16+8); // Midline actor anchor.
    actor_set_dir(chef->actor, chef->facing, FALSE);
}

void service_init(void) BANKED {
    fixed_camera();
    chef = &chefs[0];
    chef->actor = &PLAYER;
    setup_kitchen();
    place_chef();
    if (coop_role) {
        // Built-in kitchens have no NPCs. Share the player's tiles and use
        // the blue animation set for the second actor in the render list.
        actor_t *partner = &actors[1];
        *partner = PLAYER;
        partner->flags = ACTOR_FLAG_ACTIVE;
        partner->collision_group = 0;
        DL_PUSH_HEAD(actors_active_head, partner);
        load_animations(partner->sprite.ptr, partner->sprite.bank, STATE_PARTNER, partner->animations);
        chef = &chefs[1];
        chef->actor = partner;
        UBYTE start = chefs[0].cell_y * 10 + chefs[0].cell_x;
        UBYTE next = start;
        if (start % 10 < 9 && layout[start+1] == '.') next++;
        else if (start % 10 && layout[start-1] == '.') next--;
        else if (start < 60 && layout[start+10] == '.') next += 10;
        else if (start >= 10 && layout[start-10] == '.') next -= 10;
        chef->cell_x = next % 10;
        chef->cell_y = next / 10;
        place_chef();
    }
    service_fx_init();
    kitchen_drawer_display(TRUE);
    seconds_left = active_level.seconds;
    delivery_frames = reject_frames = 0;
    hUGE_mute_mask = MUSIC_CH_4;
    music_sound_cut_mask(MUSIC_CH_4);
    pause_theme(music_muted);
    kitchen_menu_close();
    service_state = SERVICE_RUNNING;
    served = 0;
    warning_frames = 0;
    second_phase = 0;
    cutting.item = mixing.item = cutting.frames = mixing.frames = burger_stage = alert_frames = 0;
    counter_stage = BARE_COUNTER;
    island_dishes[0] = island_dishes[1] = EMPTY;
    tickets[0] = active_level.orders[0];
    tickets[1] = active_level.count > 1 ? active_level.orders[1] : EMPTY;
    next_ticket = 2;
    draw_hud_clock(TRUE);
    digit(active_level.count, HUD_DIGITS_ROW, 10, HUD_ROW);
    draw_tickets();
}

static void play_chef(UBYTE player, UBYTE direction, UBYTE held, UBYTE pressed) {
    chef = &chefs[player];
    move_chef(direction);
    UBYTE station = chef->step ? NONE : front_station();
    if (pressed & J_A) {
        if (transfer(station)) {
            if (player == (coop_role == GUEST)) draw_item(chef->hand, 18, 16);
        } else reject();
    }
    if (held & J_B) chop(station, pressed);
}

void service_tick(void) BANKED {
    UBYTE keys = joy_pressed;
    if (coop_role) {
        UBYTE tick = coop_frame();
        if (tick == COOP_LEFT) service_state = SERVICE_ABANDONED;
        if (tick != COOP_STEP) return;
        keys = coop_inputs[0].pressed | coop_inputs[1].pressed;
    }
    UBYTE action = kitchen_menu_input(keys);
    if (action == LEAVE_SERVICE) {
        service_state = SERVICE_ABANDONED;
        if (coop_role) coop_leave();
    }
    if (action != CONTINUE_SERVICE) {
        pause_theme(TRUE);
        return;
    }
    pause_theme(music_muted);
    if (delivery_frames && --delivery_frames == 0) hUGE_mute_mask &= ~MUSIC_CH_1;
    if (reject_frames && --reject_frames == 0) hUGE_mute_mask &= ~MUSIC_CH_2;
    if (warning_frames) warning_frames--;
    if (service_fx_active && service_fx_tick()) {
        delivery_note(0xac);
        draw_tickets();
    }
    if (alert_frames && --alert_frames == 0)
        kitchen_blit(HUD_ALERT_COL, HUD_ROW, HUD_ALERT_COL, HUD_ROW, 1, 2);
    for (UBYTE i = 0; i < APPLIANCES; i++) advance_cooker(&cookers[i]);
    if (coop_role) {
        for (UBYTE i = 0; i < 2 && service_state == SERVICE_RUNNING; i++)
            play_chef(i, coop_inputs[i].held, coop_inputs[i].held, coop_inputs[i].pressed);
    } else play_chef(0, recent_joy ? recent_joy : joy, joy, keys);
    // Resolve the pass before testing the deadline on this same frame.
    second_phase += 100;
    if (second_phase >= 5973) {
        second_phase -= 5973;
        seconds_left--;
        draw_hud_clock(FALSE);
        if (!seconds_left && service_state == SERVICE_RUNNING) service_state = SERVICE_EXPIRED;
    } else if (seconds_left <= CLOCK_ALERT_SECONDS && second_phase >= 3000 && second_phase < 3100) {
        // Hide just the clock face on the 30th tick of each remaining second.
        clock_hide_face();
    }
    if (service_state == SERVICE_WON) campaign_finish(seconds_left, second_phase);
}

void service_result(void) BANKED {
    music_hurry = FALSE;
    pause_theme(TRUE);
    fixed_camera();
    digit(served, 18, 14, 12);
    digit(active_level.count, 18, 16, 12);
    if (service_state == SERVICE_WON) {
        delivery_note(0xc1);
        clock_digits(seconds_left, 18, 14, 15);
        for (UBYTE i=0; i<3; i++)
            stamp(i < earned_stars ? 2 : 0,19,6+3*i,8,2,2);
    }
    if (workshop_play == DESIGN_TEST) {
        if (service_state == SERVICE_EXPIRED) workshop_elapsed = active_level.seconds;
        stamp(0,21,0,15,20,1);
        clock_digits(workshop_elapsed,18,14,15);
        stamp(0,22,0,17,20,1);
    }
}
