#pragma bank 255

#include <gb/cgb.h>
#include "campaign.h"
#include "kitchen_menu.h"
#include "screen_tiles.h"
#include "input.h"

#define LEVELS 3

// The menu follows this order. Restaurant IDs remain the keys for scenes and saved medals.
static const UBYTE campaign_order[RESTAURANTS] = {FAST_FOOD, FOOD_TRUCK, PHARE, HALLES};

// Service length, inclusive elapsed-time medals, and the kitchen's actual order queue.
static const service_level_t levels[RESTAURANTS][LEVELS] = {
    {{120, 80, 100, 6, {SOUP,SALAD,SOUP,SALAD,SALAD,SOUP}},
     {95, 55, 75, 5, {SALAD,SALAD,SOUP,SALAD,SOUP}},
     {125, 85, 105, 7, {SOUP,SOUP,SALAD,SOUP,SALAD,SALAD,SOUP}}},
    {{100, 60, 80, 6, {SALAD,SALAD,SOUP,SALAD,SOUP,SALAD}},
     {110, 75, 95, 7, {SOUP,SALAD,SALAD,SALAD,SOUP,SALAD,SOUP}},
     {135, 95, 115, 8, {SOUP,SOUP,SALAD,SALAD,SOUP,SALAD,SOUP,SALAD}}},
    {{110, 75, 95, 5, {BURGER,SIDE_SALAD,BURGER,SIDE_SALAD,BURGER}},
     {125, 85, 105, 6, {SIDE_SALAD,BURGER,BURGER,SIDE_SALAD,SIDE_SALAD,BURGER}},
     {145, 105, 125, 8, {BURGER,BURGER,SIDE_SALAD,BURGER,SIDE_SALAD,SIDE_SALAD,BURGER,BURGER}}},
    {{75, 44, 60, 5, {HOT_PANINI,WAFFLE,HOT_PANINI,WAFFLE,HOT_PANINI}},
     {85, 55, 70, 6, {WAFFLE,HOT_PANINI,WAFFLE,WAFFLE,HOT_PANINI,WAFFLE}},
     {100, 68, 84, 8, {HOT_PANINI,WAFFLE,WAFFLE,HOT_PANINI,HOT_PANINI,WAFFLE,HOT_PANINI,WAFFLE}}}
};

enum page { MAIN_MENU, RESTAURANT, LEVEL, SETTINGS, ERASE_CONFIRM };
enum icon { BOOK, GEAR, LIGHTHOUSE, MARKET, CLOCHE, TRASH };
enum heading { CAMPAIGN, OPTIONS, LE_PHARE, LES_HALLES, FIRST_LEVEL, ERASE = FIRST_LEVEL+LEVELS, CANCEL };
enum destination { STAY, ACCEPT, BACK };

UBYTE menu_destination, restaurant, earned_stars;
service_level_t active_level;
static UBYTE page, main_item, restaurant_index, level, confirm_erase, just_erased;
static UBYTE reveal_time, pulse_time;

// Slot zero starts at A000. Keep campaign medals independent of GB Studio's
// per-build signature, which changes when scenes or scripts are edited.
typedef struct { UINT32 signature; UBYTE stars[RESTAURANTS]; } campaign_save_t;
#define CAMPAIGN_SAVE ((volatile campaign_save_t *)0xA000u)
#define MEDAL_SIGNATURE 0x314B4F59UL
static UBYTE best[RESTAURANTS]; // Three 2-bit scores per restaurant.

static void load_medals(void) {
    SWITCH_RAM(0);
    for (UBYTE i = 0; i < RESTAURANTS; i++)
        best[i] = CAMPAIGN_SAVE->signature == MEDAL_SIGNATURE ? CAMPAIGN_SAVE->stars[i] : 0;
    // Released six-level ROM: GB Studio slot header (9 bytes), then globals.
    if (CAMPAIGN_SAVE->signature == 0x85F1669DUL) {
        UWORD previous = *(volatile UWORD *)0xA00Bu;
        best[PHARE] = previous & 63;
        best[HALLES] = (previous >> 6) & 63;
    }
}

static void save_medals(void) {
    SWITCH_RAM(0);
    for (UBYTE i = 0; i < RESTAURANTS; i++) CAMPAIGN_SAVE->stars[i] = best[i];
    CAMPAIGN_SAVE->signature = MEDAL_SIGNATURE;
}

static UBYTE stars_at(UBYTE place, UBYTE stage) {
    return (best[place] >> (2 * stage)) & 3;
}

static UBYTE missing_prerequisite(void) {
    for (UBYTE i = restaurant_index; i > 0; i--) {
        UBYTE place = campaign_order[i-1];
        for (UBYTE stage = 0; stage < LEVELS; stage++)
            if (!stars_at(place, stage)) return place;
    }
    return RESTAURANTS;
}

void campaign_finish(UBYTE seconds_left, UINT16 fraction) BANKED {
    UBYTE elapsed = active_level.seconds - seconds_left + (fraction != 0);
    earned_stars = elapsed <= active_level.three_stars ? 3 : elapsed <= active_level.two_stars ? 2 : 1;
    if (earned_stars > stars_at(restaurant, level)) {
        UBYTE shift = 2 * level;
        best[restaurant] = (best[restaurant] & ~(3u << shift)) | (earned_stars << shift);
        save_medals();
    }
}

void title_init(void) BANKED {
    fixed_camera();
    load_medals();
    main_item = restaurant_index = level = reveal_time = pulse_time = 0;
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
    static const char * const names[] = {"LE PHARE", "LES HALLES", "FAST FOOD", "FOOD TRUCK"};
    static const char * const finish[] = {"TERMINER LE PHARE", "TERMINER LES HALLES", "TERMINER FAST FOOD", "TERMINER FOOD TRUCK"};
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
        case RESTAURANT: {
            index = restaurant_index;
            restaurant = campaign_order[index];
            count = RESTAURANTS;
            header = "RESTAURANT";
            heading = LE_PHARE+restaurant;
            icon = LIGHTHOUSE+restaurant;
            UBYTE missing = missing_prerequisite();
            if (missing != RESTAURANTS) caption = finish[missing];
            break;
        }
        case LEVEL:
            index = level;
            count = LEVELS;
            header = names[restaurant];
            heading = FIRST_LEVEL+level;
            icon = CLOCHE;
            active_level = levels[restaurant][level];
            level_details();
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
    if (page == RESTAURANT && restaurant >= FAST_FOOD) {
        UBYTE index = restaurant - FAST_FOOD;
        stamp(index*4,50,8,5,4,4);
        stamp(0,54+index*2,0,10,20,2);
    } else {
        stamp((icon%5)*4,18+(icon/5)*4,8,5,4,4);
        stamp(0,28+heading*2,0,10,20,2);
    }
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
                if (missing_prerequisite() != RESTAURANTS) return;
                page = LEVEL;
                break;
            case LEVEL: menu_destination = ACCEPT; return;
            case SETTINGS: page = ERASE_CONFIRM; confirm_erase = just_erased = FALSE; break;
            case ERASE_CONFIRM:
                if (confirm_erase) {
                    for (UBYTE i=0; i<RESTAURANTS; i++) best[i] = 0;
                    save_medals();
                    restaurant_index = level = 0;
                    just_erased = TRUE;
                }
                page = SETTINGS;
                break;
        }
    } else {
        switch (page) {
            case RESTAURANT: index = &restaurant_index; count = RESTAURANTS; break;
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
