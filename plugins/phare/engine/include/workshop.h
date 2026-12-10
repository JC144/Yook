#ifndef YOOK_WORKSHOP_H
#define YOOK_WORKSHOP_H

#include "campaign.h"

#define WORKSHOP_SLOTS 8
#define CELL_COUNT 70
#define NAME_LENGTH 12
#define NO_CELL 255
#define TOOL_CODES ".#@GXIJTDMCBSAKNLURPFHVW"

typedef struct {
    char name[NAME_LENGTH + 1], cells[CELL_COUNT];
    service_level_t level;
    UBYTE recipes, published, stars;
} kitchen_design_t;

extern kitchen_design_t design;
extern UBYTE workshop_play, workshop_elapsed;
enum workshop_mode { BUILTIN_SERVICE, DESIGN_TEST, DESIGN_SERVICE };
enum workshop_action { EDITING, CLOSE_WORKSHOP, LAUNCH_DESIGN };

void library_load(void) BANKED;
UBYTE library_count(UBYTE published_only) BANKED;
void workshop_open(UBYTE published_only) BANKED;
void workshop_draw(void) BANKED;
UBYTE workshop_tick(void) BANKED;
void workshop_medal(UBYTE stars) BANKED;
void workshop_return(void) BANKED;
void workshop_adjust_after_test(void) BANKED;

// Draw a fixture from the matching atlas in the menu or the custom kitchen.
void design_cell(char code, UBYTE cell, UBYTE editing) BANKED;
#endif
