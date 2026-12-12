#pragma bank 255
#include "worktop.h"
#include "cell_upload.h"
#include "full_worktop_tiles.h"

void upload_full_worktop(UBYTE frame, UBYTE offset, UBYTE palette, UBYTE x, UBYTE y) BANKED {
    upload_cell(x,y,patterns,fixture_parts[frame]+offset,palette,palette);
}
