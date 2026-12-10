#ifndef YOOK_DESIGN_STORE_H
#define YOOK_DESIGN_STORE_H
#include "workshop.h"

UBYTE library_slot(UBYTE index, UBYTE published_only) BANKED;
void library_read(UBYTE slot) BANKED;
void library_save(void) BANKED;
void library_append(void) BANKED;
void library_remove(void) BANKED;
void library_move(INT8 direction) BANKED;
extern UBYTE design_slot;
#endif
