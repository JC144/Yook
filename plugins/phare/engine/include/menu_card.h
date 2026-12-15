#ifndef YOOK_MENU_CARD_H
#define YOOK_MENU_CARD_H

#include "screen_tiles.h"
#include <string.h>

#define MENU_GLYPHS 45
extern UBYTE menu_glyphs[MENU_GLYPHS], menu_glyph_attrs[MENU_GLYPHS];
// Synchronous menu draws only. Neither uploader calls another draw or runs
// in an ISR. A title needs eight scanlines per column, a row just two.
#define MENU_SCRATCH_BYTES (20 * 8)
extern UBYTE menu_scratch[MENU_SCRATCH_BYTES];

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

// Preserve the atlas tile's flips and VRAM bank when tinting a menu row.
enum menu_ink { PAPER_INK, PAPRIKA_INK, SAGE_INK };
static void menu_line(UBYTE x, UBYTE y, const char *s, UBYTE ink) {
    UBYTE *tiles = menu_scratch, *attrs = menu_scratch + 20;
    UBYTE n = 0;
    while (*s && x+n < 20) {
        UBYTE tile = menu_glyph(*s++);
        tiles[n] = menu_glyphs[tile];
        attrs[n++] = (menu_glyph_attrs[tile] & ~7u) | ink;
    }
    if (!n) return;
    set_bkg_tiles(x,y,n,1,tiles);
    VBK_REG = 1;
    set_bkg_tiles(x,y,n,1,attrs);
    VBK_REG = 0;
}

static void center(UBYTE row, const char *s) {
    menu_line((20-(UBYTE)strlen(s))/2,row,s,PAPER_INK);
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

static void menu_picture(UBYTE icon, UBYTE row) {
    stamp((icon%5)*4,18+(icon/5)*4,8,row,4,4);
}

static void card_vignette(UBYTE icon, UBYTE index, UBYTE count) {
    menu_picture(icon,CARD_ICON);
    // The 16 px strips straddle the screen's vertical midpoint at y = 72.
    stamp(0,index ? 32 : 0,1,CARD_ARROW,1,2);
    stamp(1,index+1<count ? 32 : 0,18,CARD_ARROW,1,2);
}
#endif
