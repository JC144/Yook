#ifndef YOOK_SERVICE_FX_H
#define YOOK_SERVICE_FX_H

#include <gbdk/platform.h>

extern UBYTE service_fx_active;
void service_fx_init(void) BANKED;
void clock_alert(UBYTE seconds) BANKED;
void clock_hide_face(void) BANKED;
// Returns TRUE when the lifted ticket leaves the HUD.
UBYTE service_fx_tick(void) BANKED;
void station_ready(UBYTE cell, UBYTE item) BANKED;
void station_clear(UBYTE cell) BANKED;
void ticket_lift(UBYTE x, UBYTE dish) BANKED;

#endif
