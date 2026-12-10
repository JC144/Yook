#ifndef YOOK_WORKTOP_H
#define YOOK_WORKTOP_H

#include <gbdk/platform.h>

enum worktop_mode { SHARED_BACKGROUND, FULL_BACKGROUND, PLAN_BACKGROUND };
// The 20 x 14 plan uses 192 tiles in bank 0 and 88 in bank 1.
#define PLAN_FONT_START 88u

UBYTE worktop_init(const UBYTE *wall_slots) BANKED;
void worktop_open_plan(void) BANKED;
void worktop_close_plan(void) BANKED;
void load_wall_tiles(void) BANKED;
void draw_linked_wall(UBYTE cell, UBYTE style, UBYTE editing) BANKED;
void kitchen_blit(UBYTE sx, UBYTE sy, UBYTE dx, UBYTE dy, UBYTE w, UBYTE h) BANKED;
void kitchen_recipe_icon(UBYTE sx, UBYTE sy, UBYTE column) BANKED;
UBYTE worktop_fixture(UBYTE cell, UBYTE picture) BANKED;
void upload_worktop(char code, UBYTE picture, UBYTE mask, UBYTE x, UBYTE y, UBYTE full) BANKED;
#endif
