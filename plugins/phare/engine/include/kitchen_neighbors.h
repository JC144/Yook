#ifndef YOOK_KITCHEN_NEIGHBORS_H
#define YOOK_KITCHEN_NEIGHBORS_H

#include "workshop.h"

// Floor and the chef's start are the two walkable tiles. Wall skins on the
// cartridge use '1'..'4' and have the same silhouette as the original wall.
static UBYTE terrain_detail(UBYTE cell) {
    return (design.details[cell >> 2] >> ((cell & 3)*2)) & 3;
}

static void set_terrain_detail(UBYTE cell, UBYTE detail) {
    UBYTE shift = (cell & 3)*2;
    UBYTE *byte = &design.details[cell >> 2];
    *byte = (*byte & ~(3u << shift)) | (detail << shift);
}

static UBYTE solid_cell(UBYTE cell) {
    char code = design.cells[cell];
    return code != '.' && code != '@';
}

static UBYTE kitchen_neighbors(UBYTE cell) {
    UBYTE x = cell % 10, mask = 0;
    if (cell >= 10 && solid_cell(cell-10)) mask |= 1;
    if (x < 9 && solid_cell(cell+1)) mask |= 2;
    if (cell < CELL_COUNT-10 && solid_cell(cell+10)) mask |= 4;
    if (x && solid_cell(cell-1)) mask |= 8;
    return mask;
}

#endif
