#pragma bank 255

#include <gbdk/platform.h>
#include "actor.h"
#include "campaign.h"
#include "screen_tiles.h"
#include "collision.h"
#include "data_manager.h"
#include "input.h"
#include "kitchen_menu.h"
#include "kitchen_layouts.h"

// One service tick per vertical blank. The CGB refresh rate is 59.7275 Hz.
#define FRAMES(s) ((UINT16)(((s) * 5973UL + 50UL) / 100UL))
#define CHOP_FRAMES FRAMES(1)
#define STEP_FRAMES 9

enum station { NONE = 0, TOMATO_BIN = 'T', BOARD = 'D', CUCUMBER_BIN = 'C', BOWL_STACK = 'B',
    POT = 'M', COUNTER = 'S', PLATE_STACK = 'A', WINDOW = 'G', BIN = 'X', ISLAND_LEFT = 'I',
    ISLAND_RIGHT = 'J', BUN_BIN = 'N', STEAK_BIN = 'K', LETTUCE_BIN = 'L', BURGER_COUNTER = 'U',
    PANINI_BIN = 'P', MIX_BIN = 'F', PANINI_PRESS = 'H', WAFFLE_IRON = 'W' };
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
    UBYTE active, picture, cell, strip;
} cooker_t;
static cooker_t cookers[2];
static const char *layout;
static UBYTE board_cell, salad_cell, burger_cell, shelves[2], burger_stage;
static UBYTE first_dish, second_dish;

// The shared service script routes these outcomes to the corresponding scene.
enum service_state { SERVICE_RUNNING, SERVICE_WON, SERVICE_EXPIRED, SERVICE_ABANDONED };
UBYTE service_state;
static UBYTE served, seconds_left, next_ticket, tickets[2];
static UINT16 second_phase;
static UBYTE hand, board, chopped_frames, counter_stage;
static UBYTE island_dishes[2];
static UBYTE cell_x, cell_y, step, facing, alert_frames;
static INT8 step_x, step_y;
static void stamp_cell(UBYTE sx, UBYTE sy, UBYTE cell) {
    stamp(sx, sy, (cell % 10)*2, (cell / 10)*2, 2, 2);
}

static void digit(UBYTE value, UBYTE row, UBYTE x, UBYTE y) {
    stamp(value, row, x, y, 1, 1);
}

static void clock_digits(UBYTE row, UBYTE x, UBYTE y) {
    UBYTE seconds = seconds_left;
    UBYTE minutes = 0;
    while (seconds >= 60) { minutes++; seconds -= 60; }
    digit(minutes, row, x, y);
    digit(seconds / 10, row, x+2, y);
    digit(seconds % 10, row, x+3, y);
}

static void draw_hand(void) {
    if (hand < BUN) stamp(hand * 2, 18, 18, 16, 2, 2);
    else {
        UBYTE i = hand - BUN;
        stamp((i % 10)*2, 30+(i / 10)*2, 18, 16, 2, 2);
    }
}

static void draw_tickets(void) {
    for (UBYTE i = 0; i != 2; i++) {
        UBYTE type = tickets[i] == first_dish ? 1 : tickets[i] == second_dish ? 2 : 0;
        stamp(type * 6, 26, i ? 14 : 7, 14, 6, 2);
    }
}

static void draw_board(void) {
    UBYTE picture = 0;
    if (board) {
        picture = board == CUCUMBER ? 5 : 1;
        if (chopped_frames >= CHOP_FRAMES) picture += 3;
        else picture += chopped_frames / 20;
    }
    stamp_cell(picture * 2, 20, board_cell);
}

static void draw_cooker(cooker_t *c) {
    UBYTE picture = 0;
    if (c->active) {
        if (c->age >= c->rule->burnt) picture = 5;
        else if (c->age >= c->rule->ready)
            picture = 3 + ((c->age >> (c->age >= c->rule->warn ? 2 : 4)) & 1);
        else picture = 1 + ((c->age >> 4) & 1);
    }
    if (picture != c->picture) {
        stamp_cell(picture * 2, c->strip, c->cell);
        c->picture = picture;
    }
}

// Independent hardware envelopes keep cues short without blocking the game clock.
static void chime(UBYTE pitch, UBYTE octave) {
    NR52_REG = 0x80;
    NR50_REG = 0x77;
    NR51_REG |= 0x22;
    NR21_REG = 0x88;
    NR22_REG = 0xa2;
    NR23_REG = pitch;
    NR24_REG = 0x80 | octave;
}

static void crackle(void) {
    NR52_REG = 0x80;
    NR50_REG = 0x77;
    NR51_REG |= 0x88;
    NR42_REG = 0xa2;
    NR43_REG = 0x37;
    NR44_REG = 0x80;
}

static void reject(void) {
    chime(0x20, 3);
    stamp(10, 28, 12, 17, 1, 1);
    alert_frames = 12;
}

static void advance_cooker(cooker_t *c) {
    if (c->active && c->age < c->rule->burnt) {
        c->age++;
        if (c->age == c->rule->ready) chime(0xc0, 7);
        if (c->age == c->rule->warn) crackle();
        draw_cooker(c);
    }
}

static UBYTE front_station(void) {
    INT8 x = cell_x, y = cell_y;
    if (facing == DIR_UP) y--;
    if (facing == DIR_DOWN) y++;
    if (facing == DIR_LEFT) x--;
    if (facing == DIR_RIGHT) x++;
    return layout[(UBYTE)y * 10 + (UBYTE)x];
}

static void move_chef(void) {
    if (!step) {
        if (INPUT_RECENT_UP) facing = DIR_UP;
        else if (INPUT_RECENT_DOWN) facing = DIR_DOWN;
        else if (INPUT_RECENT_LEFT) facing = DIR_LEFT;
        else if (INPUT_RECENT_RIGHT) facing = DIR_RIGHT;
        else return;
        actor_set_dir(&PLAYER, facing, FALSE);
        step_x = (facing == DIR_RIGHT) - (facing == DIR_LEFT);
        step_y = (facing == DIR_DOWN) - (facing == DIR_UP);
        UBYTE x = cell_x + step_x, y = cell_y + step_y;
        if (y >= 7 || x >= 10 || (tile_at(x*2, y*2) & COLLISION_ALL)) return;
        step = STEP_FRAMES;
    }
    // Eight 2 px increments and a one-frame landing give a 0.15 s cadence.
    if (step > 1) {
        PLAYER.pos.x += step_x * PX_TO_SUBPX(2);
        PLAYER.pos.y += step_y * PX_TO_SUBPX(2);
    }
    if (--step == 0) {
        cell_x += step_x;
        cell_y += step_y;
    }
}

static UBYTE board_transfer(void) {
    if (!board && (hand == TOMATO || hand == CUCUMBER || hand == WAFFLE_MIX)) {
        board = hand;
        hand = EMPTY;
        chopped_frames = 0;
    } else if (!hand && board && chopped_frames == CHOP_FRAMES) {
        hand = board == TOMATO ? CUT_TOMATO : board == WAFFLE_MIX ? BATTER : CUT_CUCUMBER;
        board = EMPTY;
        chopped_frames = 0;
    } else return FALSE;
    draw_board();
    return TRUE;
}

static UBYTE cooker_transfer(cooker_t *c) {
    if (!c->active && hand == c->rule->raw) {
        hand = EMPTY;
        c->active = TRUE;
        c->age = 0;
    } else if (c->active && hand == c->rule->vessel && c->age >= c->rule->ready && c->age < c->rule->burnt) {
        hand = c->rule->cooked;
        c->active = FALSE;
    } else if (c->active && !hand && c->age >= c->rule->burnt) {
        c->active = FALSE;
    } else return FALSE;
    draw_cooker(c);
    return TRUE;
}

static UBYTE counter_transfer(void) {
    if (hand == EMPTY_PLATE && counter_stage == BARE_COUNTER) {
        counter_stage = PLATE_ON_COUNTER;
        hand = EMPTY;
    } else if (hand == CUT_TOMATO && (counter_stage == PLATE_ON_COUNTER || counter_stage == PLATED_CUCUMBER)) {
        counter_stage = counter_stage == PLATE_ON_COUNTER ? PLATED_TOMATO : PLATED_SALAD;
        hand = EMPTY;
    } else if (hand == (restaurant == FAST_FOOD ? LETTUCE : CUT_CUCUMBER) &&
               (counter_stage == PLATE_ON_COUNTER || counter_stage == PLATED_TOMATO)) {
        counter_stage = counter_stage == PLATE_ON_COUNTER ? PLATED_CUCUMBER : PLATED_SALAD;
        hand = EMPTY;
    } else if (!hand && (counter_stage == PLATE_ON_COUNTER || counter_stage == PLATED_SALAD)) {
        hand = counter_stage == PLATED_SALAD ? second_dish : EMPTY_PLATE;
        counter_stage = BARE_COUNTER;
    } else return FALSE;
    stamp_cell(counter_stage * 2, 24, salad_cell);
    return TRUE;
}

static UBYTE burger_transfer(void) {
    enum { NO_BUN, OPEN_BUN, WITH_STEAK, WITH_TOMATO, COMPLETE };
    if (hand == BUN && burger_stage == NO_BUN) burger_stage = OPEN_BUN;
    else if (hand == GRILLED_STEAK && (burger_stage == OPEN_BUN || burger_stage == WITH_TOMATO))
        burger_stage = burger_stage == OPEN_BUN ? WITH_STEAK : COMPLETE;
    else if (hand == CUT_TOMATO && (burger_stage == OPEN_BUN || burger_stage == WITH_STEAK))
        burger_stage = burger_stage == OPEN_BUN ? WITH_TOMATO : COMPLETE;
    else if (!hand && (burger_stage == COMPLETE || burger_stage == OPEN_BUN)) {
        hand = burger_stage == COMPLETE ? BURGER : BUN;
        burger_stage = NO_BUN;
        stamp_cell(0, 36, burger_cell);
        return TRUE;
    } else return FALSE;
    hand = EMPTY;
    stamp_cell(burger_stage*2, 36, burger_cell);
    return TRUE;
}

static UBYTE ready_dish(UBYTE item) {
    return item == first_dish || item == second_dish;
}

static UBYTE island_transfer(UBYTE slot) {
    UBYTE cell = shelves[slot];
    if (ready_dish(hand) && island_dishes[slot] == EMPTY) {
        island_dishes[slot] = hand;
        stamp_cell(hand == first_dish ? 12 : 14, 22, cell);
        hand = EMPTY;
    } else if (hand == EMPTY && island_dishes[slot] != EMPTY) {
        hand = island_dishes[slot];
        island_dishes[slot] = EMPTY;
        stamp_cell((cell % 10)*2, (cell / 10)*2, cell);
    } else return FALSE;
    return TRUE;
}

static UBYTE deliver(void) {
    if (!ready_dish(hand)) return FALSE;
    if (tickets[0] == hand) tickets[0] = tickets[1];
    else if (tickets[1] != hand) return FALSE;
    tickets[1] = next_ticket < active_level.count ? active_level.orders[next_ticket++] : EMPTY;
    hand = EMPTY;
    served++;
    digit(served, 28, 8, 17);
    draw_tickets();
    chime(0x90, 7);
    if (served == active_level.count) service_state = SERVICE_WON;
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
        case BOARD: return board_transfer();
        case POT: case PANINI_PRESS: return cooker_transfer(&cookers[0]);
        case WAFFLE_IRON: return cooker_transfer(&cookers[1]);
        case BURGER_COUNTER: return burger_transfer();
        case COUNTER: return counter_transfer();
        case ISLAND_LEFT: return island_transfer(0);
        case ISLAND_RIGHT: return island_transfer(1);
        case WINDOW: return deliver();
        case BIN:
            if (!hand) return FALSE;
            hand = EMPTY;
            return TRUE;
        default: return FALSE;
    }
    if (hand) return FALSE;
    hand = supply;
    return TRUE;
}

static void chop(UBYTE station) {
    if (station == BOARD && !hand && board && chopped_frames < CHOP_FRAMES) {
        chopped_frames++;
        if (chopped_frames == 20 || chopped_frames == 40 || chopped_frames == CHOP_FRAMES)
            draw_board();
    } else if (INPUT_B_PRESSED) reject();
}

static void setup_kitchen(void) {
    layout = quay_layout;
    first_dish = SOUP;
    second_dish = SALAD;
    cookers[0].rule = &soup_pot;
    if (restaurant == FAST_FOOD) {
        layout = fast_food_layout;
        first_dish = BURGER;
        second_dish = SIDE_SALAD;
        cookers[0].rule = &grill;
    } else if (restaurant == FOOD_TRUCK) {
        layout = food_truck_layout;
        first_dish = HOT_PANINI;
        second_dish = WAFFLE;
        cookers[0].rule = &press;
        cookers[1].rule = &iron;
    }
    cookers[0].strip = 22;
    cookers[1].strip = 34;
    for (UBYTE i = 0; i < 2; i++) cookers[i].active = cookers[i].picture = 0;
    for (UBYTE i = 0; i < 70; i++) {
        switch (layout[i]) {
            case '@': cell_x = i % 10; cell_y = i / 10; break;
            case BOARD: board_cell = i; break;
            case POT: case PANINI_PRESS: cookers[0].cell = i; break;
            case WAFFLE_IRON: cookers[1].cell = i; break;
            case COUNTER: salad_cell = i; break;
            case BURGER_COUNTER: burger_cell = i; break;
            case ISLAND_LEFT: shelves[0] = i; break;
            case ISLAND_RIGHT: shelves[1] = i; break;
        }
    }
}

void service_init(void) BANKED {
    fixed_camera();
    setup_kitchen();
    facing = DIR_UP;
    PLAYER.pos.x = PX_TO_SUBPX((UINT16)cell_x*16);
    PLAYER.pos.y = PX_TO_SUBPX((UINT16)cell_y*16+8); // Midline actor anchor.
    actor_set_dir(&PLAYER, facing, FALSE);
    seconds_left = active_level.seconds;
    kitchen_menu_close();
    service_state = SERVICE_RUNNING;
    step = served = 0;
    second_phase = 0;
    hand = board = chopped_frames = burger_stage = alert_frames = 0;
    counter_stage = BARE_COUNTER;
    island_dishes[0] = island_dishes[1] = EMPTY;
    tickets[0] = active_level.orders[0];
    tickets[1] = active_level.orders[1];
    next_ticket = 2;
    clock_digits(28, 2, 17);
    digit(active_level.count, 28, 10, 17);
    draw_tickets();
    if (restaurant == HALLES) {
        for (UBYTE x=2; x<=8; x+=3) stamp(18,18,x*2,12,2,2);
    }
}

void service_tick(void) BANKED {
    UBYTE action = kitchen_menu_input();
    if (action == LEAVE_SERVICE) service_state = SERVICE_ABANDONED;
    if (action != CONTINUE_SERVICE) return;
    if (alert_frames && --alert_frames == 0) stamp(0, 18, 12, 17, 1, 1);
    advance_cooker(&cookers[0]);
    if (restaurant == FOOD_TRUCK) advance_cooker(&cookers[1]);
    move_chef();
    UBYTE station = step ? NONE : front_station();
    if (INPUT_A_PRESSED) {
        if (transfer(station)) draw_hand();
        else reject();
    }
    if (INPUT_B) chop(station);
    // Resolve the pass before testing the deadline on this same frame.
    second_phase += 100;
    if (second_phase >= 5973) {
        second_phase -= 5973;
        seconds_left--;
        clock_digits(28, 2, 17);
        if (!seconds_left && service_state == SERVICE_RUNNING) service_state = SERVICE_EXPIRED;
    }
    if (service_state == SERVICE_WON) campaign_finish(seconds_left, second_phase);
}

void service_result(void) BANKED {
    fixed_camera();
    digit(served, 18, 14, 12);
    digit(active_level.count, 18, 16, 12);
    if (service_state == SERVICE_WON) {
        clock_digits(18, 14, 15);
        for (UBYTE i=0; i<3; i++)
            stamp(i < earned_stars ? 2 : 0,19,6+3*i,8,2,2);
    }
}
