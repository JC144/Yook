#pragma bank 255

#include <gb/cgb.h>
#include "campaign.h"
#include "kitchen_menu.h"
#include "screen_tiles.h"
#include "input.h"
#include "load_save.h"
#include "vm.h"
#include "data/game_globals.h"

#define RESTAURANTS 2
#define LEVELS 3

// Service length, inclusive elapsed-time medals, and the kitchen's actual order queue.
static const service_level_t levels[RESTAURANTS][LEVELS] = {
    {{120, 80, 100, 6, {SOUP,SALAD,SOUP,SALAD,SALAD,SOUP}},
     {95, 55, 75, 5, {SALAD,SALAD,SOUP,SALAD,SOUP}},
     {125, 85, 105, 7, {SOUP,SOUP,SALAD,SOUP,SALAD,SALAD,SOUP}}},
    {{100, 60, 80, 6, {SALAD,SALAD,SOUP,SALAD,SOUP,SALAD}},
     {110, 75, 95, 7, {SOUP,SALAD,SALAD,SALAD,SOUP,SALAD,SOUP}},
     {135, 95, 115, 8, {SOUP,SOUP,SALAD,SALAD,SOUP,SALAD,SOUP,SALAD}}}
};

enum page { MAIN_MENU, RESTAURANT, LEVEL, SETTINGS, ERASE_CONFIRM };
enum icon { BOOK, GEAR, LIGHTHOUSE, MARKET, CLOCHE, TRASH };
enum heading { CAMPAIGN, OPTIONS, LE_PHARE, LES_HALLES, FIRST_LEVEL, ERASE = FIRST_LEVEL+LEVELS, CANCEL };
enum destination { STAY, ACCEPT, BACK };

UBYTE menu_destination, restaurant, earned_stars;
service_level_t active_level;
static UBYTE page, main_item, level, confirm_erase, just_erased;
static UBYTE reveal_time, pulse_time;

static UBYTE stars_at(UBYTE place, UBYTE stage) {
    return (VM_GLOBAL(VAR_ETOILES) >> (2 * (place * LEVELS + stage))) & 3;
}

static UBYTE restaurant_open(void) {
    for (UBYTE place = 0; place < restaurant; place++)
        for (UBYTE stage = 0; stage < LEVELS; stage++)
            if (!stars_at(place, stage)) return FALSE;
    return TRUE;
}

void campaign_finish(UBYTE seconds_left, UINT16 fraction) BANKED {
    UBYTE elapsed = active_level.seconds - seconds_left + (fraction != 0);
    earned_stars = elapsed <= active_level.three_stars ? 3 : elapsed <= active_level.two_stars ? 2 : 1;
    if (earned_stars > stars_at(restaurant, level)) {
        UBYTE shift = 2 * (restaurant * LEVELS + level);
        UWORD mask = (UWORD)3 << shift;
        VM_GLOBAL(VAR_ETOILES) = (VM_GLOBAL(VAR_ETOILES) & ~mask) | ((UWORD)earned_stars << shift);
        data_save(0);
    }
}

void title_init(void) BANKED {
    fixed_camera();
    VM_GLOBAL(VAR_ETOILES) = 0;
    data_peek(0, VAR_ETOILES, 1, &VM_GLOBAL(VAR_ETOILES));
    main_item = restaurant = level = reveal_time = pulse_time = 0;
    page = MAIN_MENU;
    menu_destination = STAY;
}

static void reveal_cook(UBYTE x, UBYTE height) {
    UBYTE rows = (height+7u)/8u;
    stamp(x, (height & 4) ? 23 : 18, x, 8-rows, 6, rows);
}

void title_tick(void) BANKED {
    // Both cooks emerge from behind the enamel sign in four-pixel increments.
    if (reveal_time < 64) {
        reveal_time++;
        if (!(reveal_time & 3)) {
            if (reveal_time >= 8 && reveal_time <= 44)
                reveal_cook(4, reveal_time-4);
            if (reveal_time >= 20 && reveal_time <= 56)
                reveal_cook(10, reveal_time-16);
        }
    }
    static const palette_color_t glow[] = {
        RGB(6,5,7), RGB(8,7,8), RGB(10,9,9), RGB(12,10,10),
        RGB(14,12,11), RGB(16,14,12), RGB(18,16,14), RGB(20,18,15)
    };
    if (!(pulse_time & 7)) {
        UBYTE phase = pulse_time >> 3;
        set_bkg_palette_entry(4,3,glow[phase < 8 ? phase : 15-phase]);
    }
    pulse_time = (pulse_time+1) & 127;
    if (INPUT_START_PRESSED) menu_destination = ACCEPT;
}

static UBYTE glyph(char c) {
    if (c >= 'A' && c <= 'Z') return c-'A';
    if (c >= '0' && c <= '9') return 26+c-'0';
    if (c == '/') return 37;
    if (c == ':') return 38;
    if (c == '~') return 39;  // É
    return 36;
}

static void text_at(UBYTE x, UBYTE y, const char *s) {
    while (*s) {
        UBYTE tile = glyph(*s++);
        stamp(tile%20,26+tile/20,x++,y,1,1);
    }
}

static void center(UBYTE row, const char *s) {
    UBYTE n = 0;
    while (s[n]) n++;
    text_at((20-n)/2,row,s);
}

static void level_details(void) {
    char details[] = "0 PLATS  0:00";
    UBYTE medals = stars_at(restaurant,level);
    for (UBYTE i=0; i<3; i++)
        stamp(i < medals ? 6 : 4,22,6+i*3,13,2,2);
    details[0] += active_level.count;
    details[9] += active_level.seconds / 60;
    UBYTE sec = active_level.seconds % 60;
    details[11] += sec / 10;
    details[12] += sec % 10;
    center(16,details);
}

static void draw_menu(void) {
    UBYTE icon = BOOK, heading = CAMPAIGN, index = 0, count = 1;
    const char *caption = "";
    const char *header = "MENU";
    // Restore only the bands containing variable content from the blank paper.
    stamp(0,2,0,2,20,1);
    stamp(0,4,0,4,20,1);
    stamp(0,13,0,13,20,2);
    stamp(0,16,0,16,20,1);
    switch (page) {
        case MAIN_MENU:
            index = main_item;
            count = 2;
            heading = main_item ? OPTIONS : CAMPAIGN;
            icon = main_item ? GEAR : BOOK;
            break;
        case RESTAURANT:
            index = restaurant;
            count = RESTAURANTS;
            header = "RESTAURANT";
            heading = LE_PHARE+restaurant;
            icon = LIGHTHOUSE+restaurant;
            if (!restaurant_open()) caption = "TERMINER LE PHARE";
            break;
        case LEVEL:
            index = level;
            count = LEVELS;
            header = restaurant ? "LES HALLES" : "LE PHARE";
            heading = FIRST_LEVEL+level;
            icon = CLOCHE;
            active_level = levels[restaurant][level];
            level_details();
            center(4,"SELECT RECETTES");
            break;
        case SETTINGS:
            header = "SETTINGS";
            icon = TRASH;
            heading = ERASE;
            caption = just_erased ? "DONN~ES EFFAC~ES" : "LES DONN~ES";
            break;
        case ERASE_CONFIRM:
            header = "EFFACER LES DONN~ES";
            icon = TRASH;
            heading = confirm_erase ? ERASE : CANCEL;
            index = confirm_erase;
            count = 2;
            break;
    }
    center(2,header);
    stamp((icon%5)*4,18+(icon/5)*4,8,5,4,4);
    stamp(0,28+heading*2,0,10,20,2);
    if (index) stamp(8,22,1,11,1,1);
    if (index+1<count) stamp(9,22,18,11,1,1);
    if (*caption) center(13,caption);
}

void menu_init(void) BANKED {
    fixed_camera();
    menu_destination = STAY;
    draw_menu();
}

void menu_tick(void) BANKED {
    UBYTE *index = &main_item, count = 2;
    if (page == LEVEL && recipe_book_input()) return;
    if (INPUT_B_PRESSED) {
        switch (page) {
            case MAIN_MENU: menu_destination = BACK; return;
            case RESTAURANT: case SETTINGS: page = MAIN_MENU; break;
            case LEVEL: page = RESTAURANT; break;
            case ERASE_CONFIRM: page = SETTINGS; break;
        }
    } else if (INPUT_A_PRESSED || INPUT_START_PRESSED) {
        switch (page) {
            case MAIN_MENU: page = main_item ? SETTINGS : RESTAURANT; just_erased = FALSE; break;
            case RESTAURANT:
                if (!restaurant_open()) return;
                page = LEVEL;
                break;
            case LEVEL: menu_destination = ACCEPT; return;
            case SETTINGS: page = ERASE_CONFIRM; confirm_erase = just_erased = FALSE; break;
            case ERASE_CONFIRM:
                if (confirm_erase) {
                    data_clear(0);
                    VM_GLOBAL(VAR_ETOILES) = restaurant = level = 0;
                    just_erased = TRUE;
                }
                page = SETTINGS;
                break;
        }
    } else {
        switch (page) {
            case RESTAURANT: index = &restaurant; count = RESTAURANTS; break;
            case LEVEL: index = &level; count = LEVELS; break;
            case ERASE_CONFIRM: index = &confirm_erase; break;
            case SETTINGS: return;
        }
        if (INPUT_LEFT_PRESSED && *index) (*index)--;
        else if (INPUT_RIGHT_PRESSED && *index+1<count) (*index)++;
        else return;
        if (page == RESTAURANT) level = 0;
    }
    draw_menu();
}

void result_tick(void) BANKED {
    if (INPUT_B_PRESSED) menu_destination = BACK;
    else menu_destination = INPUT_A_PRESSED ? ACCEPT : STAY;
}
