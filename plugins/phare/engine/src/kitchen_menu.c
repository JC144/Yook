#pragma bank 255

#include <stddef.h>
#include "campaign.h"
#include "input.h"
#include "kitchen_menu.h"
#include "ui.h"
#include "vm_ui.h"

typedef struct {
    UBYTE dish;
    const char *name;
    const char *steps;
} recipe_t;

// Each line fits the 18 tiles inside the frame. The font uses single-byte accents.
static const recipe_t recipes[] = {
    { SOUP, "Soupe de tomate",
      "D\351couper (Tenir B)\n1 tomate sur la\nplanche.\n\n"
      "Cuire dans la\nmarmite.\n\n"
      "Remplir un bol." },
    { SALAD, "Salade du jardin",
      "Pr\351parer une\nassiette sur le\nplan de travail.\n\n"
      "D\351couper (Tenir B)\n1 tomate puis\n1 concombre sur la\nplanche.\n\n"
      "Mettre dans\nl'assiette." }
};

#define RECIPE_COUNT (sizeof(recipes) / sizeof(recipes[0]))
static UBYTE pages[RECIPE_COUNT], page, page_count;
static UBYTE letters[TEXT_BUFFER_LEN], letter_count;
enum pause_item { PLAYING, RESUME, RECIPES };
static UBYTE pause_item;

// A window tile per distinct letter lets the entire card reuse the UI font
// without wrapping its tile buffer or touching the kitchen background.
static UBYTE letter_tile(UBYTE ch) {
    if (ch == ' ') return ui_white_tile;
    UBYTE i = 0;
    while (i < letter_count && letters[i] != ch) i++;
    if (i == letter_count) {
        if (i == TEXT_BUFFER_LEN) return ui_white_tile;
        UBYTE glyph = ReadBankedUBYTE(vwf_current_font_desc.recode_table + ch, vwf_current_font_bank);
        SetBankedBkgData(TEXT_BUFFER_START + i, 1, vwf_current_font_desc.bitmaps + (UINT16)glyph * 16,
                         vwf_current_font_bank);
        letters[letter_count++] = ch;
    }
    return TEXT_BUFFER_START + i;
}

static void write_lines(UBYTE x, UBYTE y, const char *text) {
    UBYTE row[18], len = 0;
    while (TRUE) {
        char ch = *text++;
        if (ch && ch != '\n') {
            if (len < sizeof(row)) row[len++] = letter_tile((UBYTE)ch);
        } else {
            if (len) set_win_tiles(x, y, len, 1, row);
            if (!ch) return;
            y++;
            len = 0;
        }
    }
}

static void draw_page(void) {
    const recipe_t *recipe = &recipes[pages[page]];
    UBYTE soup = recipe->dish == SOUP;
    char number[] = "1/1";
    number[0] += page;
    number[2] += page_count - 1;
    vm_overlay_clear(NULL, 0, 0, 20, 18, 1, UI_DRAW_FRAME);
    write_lines(1, 1, recipe->name);
    // Chopped tomato, then pot or cucumber, empty dish, and finished ticket.
    vm_overlay_set_submap(NULL, 1, 2, 2, 2, 16, 22);
    write_lines(4, 3, soup ? ">" : "+");
    vm_overlay_set_submap(NULL, 6, 2, 2, 2, soup ? 10 : 18, soup ? 24 : 22);
    write_lines(9, 3, "+");
    vm_overlay_set_submap(NULL, 11, 2, 2, 2, soup ? 12 : 14, 24);
    write_lines(14, 3, "=");
    vm_overlay_set_submap(NULL, 16, 2, 2, 2, soup ? 16 : 18, 24);
    write_lines(1, 5, recipe->steps);
    if (page) write_lines(6, 16, "<");
    write_lines(8, 16, number);
    if (page + 1 < page_count) write_lines(12, 16, ">");
    ui_set_pos(0, 0);
}

static void open_book(void) {
    UBYTE seen[RECIPE_COUNT] = {0};
    for (UBYTE i = 0; i < active_level.count; i++) {
        for (UBYTE j = 0; j < RECIPE_COUNT; j++) {
            if (!seen[j] && recipes[j].dish == active_level.orders[i]) {
                pages[page_count++] = j;
                seen[j] = TRUE;
            }
        }
    }
    page = letter_count = 0;
    if (page_count) draw_page();
}

static void draw_pause_cursor(void) {
    set_win_tile_xy(4, 1, pause_item == RESUME ? ui_cursor_tile : ui_white_tile);
    set_win_tile_xy(4, 3, pause_item == RECIPES ? ui_cursor_tile : ui_white_tile);
}

static void draw_pause_menu(void) {
    letter_count = 0;
    vm_overlay_clear(NULL, 0, 0, 20, 5, 1, UI_DRAW_FRAME);
    write_lines(6, 1, "REPRENDRE");
    write_lines(6, 3, "RECETTES");
    draw_pause_cursor();
    ui_set_pos(0, 13 * 8);
}

void kitchen_menu_close(void) BANKED {
    page_count = 0;
    pause_item = PLAYING;
    ui_set_pos(0, MENU_CLOSED_Y);
}

UBYTE recipe_book_input(void) BANKED {
    if (!page_count) {
        if (!INPUT_SELECT_PRESSED) return FALSE;
        open_book();
    } else if (INPUT_B_PRESSED || INPUT_SELECT_PRESSED) {
        page_count = 0;
        if (pause_item != PLAYING) draw_pause_menu();
        else ui_set_pos(0, MENU_CLOSED_Y);
    } else if (INPUT_RIGHT_PRESSED && page + 1 < page_count) {
        page++;
        draw_page();
    } else if (INPUT_LEFT_PRESSED && page) {
        page--;
        draw_page();
    }
    return TRUE;
}

UBYTE kitchen_menu_input(void) BANKED {
    if (INPUT_START_PRESSED) {
        if (pause_item != PLAYING || page_count) kitchen_menu_close();
        else {
            pause_item = RESUME;
            draw_pause_menu();
        }
        return TRUE;
    }
    if (recipe_book_input()) return TRUE;
    if (pause_item == PLAYING) return FALSE;
    if (INPUT_A_PRESSED) {
        if (pause_item == RECIPES) open_book();
        else kitchen_menu_close();
    } else if (INPUT_UP_PRESSED || INPUT_DOWN_PRESSED) {
        pause_item = INPUT_UP_PRESSED ? RESUME : RECIPES;
        draw_pause_cursor();
    }
    return TRUE;
}
