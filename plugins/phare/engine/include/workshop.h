#ifndef YOOK_WORKSHOP_H
#define YOOK_WORKSHOP_H

#include "campaign.h"

// First byte after both workshop journals in SRAM bank zero.
#define MEDAL_REVISIONS_ADDR 0xB100u
#define WORKSHOP_SLOTS 8
#define CELL_COUNT 70
#define DETAIL_BYTES ((CELL_COUNT + 3) / 4)
#define NAME_LENGTH 12
#define NO_CELL 255

typedef struct {
    char name[NAME_LENGTH + 1], cells[CELL_COUNT];
    service_level_t level;
    UBYTE recipes, published, stars;
    UBYTE cabinet, floor, wall, details[DETAIL_BYTES];
} kitchen_design_t;

extern kitchen_design_t design;
#define terrain_detail(cell) ((design.details[(cell) >> 2] >> (((cell) & 3)*2)) & 3)

extern UBYTE workshop_play, workshop_elapsed;
enum workshop_mode { BUILTIN_SERVICE, DESIGN_TEST, DESIGN_SERVICE };
enum workshop_action { EDITING, CLOSE_WORKSHOP, LAUNCH_DESIGN, REDRAW_WORKSHOP };

void library_load(void) BANKED;
UBYTE library_count(UBYTE published_only) BANKED;
void workshop_open(UBYTE published_only) BANKED;
void workshop_draw(void) BANKED;
UBYTE workshop_tick(void) BANKED;
void workshop_medal(UBYTE stars) BANKED;
void workshop_return(void) BANKED;
void workshop_adjust_after_test(void) BANKED;

void draw_plan_cell(UBYTE cell) BANKED;
#endif
