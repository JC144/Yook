#ifndef YOOK_DRAWER_MAP_H
#define YOOK_DRAWER_MAP_H

// Screen tile rows 0..17 are visible. For pixels 12..15 of each kitchen
// cell, fetch the same tile patterns with independent palette attributes
// from its duplicate row. The last duplicate is tile-map row 31.
#define DRAWER_MAP_OFFSET 18u
#define KITCHEN_TILE_ROWS 14u

void kitchen_drawer_display(UBYTE enabled) BANKED;

#endif
