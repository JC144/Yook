#ifndef YOOK_DESIGN_RULES_H
#define YOOK_DESIGN_RULES_H
#include "workshop.h"

#include "kitchen_rules.h"
enum design_issue { DESIGN_OK, NO_ORDERS, NEED_TOOL, BLOCKED_TOOL };
extern UBYTE issue_cell;
extern char issue_tool;
void design_template(UBYTE template_id) BANKED;
UBYTE design_validate(void) BANKED;
UBYTE design_find(char code) BANKED;
UBYTE dish_at(UBYTE recipe) BANKED;
UBYTE recipe_of(UBYTE dish) BANKED;
char required_tool(UBYTE recipe, UBYTE index) BANKED;
#endif
