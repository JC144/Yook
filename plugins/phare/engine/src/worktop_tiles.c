#pragma bank 255
#include "worktop.h"
#include "cell_upload.h"
#include "worktop_tiles.h"

void upload_worktop(char code, UBYTE picture, UBYTE mask, UBYTE x, UBYTE y) BANKED {
    UBYTE frame = idle_frame[code-'A'] + picture;
    UBYTE palette = symbol_palette[frame];
    // Four tile IDs per join, ordered isolated / east / west / both.
    UBYTE offset = (mask & 8u) + ((mask & 2u) << 1);
    if (mask & 4u) upload_full_worktop(frame,offset,palette,x,y);
    else {
        // The bare counter and empty plate share the drawer's neutral shades.
        if (code == 'S' && picture < 2u) palette = CABINET_SLOT;
        upload_cell(x,y,patterns,fixture_parts[frame]+offset,palette,code == 'D' ? palette : CABINET_SLOT);
    }
}
