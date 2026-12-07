#pragma bank 255

#include <gbdk/platform.h>
#include "actor.h"
#include "campaign.h"
#include "screen_tiles.h"
#include "collision.h"
#include "data_manager.h"
#include "input.h"

// One service tick per vertical blank. The CGB refresh rate is 59.7275 Hz.
#define FRAMES(s) ((UINT16)(((s) * 5973UL + 50UL) / 100UL))
#define CHOP_FRAMES FRAMES(1)
#define READY_FRAMES FRAMES(8)
#define WARNING_FRAMES FRAMES(17)
#define BURNT_FRAMES FRAMES(20)
#define STEP_FRAMES 9

enum station { NONE, TOMATO_BIN, BOARD, CUCUMBER_BIN, POT, BOWL, WINDOW, BIN };

// Read by the kitchen scene's GBVM script and carried through to the result scene.
UBYTE service_finished, service_won;
static UBYTE served, seconds_left, next_ticket, tickets[2], paused;
static UINT16 second_phase, pot_age;
static UBYTE hand, board, chopped_frames, bowl_mask, pot_active;
static UBYTE cell_x, cell_y, step, facing, alert_frames;
static INT8 step_x, step_y;
static UBYTE last_pot_picture;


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
    stamp(hand * 2, 18, 18, 16, 2, 2);
}

static void draw_tickets(void) {
    for (UBYTE i = 0; i != 2; i++) {
        UBYTE type = tickets[i] == SOUP ? 1 : tickets[i] == SALAD ? 2 : 0;
        stamp(type * 6, 26, i ? 14 : 7, 14, 6, 2);
    }
}

static void draw_board(void) {
    UBYTE picture = 0;
    if (board) {
        picture = board == TOMATO ? 1 : 5;
        if (chopped_frames >= CHOP_FRAMES) picture += 3;
        else picture += chopped_frames / 20;
    }
    stamp(picture * 2, 20, 8, 0, 2, 2);
}

static void draw_bowl(void) {
    stamp(bowl_mask * 2, 24, 0, 8, 2, 2);
}

static void draw_pot(void) {
    UBYTE picture = 0;
    if (pot_active) {
        if (pot_age >= BURNT_FRAMES) picture = 5;
        else if (pot_age >= READY_FRAMES)
            picture = 3 + ((pot_age >> (pot_age >= WARNING_FRAMES ? 2 : 4)) & 1);
        else picture = 1 + ((pot_age >> 4) & 1);
    }
    if (picture != last_pot_picture) {
        stamp(picture * 2, 22, 0, 4, 2, 2);
        last_pot_picture = picture;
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

static void advance_pot(void) {
    if (pot_active && pot_age < BURNT_FRAMES) {
        pot_age++;
        if (pot_age == READY_FRAMES) chime(0xc0, 7);
        if (pot_age == WARNING_FRAMES) crackle();
        draw_pot();
    }
}

static UBYTE front_station(void) {
    INT8 x = cell_x, y = cell_y;
    if (facing == DIR_UP) y--;
    if (facing == DIR_DOWN) y++;
    if (facing == DIR_LEFT) x--;
    if (facing == DIR_RIGHT) x++;
    if (y == 0) {
        if (x == 2) return TOMATO_BIN;
        if (x == 4) return BOARD;
        if (x == 6) return CUCUMBER_BIN;
    }
    if (x == 0 && y == 2) return POT;
    if (x == 0 && y == 4) return BOWL;
    if (x == 9 && y == 2) return WINDOW;
    if (x == 9 && y == 4) return BIN;
    return NONE;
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
    if (!board && (hand == TOMATO || hand == CUCUMBER)) {
        board = hand;
        hand = EMPTY;
        chopped_frames = 0;
    } else if (!hand && board && chopped_frames == CHOP_FRAMES) {
        hand = board == TOMATO ? CUT_TOMATO : CUT_CUCUMBER;
        board = EMPTY;
        chopped_frames = 0;
    } else return FALSE;
    draw_board();
    return TRUE;
}

static UBYTE pot_transfer(void) {
    if (!pot_active && hand == CUT_TOMATO) {
        hand = EMPTY;
        pot_active = TRUE;
        pot_age = 0;
    } else if (pot_active && !hand && pot_age >= READY_FRAMES) {
        if (pot_age < BURNT_FRAMES) hand = SOUP;
        pot_active = FALSE;
        pot_age = 0;
    } else return FALSE;
    draw_pot();
    return TRUE;
}

static UBYTE bowl_transfer(void) {
    UBYTE ingredient = hand == CUT_TOMATO ? 1 : hand == CUT_CUCUMBER ? 2 : 0;
    if (ingredient && !(bowl_mask & ingredient)) {
        bowl_mask |= ingredient;
        hand = EMPTY;
    } else if (!hand && bowl_mask == 3) {
        hand = SALAD;
        bowl_mask = 0;
    } else return FALSE;
    draw_bowl();
    return TRUE;
}

static UBYTE deliver(void) {
    if (hand != SOUP && hand != SALAD) return FALSE;
    if (tickets[0] == hand) tickets[0] = tickets[1];
    else if (tickets[1] != hand) return FALSE;
    tickets[1] = next_ticket < active_level.count ? active_level.orders[next_ticket++] : EMPTY;
    hand = EMPTY;
    served++;
    digit(served, 28, 8, 17);
    draw_tickets();
    chime(0x90, 7);
    if (served == active_level.count) service_finished = service_won = TRUE;
    return TRUE;
}

static UBYTE transfer(UBYTE station) {
    switch (station) {
        case TOMATO_BIN:
        case CUCUMBER_BIN:
            if (hand) return FALSE;
            hand = station == TOMATO_BIN ? TOMATO : CUCUMBER;
            return TRUE;
        case BOARD: return board_transfer();
        case POT: return pot_transfer();
        case BOWL: return bowl_transfer();
        case WINDOW: return deliver();
        case BIN:
            if (!hand) return FALSE;
            hand = EMPTY;
            return TRUE;
        default: return FALSE;
    }
}

static void chop(UBYTE station) {
    if (station == BOARD && !hand && board && chopped_frames < CHOP_FRAMES) {
        chopped_frames++;
        if (chopped_frames == 20 || chopped_frames == 40 || chopped_frames == CHOP_FRAMES)
            draw_board();
    } else if (INPUT_B_PRESSED) reject();
}

void service_init(void) BANKED {
    fixed_camera();
    cell_x = 4;
    cell_y = 5;
    facing = DIR_UP;
    PLAYER.pos.x = PX_TO_SUBPX(64);
    PLAYER.pos.y = PX_TO_SUBPX(88); // GB Studio anchors a 16 px actor at its midline.
    actor_set_dir(&PLAYER, facing, FALSE);
    seconds_left = active_level.seconds;
    step = served = service_finished = service_won = paused = 0;
    second_phase = pot_age = 0;
    hand = board = chopped_frames = bowl_mask = pot_active = alert_frames = 0;
    last_pot_picture = 0;
    tickets[0] = active_level.orders[0];
    tickets[1] = active_level.orders[1];
    next_ticket = 2;
    clock_digits(28, 2, 17);
    digit(active_level.count, 28, 10, 17);
    draw_tickets();
    if (restaurant) {
        for (UBYTE x=2; x<=8; x+=3) stamp(14,18,x*2,12,2,2);
    }
}

void service_tick(void) BANKED {
    if (INPUT_START_PRESSED) {
        paused = !paused;
        if (paused) stamp(0, 29, 0, 14, 20, 2);
        else {
            stamp(0, 14, 0, 14, 20, 2);
            draw_tickets();
        }
        return;
    }
    if (paused) return;
    if (alert_frames && --alert_frames == 0) stamp(0, 18, 12, 17, 1, 1);
    advance_pot();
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
        if (!seconds_left) service_finished = TRUE;
    }
    if (service_won) campaign_finish(seconds_left, second_phase);
}

void service_result(void) BANKED {
    fixed_camera();
    digit(served, 18, 14, 12);
    digit(active_level.count, 18, 16, 12);
    if (service_won) {
        clock_digits(18, 14, 15);
        for (UBYTE i=0; i<3; i++)
            stamp(i < earned_stars ? 2 : 0,19,6+3*i,8,2,2);
    }
}
