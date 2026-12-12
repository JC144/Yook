#ifndef YOOK_CELL_UPLOAD_H
#define YOOK_CELL_UPLOAD_H

#include <gbdk/platform.h>

// Each 8 px quadrant owns a VRAM tile in service and in the plan editor.
// This keeps animated frames from changing another station or HUD element.
static void upload_cell(UBYTE x, UBYTE y, const UBYTE pixels[][16], const UWORD *parts,
                   UBYTE top_palette, UBYTE bottom_palette) {
    UBYTE ids[4], attrs[4];
    for (UBYTE q = 0; q != 4; q++) {
        UWORD slot = (UWORD)(y + q/2)*20 + x + (q&1);
        UBYTE bank = slot >= 192;
        ids[q] = bank ? slot-192 : slot;
        attrs[q] = (bank << 3) | (q < 2 ? top_palette : bottom_palette);
        VBK_REG = bank;
        set_bkg_data(ids[q], 1, pixels[parts[q]]);
    }
    VBK_REG = 1;
    set_bkg_tiles(x,y,2,2,attrs);
    VBK_REG = 0;
    set_bkg_tiles(x,y,2,2,ids);
}

#endif
