#pragma bank 255
#include "worktop.h"
#include "worktop_tiles.h"

void upload_worktop(char code, UBYTE picture, UBYTE mask, UBYTE x, UBYTE y, UBYTE full) BANKED {
    static const UBYTE menu_palette[] = {0,0,3,1,2,3,0,1};
    UBYTE frame = idle_frame[code-'A'], palette = fixture_palette[frame];
    if (full == PLAN_BACKGROUND) palette = menu_palette[palette];
    if (code == 'R') frame = GRILL_FRAMES + picture;
    if (code == 'M') frame = POT_FRAMES + picture;
    const UWORD *indices = parts[frame] + mask*4;
    UBYTE ids[4], attrs[4];
    if (!full) get_bkg_tiles(x,y,2,2,ids);
    for (UBYTE q = 0; q != 4; q++) {
        UBYTE bank = 1, colors = palette;
        if (full) {
            UWORD slot = (UWORD)(y + q/2)*20 + x + (q&1);
            bank = slot >= 192;
            ids[q] = bank ? slot-192 : slot;
        }
        if (code == 'R' && q < 2) {
            if (picture == 1 || picture == 2) colors = 3;
            if (picture == 5) colors = 6;
        }
        attrs[q] = (bank << 3) | colors;
        VBK_REG = bank;
        set_bkg_data(ids[q], 1, patterns[indices[q]]);
    }
    VBK_REG = 1;
    set_bkg_tiles(x,y,2,2,attrs);
    VBK_REG = 0;
    if (full) set_bkg_tiles(x,y,2,2,ids);
}
