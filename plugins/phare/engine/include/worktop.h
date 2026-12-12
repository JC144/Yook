#ifndef YOOK_WORKTOP_H
#define YOOK_WORKTOP_H

#include <gbdk/platform.h>

enum terrain_kind { WALL_TERRAIN, FLOOR_TERRAIN, START_MARKER };
enum worktop_mode { SHARED_BACKGROUND, FULL_BACKGROUND, PLAN_BACKGROUND };
// The 20 x 14 plan uses 192 tiles in bank 0 and 88 in bank 1.
#define CABINET_SLOT 6u
#define PLAN_FONT_START 88u

void worktop_init(void) BANKED;
void worktop_open_plan(void) BANKED;
void worktop_close_plan(void) BANKED;
void draw_board_drawer(UBYTE cursor_cell) BANKED;
void terrain_cache_init(UBYTE service) BANKED;
UBYTE draw_floor_run(UBYTE cell) BANKED;
void draw_terrain(UBYTE cell, UBYTE style, UBYTE floor) BANKED;
void kitchen_blit(UBYTE sx, UBYTE sy, UBYTE dx, UBYTE dy, UBYTE w, UBYTE h) BANKED;
void kitchen_recipe_icon(UBYTE sx, UBYTE sy, UBYTE column) BANKED;
UBYTE worktop_fixture(UBYTE cell, UBYTE picture) BANKED;
void upload_worktop(char code, UBYTE picture, UBYTE mask, UBYTE x, UBYTE y) BANKED;
void upload_full_worktop(UBYTE frame, UBYTE offset, UBYTE palette, UBYTE x, UBYTE y) BANKED;
#endif
