#ifndef YOOK_DRAWER_MAP_H
#define YOOK_DRAWER_MAP_H

// Screen tile rows 0..17 are visible. For pixels 12..15 of each kitchen
// cell, fetch the same tile patterns with independent palette attributes
// from its duplicate row. The last duplicate is tile-map row 31.
#define DRAWER_MAP_OFFSET 18u
#define KITCHEN_TILE_ROWS 14u

// The editor previews start one tile below the plan. Their drawer colours
// use row 18, the spare row before the kitchen's first duplicate at 19.
#define PREVIEW_Y 15u
#define PREVIEW_DRAWER_ROW 18u
#define PREVIEW_DRAWER_OFFSET (PREVIEW_DRAWER_ROW - PREVIEW_Y - 1u)
#define PREVIEW_SPLIT (PREVIEW_Y * 8u + 11u)
enum drawer_mode { DRAWERS_OFF, DRAWERS_KITCHEN, DRAWERS_PLAN };
void kitchen_drawer_display(UBYTE mode) BANKED;

#endif
