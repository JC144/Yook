#pragma bank 255
#include <string.h>
#include "workshop.h"

#define STORY_KITCHENS
#include "story_data.h"

// Resolve all ROM pointers here. The menu and service only see WRAM copies.
void story_load(UBYTE stage) BANKED {
    active_level = story_kitchens[stage].service;
    restaurant = story_kitchens[stage].scene;
    design.cabinet = story_kitchens[stage].cabinet;
    design.floor = story_kitchens[stage].floor;
    design.wall = 0;
    if (story_kitchens[stage].details) memcpy(design.details, story_kitchens[stage].details, DETAIL_BYTES);
    else memset(design.details, 0, DETAIL_BYTES);
    memcpy(design.cells, story_kitchens[stage].layout, CELL_COUNT);
}
