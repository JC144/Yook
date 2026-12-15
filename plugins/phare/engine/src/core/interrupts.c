#pragma bank 255

#include <gbdk/platform.h>

#include "interrupts.h"
#include "drawer_map.h"
#include "math.h"

#include "scroll.h"
#include "parallax.h"
#include "ui.h"

#define LYC_SYNC_VALUE 150u

UBYTE hide_sprites;                                // default initialized to FALSE
UBYTE show_actors_on_overlay;                      // default initialized to FALSE
UBYTE overlay_cut_scanline = LYC_SYNC_VALUE;

// GB Studio's window/sprite interrupt and the kitchen share the LYC register.
// Remember both events so a pause menu can start on a drawer scanline.
static volatile UBYTE drawers_enabled;
static UBYTE next_drawer_line, next_window_line;

void kitchen_drawer_display(UBYTE mode) BANKED {
    CRITICAL {
        if (drawers_enabled != mode) {
            drawers_enabled = mode;
            SCY_REG = draw_scroll_y;
            LYC_REG = LYC_SYNC_VALUE;
        }
    }
}

void remove_LCD_ISRs(void) BANKED {
    CRITICAL {
        drawers_enabled = FALSE;
        SCY_REG = draw_scroll_y;
        remove_LCD(parallax_LCD_isr);
        remove_LCD(simple_LCD_isr);
        remove_LCD(fullscreen_LCD_isr);
        LCDC_REG &= ~LCDCF_BG8000;
    }
}

void simple_LCD_isr(void) NONBANKED {
    UBYTE line = LYC_REG;
    if (drawers_enabled && line != LYC_SYNC_VALUE && line == next_drawer_line) {
        // Switch in HBlank after pixel row 11, then restore after row 15.
        while (STAT_REG & STATF_BUSY) ;
        if (line & 4u) {
            SCY_REG = 0;
            if (line == KITCHEN_TILE_ROWS * 8u - 1u)
                next_drawer_line = drawers_enabled == DRAWERS_PLAN ? PREVIEW_SPLIT : LYC_SYNC_VALUE;
            else next_drawer_line = line == PREVIEW_SPLIT + 4u ? LYC_SYNC_VALUE : line + 12u;
        } else {
            SCY_REG = line == PREVIEW_SPLIT ? PREVIEW_DRAWER_OFFSET * 8u : DRAWER_MAP_OFFSET * 8u;
            next_drawer_line = line + 4u;
        }
        if (line != next_window_line) {
            LYC_REG = MIN(next_drawer_line, next_window_line);
            return;
        }
    }
    if (LYC_REG == LYC_SYNC_VALUE) {
        next_drawer_line = 11u;
        SCX_REG = draw_scroll_x;
        SCY_REG = draw_scroll_y;
        if (WY_REG) {
            if (WY_REG < MENU_CLOSED_Y) LYC_REG = WY_REG - 1;
        } else {
            if ((WX_REG == DEVICE_WINDOW_PX_OFFSET_X) && (show_actors_on_overlay == FALSE)) HIDE_SPRITES;
            LYC_REG = overlay_cut_scanline;
        }
    } else {
        if (LYC_REG < overlay_cut_scanline) {
            if ((WX_REG == DEVICE_WINDOW_PX_OFFSET_X) && (show_actors_on_overlay == FALSE)) {
                while (STAT_REG & STATF_BUSY) ;
                HIDE_SPRITES;
            }
            LYC_REG = overlay_cut_scanline;
        } else {
            while (STAT_REG & STATF_BUSY) ;
            WX_REG = 0, HIDE_WIN;
            if (!hide_sprites) SHOW_SPRITES;
            LYC_REG = LYC_SYNC_VALUE;
        }
    }
    if (drawers_enabled) {
        next_window_line = LYC_REG;
        LYC_REG = MIN(next_drawer_line, next_window_line);
    }
}

void fullscreen_LCD_isr(void) NONBANKED {
    if (LYC_REG == LYC_SYNC_VALUE) {
        LCDC_REG &= ~LCDCF_BG8000;
        SCX_REG = draw_scroll_x;
        SCY_REG = draw_scroll_y;
        LYC_REG = (9 * 8) - 1;
    } else {
        while (STAT_REG & STATF_BUSY) ;
        LCDC_REG |= LCDCF_BG8000;
        LYC_REG = LYC_SYNC_VALUE;
    }
}

void VBL_isr(void) NONBANKED {
    if (drawers_enabled) LYC_REG = LYC_SYNC_VALUE;
    if ((WY_REG = win_pos_y) < MENU_CLOSED_Y) WX_REG = (win_pos_x + DEVICE_WINDOW_PX_OFFSET_X), SHOW_WIN; else WX_REG = 0, HIDE_WIN;
    if (hide_sprites) HIDE_SPRITES; else SHOW_SPRITES;
    scroll_shadow_update();
}
