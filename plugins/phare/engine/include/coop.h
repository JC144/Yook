#ifndef YOOK_COOP_H
#define YOOK_COOP_H

#include <gbdk/platform.h>

enum coop_role { OFFLINE, HOST, GUEST };
enum coop_tick { COOP_WAIT, COOP_STEP, COOP_LEFT, COOP_MISMATCH };
typedef struct { UBYTE held, pressed; } chef_input_t;

extern UBYTE coop_role, coop_stage;
extern chef_input_t coop_inputs[2]; /* Host first on both cartridges. */
void coop_open(UBYTE role, UBYTE stage) BANKED;
UBYTE coop_lobby(void) BANKED;
UBYTE coop_frame(void) BANKED;
void coop_leave(void) BANKED;
void coop_stop(void) BANKED;

#endif
