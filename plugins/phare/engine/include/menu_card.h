#ifndef YOOK_MENU_CARD_H
#define YOOK_MENU_CARD_H

#include "screen_tiles.h"

#define MENU_FONT_ROWS 3
extern UBYTE menu_glyphs[20*MENU_FONT_ROWS], menu_glyph_attrs[20*MENU_FONT_ROWS];

// Glyph indices match MENU_ALPHABET in the atlas generator.
static UBYTE menu_glyph(UBYTE c) {
    if (c >= 'A' && c <= 'Z') return c-'A';
    if (c >= '0' && c <= '9') return 26+c-'0';
    switch (c) {
        case '/': return 37;
        case ':': return 38;
        case 0xc9: return 39; // É
        case '-': return 40;
        case 0xc8: return 41; // È
        case 0xc0: return 42; // À
        case 0xc2: return 43; // Â
        case 0xd4: return 44; // Ô
        default: return 36;   // space
    }
}

// Catalog placeholders represent a single digit in these menus (up to 8 slots).
static void menu_format(char *out, const char *pattern, UBYTE n, UBYTE total) {
    while (*pattern) {
        char ch = *pattern++;
        *out++ = ch == 1 ? '0'+n : ch == 2 ? '0'+total : ch;
    }
    *out = 0;
}

// 32 px icons are stored five to a row in the menu atlas.
enum menu_icon { BOOK, GEAR, LIGHTHOUSE, MARKET, CLOCHE, TRASH, BURGER_SIGN = 40, TRUCK_SIGN, KITCHEN_PLAN, STOVE, LINK_CABLE, MUSIC_NOTES };
// The last two of the 18 visible tile rows stay clear on every selection card.
enum card_row {
    CARD_HEADER = 1, CARD_ICON = 4, CARD_ARROW = 8, CARD_LABEL = 9,
    CARD_STARS = 12, CARD_CAPTION = CARD_STARS + 1, CARD_FOOTER = 15
};

static void card_vignette(UBYTE icon, UBYTE index, UBYTE count) {
    stamp((icon%5)*4,18+(icon/5)*4,8,CARD_ICON,4,4);
    // The 16 px strips straddle the screen's vertical midpoint at y = 72.
    stamp(0,index ? 32 : 0,1,CARD_ARROW,1,2);
    stamp(1,index+1<count ? 32 : 0,18,CARD_ARROW,1,2);
}
#endif
