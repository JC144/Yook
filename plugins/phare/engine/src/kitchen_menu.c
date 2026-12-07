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
    UBYTE pictures[4]; // Packed 16 px cells in the menu and kitchen atlases.
    char first_sign, second_sign;
} recipe_t;
#define PIC(x,y) (((y)/2)*10+(x)/2)
#define EXTRA(i) (PIC(0,46)+(i))

// Each line fits the 18 tiles inside the frame. The font uses single-byte accents.
static const recipe_t recipes[] = {
    { SOUP, "Soupe de tomate",
      "D\351couper (Tenir B)\n1 tomate sur la\nplanche.\n\n"
      "Cuire dans la\nmarmite.\n\n"
      "Remplir un bol.", {PIC(16,22), PIC(10,24), PIC(12,24), PIC(16,24)}, '>', '+' },
    { SALAD, "Salade du jardin",
      "Pr\351parer une\nassiette sur le\nplan de travail.\n\n"
      "D\351couper (Tenir B)\n1 tomate puis\n1 concombre sur la\nplanche.\n\n"
      "Mettre dans\nl'assiette.", {PIC(16,22), PIC(18,22), PIC(14,24), PIC(18,24)}, '+', '+' },
    { BURGER, "Burger",
      "Cuire le steak 6 s\nsur le gril.\n\nCouper une tomate\n(planche, tenir B)"
      "\n\nPoser le pain au\nposte burger.\nAjouter tomate et\nsteak. Prendre (A)",
      {EXTRA(0), EXTRA(2), PIC(16,22), EXTRA(4)}, '+', '+' },
    { SIDE_SALAD, "Salade de laitue",
      "Poser une assiette\nau poste salade.\n\nCouper une tomate\n(planche, tenir B)"
      "\n\nAjouter la tomate\net la laitue crue.\nPrendre avec A.",
      {PIC(16,22), EXTRA(3), PIC(14,24), EXTRA(5)}, '+', '+' },
    { HOT_PANINI, "Panini chaud",
      "Prendre un panini\nau bac.\n\nLe poser dans la\npresse du camion."
      "\n\nApr\350s 4 secondes,\nle retirer avec A\net servir.",
      {EXTRA(6), EXTRA(11), EXTRA(13), EXTRA(7)}, '>', '>' },
    { WAFFLE, "Gaufre",
      "Verser le sachet\ndans le bol (A).\n\nM\351langer (tenir B)\npuis prendre la\np\342te avec A."
      "\n\nCuire au gaufrier\n6 s. Retirer (A).",
      {EXTRA(8), EXTRA(9), EXTRA(12), EXTRA(10)}, '>', '>' }
};

#define RECIPE_COUNT (sizeof(recipes) / sizeof(recipes[0]))
static UBYTE pages[RECIPE_COUNT], page, page_count;
static UBYTE letters[TEXT_BUFFER_LEN], letter_count;
enum pause_item { PLAYING, RESUME, RECIPES, QUIT };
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
    char number[] = "1/1";
    number[0] += page;
    number[2] += page_count - 1;
    vm_overlay_clear(NULL, 0, 0, 20, 18, 1, UI_DRAW_FRAME);
    write_lines(1, 1, recipe->name);
    for (UBYTE i=0; i<4; i++) {
        UBYTE pic = recipe->pictures[i];
        vm_overlay_set_submap(NULL, 1+i*5, 2, 2, 2, (pic%10)*2, (pic/10)*2);
    }
    write_lines(4, 3, recipe->first_sign == '+' ? "+" : ">");
    write_lines(9, 3, recipe->second_sign == '+' ? "+" : ">");
    write_lines(14, 3, "=");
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

// The pause labels leave the last two text tiles free for a 16 px slotted spatula.
static const UBYTE spatula_tiles[] = {0xfe, 0xff};
static const UBYTE spatula_pixels[] = {
    0x00,0x00, 0x00,0x00, 0x00,0x00, 0x03,0x03,
    0x7f,0x78, 0xbf,0xc7, 0x78,0x78, 0x00,0x00, // handle
    0x7e,0x7e, 0xff,0x81, 0xff,0xbd, 0xff,0x01,
    0xff,0x3d, 0xff,0x81, 0x7e,0x7e, 0x00,0x00  // blade
};

static void draw_pause_cursor(void) {
    static const UBYTE blank[] = {ui_white_tile, ui_white_tile};
    for (UBYTE item = RESUME; item <= QUIT; item++) {
        set_win_tiles(3, 2 * item - 1, 2, 1, item == pause_item ? spatula_tiles : blank);
    }
}

static void draw_pause_menu(void) {
    letter_count = 0;
    vm_overlay_clear(NULL, 0, 0, 20, 7, 1, UI_DRAW_FRAME);
    write_lines(6, 1, "REPRENDRE");
    write_lines(6, 3, "RECETTES");
    write_lines(6, 5, "QUITTER");
    set_bkg_data(spatula_tiles[0], 2, spatula_pixels);
    draw_pause_cursor();
    ui_set_pos(0, 11 * 8);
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
        return PAUSE_SERVICE;
    }
    if (recipe_book_input()) return PAUSE_SERVICE;
    if (pause_item == PLAYING) return CONTINUE_SERVICE;
    if (INPUT_A_PRESSED) {
        if (pause_item == QUIT) {
            kitchen_menu_close();
            return LEAVE_SERVICE;
        }
        if (pause_item == RECIPES) open_book();
        else kitchen_menu_close();
    } else if (INPUT_UP_PRESSED && pause_item > RESUME) {
        pause_item--;
        draw_pause_cursor();
    } else if (INPUT_DOWN_PRESSED && pause_item < QUIT) {
        pause_item++;
        draw_pause_cursor();
    }
    return PAUSE_SERVICE;
}
