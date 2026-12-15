#pragma bank 255
#include "ui_text.h"

#include <gb/cgb.h>
#include "campaign.h"
#include "coop.h"
#include "kitchen_menu.h"
#include "menu_card.h"
#include "input.h"
#include "palette.h"
#include "workshop.h"
#include "ui.h"
#include "menu_lettering.h"
#include "yook_music.h"
#include <string.h>

#define STORY_TABLES
#include "story_data.h"

enum page { MAIN_MENU, RESTAURANT, LEVEL, SETTINGS, ERASE_CONFIRM, WORKSHOP, LINK_ROLE, LINK_WAIT, LINK_ERROR };
enum destination { STAY, ACCEPT, BACK };

static const struct { UBYTE page, icon; const char *title; } main_choices[] = {
    { RESTAURANT, BOOK, TXT_MENU_STORY },
    { LINK_ROLE, LINK_CABLE, TXT_MENU_MULTI },
    { WORKSHOP, KITCHEN_PLAN, TXT_MENU_EDITOR },
    { SETTINGS, GEAR, TXT_MENU_SETTINGS }
};
#define MAIN_COUNT (sizeof(main_choices) / sizeof(main_choices[0]))

UBYTE menu_destination, restaurant, earned_stars;
UBYTE menu_glyphs[MENU_GLYPHS], menu_glyph_attrs[MENU_GLYPHS];
UBYTE menu_scratch[MENU_SCRATCH_BYTES];
service_level_t active_level;
static UBYTE page, main_item, restaurant_index, level, confirm_erase, just_erased;
static UBYTE reveal_time, pulse_time, result_frames;
static UBYTE join_game, setting;
enum { MUSIC_SETTING, ERASE_SETTING, SETTINGS_COUNT };
UBYTE music_muted;

static UBYTE multi_menu(void) { return main_choices[main_item].page == LINK_ROLE; }

static UBYTE restaurant_count(void) {
    return STORY_RESTAURANTS + (!multi_menu() && library_count(TRUE) != 0);
}

// Slot zero starts at A000. Keep campaign medals independent of GB Studio's
// per-build signature, which changes when scenes or scripts are edited.
// Append the preference without changing any medal offsets. Blank and legacy
// saves start with music on. Erasing medals leaves the preference alone.
typedef struct { UINT32 signature; UBYTE stars[STORY_SAVE_BYTES]; UWORD music; } campaign_save_t;
#define MUSIC_OFF 0x4D55u
#define CAMPAIGN_SAVE ((volatile campaign_save_t *)0xA000u)
#include "legacy_medals.h"
#define MEDAL_SIGNATURE 0x334B4F59UL
#define SAVED_REVISIONS ((volatile UINT32 *)MEDAL_REVISIONS_ADDR)
// Write-ahead log in bank zero after the v3 owner table. The packed bytes
// also cover a complete erase. Replaying a migration is idempotent even
// if the v3 signature was only partly written. Music stays outside the log.
typedef struct {
    UBYTE migrate, slot;
    UINT32 owner;
    UBYTE stars[STORY_SAVE_BYTES];
} medal_update_t;
typedef struct {
    UBYTE committed;
    medal_update_t update;
    UWORD checksum;
} medal_log_t;
#define MEDAL_LOG_ADDR 0xB200u
#define MEDAL_LOG ((volatile medal_log_t *)MEDAL_LOG_ADDR)
#define MEDAL_COMMIT 0xD4
#define ERASE_SLOT (4 * STORY_SAVE_BYTES)
typedef char check_medal_bounds[(sizeof(campaign_save_t) <= 0x100u &&
    MEDAL_REVISIONS_ADDR + sizeof(legacy_medals) <= MEDAL_LOG_ADDR &&
    MEDAL_LOG_ADDR + sizeof(medal_log_t) <= 0xC000u &&
    sizeof(legacy_medals) == ERASE_SLOT * sizeof(UINT32)) ? 1 : -1];
static UBYTE best[STORY_SAVE_BYTES];

static UWORD medal_checksum(void) {
    volatile UBYTE *p = (volatile UBYTE *)&MEDAL_LOG->update;
    UWORD sum = 0x594D;
    for (UBYTE i = 0; i < sizeof(medal_update_t); i++) {
        sum = (sum << 5) | (sum >> 11);
        sum += *p++;
    }
    return sum;
}

static void apply_medals(void) {
    volatile medal_update_t *u = &MEDAL_LOG->update;
    if (MEDAL_LOG->committed != MEDAL_COMMIT || u->slot > ERASE_SLOT ||
        u->migrate > 1 || MEDAL_LOG->checksum != medal_checksum()) return;
    if (u->migrate) memcpy((void *)SAVED_REVISIONS, legacy_medals, sizeof(legacy_medals));
    if (u->slot < ERASE_SLOT) SAVED_REVISIONS[u->slot] = u->owner;
    memcpy((void *)CAMPAIGN_SAVE->stars, (const void *)u->stars, sizeof(best));
    // Only migration changes the signature. Keep the 32-bit store in a
    // separate block: SDCC can reuse its incremented L for the next byte.
    if (u->migrate) CAMPAIGN_SAVE->signature = MEDAL_SIGNATURE;
    MEDAL_LOG->committed = 0;
}

static void load_medals(void) {
    SWITCH_RAM(0);
    apply_medals();
    memset(best, 0, sizeof(best));
    if (CAMPAIGN_SAVE->signature == MEDAL_SIGNATURE || CAMPAIGN_SAVE->signature == 0x324B4F59UL)
        memcpy(best, (const void *)CAMPAIGN_SAVE->stars, sizeof(best));
    // Original twelve stages used the first three slots of each four-slot group.
    if (CAMPAIGN_SAVE->signature == 0x314B4F59UL)
        for (UBYTE i = 0; i < 4; i++) best[i] = CAMPAIGN_SAVE->stars[i] & 63;
    // Released six-level ROM: GB Studio slot header (9 bytes), then globals.
    if (CAMPAIGN_SAVE->signature == 0x85F1669DUL) {
        UWORD previous = *(volatile UWORD *)0xA00Bu;
        best[PHARE] = previous & 63;
        best[HALLES] = (previous >> 6) & 63;
    }
}

static void save_medals(UBYTE stage) {
    SWITCH_RAM(0);
    volatile medal_update_t *u = &MEDAL_LOG->update;
    MEDAL_LOG->committed = 0;
    u->migrate = CAMPAIGN_SAVE->signature != MEDAL_SIGNATURE;
    u->slot = stage < STORY_LEVELS ? story_levels[stage].slot : ERASE_SLOT;
    u->owner = stage < STORY_LEVELS ? story_levels[stage].revision : 0;
    memcpy((void *)u->stars, best, sizeof(best));
    MEDAL_LOG->checksum = medal_checksum();
    MEDAL_LOG->committed = MEDAL_COMMIT;
    apply_medals();
}

static UBYTE stars_at(UBYTE stage) {
    UBYTE slot = story_levels[stage].slot;
    SWITCH_RAM(0);
    UINT32 owner = CAMPAIGN_SAVE->signature == MEDAL_SIGNATURE ? SAVED_REVISIONS[slot] : legacy_medals[slot];
    if (owner != story_levels[stage].revision) return 0;
    return (best[slot >> 2] >> (2 * (slot & 3))) & 3;
}

static UBYTE selected_stage(void) {
    return story_places[restaurant_index].first + level;
}

static void select_level(void) {
    story_load(selected_stage());
}

// Search from start, wrapping within the restaurant before unlocking the next one.
static UBYTE unfinished_level(UBYTE place, UBYTE start) {
    UBYTE count = story_places[place].count;
    for (UBYTE i = 0; i < count; i++) {
        if (start == count) start = 0;
        if (!stars_at(story_places[place].first + start)) return start;
        start++;
    }
    return count;
}

static UBYTE missing_prerequisite(void) {
    for (UBYTE i = restaurant_index; i > 0; i--) {
        UBYTE place = i-1;
        if (unfinished_level(place, 0) < story_places[place].count) return place;
    }
    return STORY_RESTAURANTS;
}

static void select_next_unfinished(void) {
    for (UBYTE place = restaurant_index; place < STORY_RESTAURANTS; place++) {
        UBYTE next = unfinished_level(place, place == restaurant_index ? level + 1 : 0);
        if (next < story_places[place].count) {
            restaurant_index = place;
            level = next;
            return;
        }
    }
}

static UBYTE elapsed_seconds(UBYTE seconds_left, UINT16 fraction) {
    // Delivery wins on the last tick, even if the clock retains a fractional tick.
    UWORD elapsed = active_level.seconds;
    if (seconds_left) elapsed = elapsed - seconds_left + (fraction != 0);
    return (UBYTE)elapsed;
}

void campaign_finish(UBYTE seconds_left, UINT16 fraction) BANKED {
    UBYTE elapsed = elapsed_seconds(seconds_left, fraction);
    earned_stars = elapsed <= active_level.three_stars ? 3 : elapsed <= active_level.two_stars ? 2 : 1;
    if (coop_role) return;
    if (workshop_play) {
        workshop_elapsed = elapsed;
        workshop_medal(earned_stars);
        return;
    }
    UBYTE stage = selected_stage(), slot = story_levels[stage].slot;
    if (earned_stars > stars_at(stage)) {
        UBYTE shift = 2 * (slot & 3);
        best[slot >> 2] = (best[slot >> 2] & ~(3u << shift)) | (earned_stars << shift);
        save_medals(stage);
    }
}

void fixed_camera(void) BANKED {
    camera_settings = CAMERA_UNLOCKED;
    camera_x = PX_TO_SUBPX(80);
    camera_y = PX_TO_SUBPX(72);
    // Load the viewport at its final position before stamping the selected service's HUD.
    scroll_update();
}

void title_init(void) BANKED {
    coop_stop();
    fixed_camera();
    load_medals();
    music_muted = CAMPAIGN_SAVE->music == MUSIC_OFF;
    pause_theme(music_muted);
    library_load();
    main_item = restaurant_index = level = reveal_time = pulse_time = 0;
    page = MAIN_MENU;
    menu_destination = STAY;
}

static void reveal_cook(UBYTE x, UBYTE height) {
    UBYTE rows = (height+7u)/8u;
    stamp(x, (height & 4) ? 23 : 18, x, 7-rows, 6, rows);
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

// Keep a two-tile margin even for 12-letter names.
static void large_title(const char *title) {
    UBYTE *ink = menu_scratch;
    UBYTE len = strlen(title), width = 0, gap = 2;
    for (UBYTE i=0; i<len; i++) width += title[i]==' ' ? 6 : 10;
    if (len) {
        while (gap && width + (len-1)*gap > 128) gap--;
        width += (len-1)*gap;
    }
    UBYTE x = (160-width)/2;
    UBYTE first = x>>3, end = (x+width+7)>>3;
    memset(ink,0,sizeof(menu_scratch));
    for (; *title; title++) {
        if (*title==' ') { x += 6+gap; continue; }
        const UWORD *shape = title_letters[menu_glyph(*title)];
        UBYTE *column = &ink[x & 0xf8];
        UBYTE offset = x & 7;
        // A 10-pixel glyph straddles three tiles only when it starts at bit 7.
        if (offset == 7) {
            for (UBYTE y=0; y<7; y++,column++) {
                UWORD row = *shape++;
                column[0] |= row >> 9;
                column[8] |= row >> 1;
                column[16] |= row << 7;
            }
        } else {
            for (UBYTE y=0; y<7; y++,column++) {
                UWORD row = *shape++ << (6-offset);
                column[0] |= row >> 8;
                column[8] |= row;
            }
        }
        x += 10+gap;
    }
    // Bank 1's text buffer is separate from the bank 0 recipe-book overlay.
    UBYTE pixels[32] = {0};
    const UBYTE blank_tile = TEXT_BUFFER_START_BANK1+40u;
    VBK_REG = 1;
    set_bkg_data(blank_tile,1,pixels);
    for (UBYTE col=first; col<end; col++) {
        UBYTE *p = pixels+2;
        for (UBYTE y=0; y<7; y++) {
            UBYTE bits = ink[col*8+y];
            *p++=bits; *p++=bits; *p++=bits; *p++=bits;
        }
        UBYTE tile = TEXT_BUFFER_START_BANK1+2*col;
        set_bkg_data(tile,2,pixels);
    }
    // Reuse the finished glyph buffer for the map. Editor cards are nested
    // more deeply than the main menu and have little stack space left.
    memset(ink,blank_tile,40);
    for (UBYTE col=first; col<end; col++) {
        ink[col]=TEXT_BUFFER_START_BANK1+2*col;
        ink[20+col]=ink[col]+1;
    }
    fill_bkg_rect(0,CARD_LABEL,20,2,8);
    VBK_REG = 0;
    set_bkg_tiles(0,CARD_LABEL,20,2,ink);
}

static void level_details(UBYTE medals) {
    char details[21];
    menu_format(details, active_level.count == 1 ? TXT_STATS_DISH : TXT_STATS_DISHES, active_level.count, 0);
    char *clock = details + strlen(details);
    strcpy(clock, "  0:00");
    for (UBYTE i=0; i<3; i++)
        stamp(i < medals ? 6 : 4,22,6+i*3,CARD_STARS,2,2);
    clock[2] += active_level.seconds / 60;
    UBYTE sec = active_level.seconds % 60;
    clock[4] += sec / 10;
    clock[5] += sec % 10;
    center(CARD_FOOTER,details);
}

static void card_face(UBYTE icon, const char *title, UBYTE index, UBYTE count) {
    large_title(title);
    // The full-width title strip also writes the side margins under the arrows.
    card_vignette(icon,index,count);
}

void campaign_design_card(UBYTE icon, UBYTE index, UBYTE count, UBYTE details) BANKED {
    card_face(icon,icon == BOOK ? TXT_EDITOR_CREATE : design.name,index,count);
    if (details) level_details(design.stars);
}

static void draw_menu(void) {
    UBYTE icon = BOOK, index = 0, count = 1;
    const char *caption = "";
    const char *header = TXT_MENU_ROOT;
    const char *title = TXT_MENU_STORY;
    // Restore only the bands containing variable content from the blank paper.
    stamp(0,0,0,CARD_HEADER,20,1);
    stamp(0,0,0,CARD_STARS,20,2);
    stamp(0,0,0,CARD_FOOTER,20,1);
    switch (page) {
        case MAIN_MENU:
            index = main_item;
            count = MAIN_COUNT;
            title = main_choices[index].title;
            icon = main_choices[index].icon;
            break;
        case LINK_ROLE:
            header = TXT_MENU_MULTI;
            icon = LINK_CABLE;
            title = join_game ? TXT_LINK_JOIN : TXT_LINK_HOST;
            caption = join_game ? TXT_LINK_BLUE : TXT_LINK_RED;
            index = join_game;
            count = 2;
            break;
        case LINK_ERROR:
            header = TXT_LINK_CABLE;
            icon = LINK_CABLE;
            title = TXT_LINK_MISMATCH;
            caption = TXT_LINK_CAMPAIGN;
            break;
        case LINK_WAIT:
            header = TXT_LINK_CABLE;
            icon = LINK_CABLE;
            title = TXT_LINK_CONNECT;
            caption = join_game ? TXT_LINK_WAIT_HOST : TXT_LINK_WAIT_GUEST;
            break;
        case RESTAURANT: {
            index = restaurant_index;
            count = restaurant_count();
            header = multi_menu() ? TXT_LINK_RESTAURANT : TXT_RESTAURANT_TITLE;
            if (index == STORY_RESTAURANTS) {
                title = TXT_RESTAURANT_MINE;
                icon = STOVE;
                break;
            }
            title = story_places[index].name;
            icon = story_places[index].icon;
            UBYTE missing = multi_menu() ? STORY_RESTAURANTS : missing_prerequisite();
            if (missing != STORY_RESTAURANTS) caption = story_places[missing].finish;
            break;
        }
        case LEVEL:
            index = level;
            count = story_places[restaurant_index].count;
            header = story_places[restaurant_index].name;
            title = story_levels[selected_stage()].name;
            icon = CLOCHE;
            select_level();
            level_details(multi_menu() ? 0 : stars_at(selected_stage()));
            break;
        case SETTINGS:
            header = TXT_MENU_SETTINGS;
            index = setting;
            count = SETTINGS_COUNT;
            if (setting == MUSIC_SETTING) {
                icon = MUSIC_NOTES;
                title = TXT_SETTINGS_MUSIC;
                caption = music_muted ? TXT_SETTINGS_MUSIC_OFF : TXT_SETTINGS_MUSIC_ON;
            } else {
                icon = TRASH;
                title = TXT_ACTION_ERASE;
                caption = just_erased ? TXT_SETTINGS_CLEARED : TXT_SETTINGS_ALL_DATA;
            }
            break;
        case ERASE_CONFIRM:
            header = TXT_SETTINGS_ERASE_STARS;
            icon = TRASH;
            title = confirm_erase ? TXT_ACTION_ERASE : TXT_ACTION_CANCEL;
            index = confirm_erase;
            count = 2;
            break;
    }
    center(CARD_HEADER,header);
    card_face(icon,title,index,count);
    if (*caption) center(CARD_CAPTION,caption);
    if (page == LINK_WAIT || page == LINK_ERROR) center(CARD_FOOTER,TXT_HINT_BACK);
}

void menu_init(void) BANKED {
    music_hurry = FALSE;
    pause_theme(music_muted);
    fixed_camera();
    for (UBYTE pos = 0; pos < MENU_GLYPHS; pos += 20) {
        UWORD offset = (UWORD)(26 + pos/20) * image_tile_width;
        UBYTE n = MENU_GLYPHS - pos < 20 ? MENU_GLYPHS - pos : 20;
        MemcpyBanked(menu_glyphs + pos, image_ptr + offset, n, image_bank);
        MemcpyBanked(menu_glyph_attrs + pos, image_attr_ptr + offset, n, image_attr_bank);
    }
    menu_destination = STAY;
    result_frames = 0;
    if (page == WORKSHOP) {
        workshop_return();
        workshop_draw();
    } else {
        if (page == LEVEL && service_state == SERVICE_WON) select_next_unfinished();
        draw_menu();
    }
}

static void palette_vblank(void) {
    // A menu tick can already be in VBlank. Leave time to upload all eight palettes.
    UBYTE line = LY_REG;
    if (line < 144 || line > 146) wait_vbl_done();
}

// Keep the paper visible until the card's tiles and attributes are both ready.
static void redraw_card(UBYTE previous_page) {
    palette_color_t paper[4];
    for (UBYTE i = 0; i < 4; i++) paper[i] = BkgPalette[0].c0;
    palette_vblank();
    for (UBYTE i = 0; i < 8; i++) set_bkg_palette(i, 1, paper);

    if (page == WORKSHOP) workshop_draw();
    else {
        if (previous_page == WORKSHOP) stamp(0,0,0,0,20,18);
        draw_menu();
    }

    palette_vblank();
    set_bkg_palette(0, 8, &BkgPalette[0].c0);
}

static void lobby_tick(UBYTE previous_page) {
    UBYTE status = coop_lobby();
    if (INPUT_B_PRESSED || status == COOP_LEFT) {
        if (coop_role) coop_leave();
        page = join_game ? LINK_ROLE : LEVEL;
        redraw_card(previous_page);
    } else if (status == COOP_MISMATCH && page != LINK_ERROR) {
        page = LINK_ERROR;
        redraw_card(previous_page);
    } else if (status == COOP_STEP) {
        restaurant_index = 0;
        while (restaurant_index+1 < STORY_RESTAURANTS && story_places[restaurant_index+1].first <= coop_stage)
            restaurant_index++;
        level = coop_stage - story_places[restaurant_index].first;
        select_level();
        page = LINK_ROLE;
        menu_destination = ACCEPT;
    }
}

void menu_tick(void) BANKED {
    UBYTE *index = &main_item, count = MAIN_COUNT;
    UBYTE previous_page = page;
    if (page == LINK_WAIT || page == LINK_ERROR) { lobby_tick(previous_page); return; }
    if (page == WORKSHOP) {
        UBYTE action = workshop_tick();
        if (action == LAUNCH_DESIGN) menu_destination = ACCEPT;
        else if (action == REDRAW_WORKSHOP) redraw_card(previous_page);
        else if (action == CLOSE_WORKSHOP) {
            page = main_choices[main_item].page == WORKSHOP ? MAIN_MENU : RESTAURANT;
            redraw_card(previous_page);
        }
        return;
    }
    if (page == LEVEL && recipe_book_input()) return;
    if (INPUT_B_PRESSED) {
        switch (page) {
            case MAIN_MENU: menu_destination = BACK; return;
            case RESTAURANT: page = multi_menu() ? LINK_ROLE : MAIN_MENU; break;
            case LINK_ROLE: case SETTINGS: page = MAIN_MENU; break;
            case LEVEL: page = RESTAURANT; break;
            case ERASE_CONFIRM: page = SETTINGS; break;
        }
    } else if (INPUT_A_PRESSED || INPUT_START_PRESSED) {
        switch (page) {
            case MAIN_MENU:
                page = main_choices[main_item].page;
                if (page == SETTINGS) setting = MUSIC_SETTING;
                if (page == LINK_ROLE) join_game = FALSE;
                if (page == WORKSHOP) {
                    workshop_open(FALSE);
                    break;
                }
                if (restaurant_index == STORY_RESTAURANTS && (multi_menu() || !library_count(TRUE))) restaurant_index = 0;
                just_erased = FALSE;
                break;
            case LINK_ROLE:
                if (join_game) {
                    coop_open(GUEST, 0);
                    page = LINK_WAIT;
                } else {
                    restaurant_index = level = 0;
                    page = RESTAURANT;
                }
                break;
            case RESTAURANT:
                if (restaurant_index == STORY_RESTAURANTS) {
                    page = WORKSHOP;
                    workshop_open(TRUE);
                    break;
                }
                if (!multi_menu() && missing_prerequisite() != STORY_RESTAURANTS) return;
                page = LEVEL;
                break;
            case LEVEL:
                if (!multi_menu()) { menu_destination = ACCEPT; return; }
                coop_open(HOST, selected_stage());
                page = LINK_WAIT;
                break;
            case SETTINGS:
                if (setting == MUSIC_SETTING) {
                    music_muted = !music_muted;
                    pause_theme(music_muted);
                    SWITCH_RAM(0);
                    CAMPAIGN_SAVE->music = music_muted ? MUSIC_OFF : 0;
                } else {
                    page = ERASE_CONFIRM;
                    confirm_erase = just_erased = FALSE;
                }
                break;
            case ERASE_CONFIRM:
                if (confirm_erase) {
                    memset(best, 0, sizeof(best));
                    save_medals(STORY_LEVELS);
                    restaurant_index = level = 0;
                    just_erased = TRUE;
                }
                page = SETTINGS;
                break;
        }
    } else {
        switch (page) {
            case LINK_ROLE: index = &join_game; count = 2; break;
            case RESTAURANT: index = &restaurant_index; count = restaurant_count(); break;
            case LEVEL: index = &level; count = story_places[restaurant_index].count; break;
            case ERASE_CONFIRM: index = &confirm_erase; count = 2; break;
            case SETTINGS: index = &setting; count = SETTINGS_COUNT; break;
        }
        if (INPUT_LEFT_PRESSED && *index) (*index)--;
        else if (INPUT_RIGHT_PRESSED && *index+1<count) (*index)++;
        else return;
        if (page == RESTAURANT) level = 0;
    }
    redraw_card(previous_page);
}

void result_tick(void) BANKED {
    if (coop_role) {
        menu_destination = STAY;
        UBYTE tick = coop_frame();
        if (tick == COOP_LEFT) menu_destination = BACK;
        else if (tick == COOP_STEP) {
            UBYTE keys = coop_inputs[0].pressed | coop_inputs[1].pressed;
            if (keys & J_B) { coop_leave(); menu_destination = BACK; }
            else if (keys & J_A) menu_destination = ACCEPT;
        }
        return;
    }
    if (main_choices[main_item].page == RESTAURANT) {
        // Story includes published kitchens. Leave the score visible for four seconds.
        menu_destination = INPUT_A_PRESSED || INPUT_B_PRESSED || ++result_frames >= 240 ? BACK : STAY;
    } else if (workshop_play == DESIGN_TEST && INPUT_A_PRESSED) {
        workshop_adjust_after_test();
        menu_destination = BACK;
    } else if (INPUT_B_PRESSED) menu_destination = BACK;
    else menu_destination = INPUT_A_PRESSED ? ACCEPT : STAY;
}
