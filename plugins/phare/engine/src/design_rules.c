#pragma bank 255
#include <string.h>
#include "design_rules.h"
#include "kitchen_layouts.h"
#include "worktop.h"

static const UBYTE dishes[DISH_COUNT] = DISHES;
static const char * const needs[DISH_COUNT] = DISH_NEEDS;
UBYTE issue_cell;
char issue_tool;

UBYTE dish_at(UBYTE recipe) BANKED { return dishes[recipe]; }
UBYTE recipe_of(UBYTE dish) BANKED {
    for (UBYTE i=0; i<DISH_COUNT; i++) if (dishes[i] == dish) return i;
    return DISH_COUNT;
}
char required_tool(UBYTE recipe, UBYTE index) BANKED { return needs[recipe][index]; }

UBYTE design_find(char code) BANKED {
    for (UBYTE i=0; i<CELL_COUNT; i++) if (design.cells[i] == code) return i;
    return NO_CELL;
}

void draw_plan_cell(UBYTE cell) BANKED {
    char code = design.cells[cell];
    if (code == '#') draw_terrain(cell,design.wall,WALL_TERRAIN);
    else if (code == '.' || code == '@') draw_terrain(cell,design.floor,code == '@' ? START_MARKER : FLOOR_TERRAIN);
    else worktop_fixture(cell,0);
}

void design_template(UBYTE id) BANKED {
    memset(&design,0,sizeof(design));
    design.level.seconds = 120;
    design.level.two_stars = 100;
    design.level.three_stars = 80;
    static const struct { const char *layout; UBYTE style, recipes, first, second; } templates[] = TEMPLATE_DATA;
    UBYTE index = id ? id-1 : 0;
    design.cabinet = design.floor = templates[index].style;
    design.wall = design.cabinet+1;
    if (!id) {
        memset(design.cells,'.',CELL_COUNT);
        design.cells[54] = '@';
        return;
    }
    memcpy(design.cells, templates[index].layout, CELL_COUNT);
    design.recipes = templates[index].recipes;
    design.level.count = 2;
    design.level.orders[0] = templates[index].first;
    design.level.orders[1] = templates[index].second;
}

// Mark walkable cells and every station that can be faced from one of them.
#define reachable menu_scratch
typedef char check_reachable_bounds[(CELL_COUNT <= sizeof(menu_scratch)) ? 1 : -1];

static UBYTE visit(UBYTE cell) {
    if (reachable[cell]) return FALSE;
    reachable[cell] = 1;
    return design.cells[cell] == '.';
}

static UBYTE check_tool(char code) {
    issue_tool = code;
    issue_cell = NO_CELL;
    for (UBYTE i=0; i<CELL_COUNT; i++) {
        if (design.cells[i]!=code) continue;
        if (reachable[i]) return DESIGN_OK;
        if (issue_cell==NO_CELL) issue_cell=i;
    }
    return issue_cell==NO_CELL ? NEED_TOOL : BLOCKED_TOOL;
}

UBYTE design_validate(void) BANKED {
    if (!design.level.count) return NO_ORDERS;
    issue_tool = '@';
    issue_cell = design_find('@');
    if (issue_cell == NO_CELL) return NEED_TOOL;
    for (const char *code = UNIQUE_TOOLS; *code; code++) {
        UBYTE found = FALSE;
        for (UBYTE i=0; i<CELL_COUNT; i++) {
            if (design.cells[i] != *code) continue;
            if (found) {
                issue_tool = *code;
                issue_cell = i;
                return BLOCKED_TOOL;
            }
            found = TRUE;
        }
    }
    memset(reachable, 0, CELL_COUNT);
    reachable[issue_cell] = 1;
    UBYTE changed;
    do {
        changed = FALSE;
        for (UBYTE i=0; i<CELL_COUNT; i++) {
            if (reachable[i] != 1 || (design.cells[i] != '.' && design.cells[i] != '@')) continue;
            reachable[i] = 2;
            if (i%10) changed |= visit(i-1);
            if (i%10 < 9) changed |= visit(i+1);
            if (i >= 10) changed |= visit(i-10);
            if (i < 60) changed |= visit(i+10);
        }
    } while (changed);
    UBYTE problem = check_tool('G'), seen = 0;
    for (UBYTE i=0; !problem && i<design.level.count; i++) {
        UBYTE r = recipe_of(design.level.orders[i]);
        if (r >= DISH_COUNT || !(design.recipes & (1u<<r))) return NO_ORDERS;
        if (seen & (1u<<r)) continue;
        seen |= 1u<<r;
        for (const char *p = needs[r]; *p && !problem; p++) problem = check_tool(*p);
    }
    return problem;
}
