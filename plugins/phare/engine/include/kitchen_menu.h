#ifndef YOOK_KITCHEN_MENU_H
#define YOOK_KITCHEN_MENU_H

#include <gbdk/platform.h>

enum kitchen_action { CONTINUE_SERVICE, PAUSE_SERVICE, LEAVE_SERVICE };

UBYTE recipe_book_input(void) BANKED;
UBYTE kitchen_menu_input(UBYTE pressed) BANKED;
void kitchen_link_wait(UBYTE visible) BANKED;
void kitchen_menu_close(void) BANKED;

#endif
