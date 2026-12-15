#ifndef YOOK_CELL_UPLOAD_H
#define YOOK_CELL_UPLOAD_H

#include <gbdk/platform.h>
#include "drawer_map.h"

// Each 8 px quadrant owns a VRAM tile in service and in the plan editor.
// This keeps animated frames from changing another station or HUD element.
static void upload_cell(UBYTE x, UBYTE y, const UBYTE pixels[][16], const UWORD *parts,
                   UBYTE palette, UBYTE drawer_palette) {
    UBYTE ids[4], attrs[4];
    for (UBYTE q = 0; q != 4; q++) {
        UWORD slot = (UWORD)(y + q/2)*20 + x + (q&1);
        UBYTE bank = slot >= 192;
        ids[q] = bank ? slot-192 : slot;
        attrs[q] = (bank << 3) | palette;
        VBK_REG = bank;
        set_bkg_data(ids[q], 1, pixels[parts[q]]);
    }
    VBK_REG = 1;
    set_bkg_tiles(x,y,2,2,attrs);
    for (UBYTE q = 2; q != 4; q++) attrs[q] = (attrs[q] & 8u) | drawer_palette;
    UBYTE drawer_row = y == PREVIEW_Y ? PREVIEW_DRAWER_ROW : y+1+DRAWER_MAP_OFFSET;
    set_bkg_tiles(x,drawer_row,2,1,attrs+2);
    VBK_REG = 0;
    set_bkg_tiles(x,y,2,2,ids);
    set_bkg_tiles(x,drawer_row,2,1,ids+2);
}

#endif
