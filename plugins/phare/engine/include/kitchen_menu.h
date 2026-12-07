#ifndef YOOK_KITCHEN_MENU_H
#define YOOK_KITCHEN_MENU_H

#include <gbdk/platform.h>

// Both input handlers consume the frame while their menu is in use.
UBYTE recipe_book_input(void) BANKED;
UBYTE kitchen_menu_input(void) BANKED;
void kitchen_menu_close(void) BANKED;

#endif
