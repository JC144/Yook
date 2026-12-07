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

static void fixed_camera(void) {
    camera_settings = CAMERA_UNLOCKED;
    camera_x = PX_TO_SUBPX(80);
    camera_y = PX_TO_SUBPX(72);
    // Load the viewport at its final position before stamping the selected service's HUD.
    scroll_update();
}

#endif
