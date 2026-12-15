#ifndef YOOK_SCREEN_TILES_H
#define YOOK_SCREEN_TILES_H

#include "bankdata.h"
#include "camera.h"
#include "data_manager.h"
#include "scroll.h"

// Off-screen strips use the same tile indices, flips, palettes and banks as the scene.
static void stamp(UBYTE sx, UBYTE sy, UBYTE dx, UBYTE dy, UBYTE w, UBYTE h) {
    UINT16 offset = (UINT16)sy * image_tile_width + sx;
    while (h--) {
        SetBankedBkgTiles(dx, dy, w, 1, image_ptr + offset, image_bank);
        VBK_REG = 1;
        SetBankedBkgTiles(dx, dy, w, 1, image_attr_ptr + offset, image_attr_bank);
        VBK_REG = 0;
        offset += image_tile_width;
        dy++;
    }
}

#endif
