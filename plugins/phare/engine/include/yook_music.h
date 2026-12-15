#ifndef YOOK_MUSIC_H
#define YOOK_MUSIC_H

#include "music_manager.h"

extern UBYTE music_muted;
extern volatile UBYTE music_hurry;

// GB Studio 4.3's music_pause() lives in the driver's switchable bank.
// Set its ISR flag from either scene bank, cutting the sound only on entry.
extern volatile UBYTE music_play_isr_pause;
static inline void pause_theme(UBYTE paused) {
    if (paused == music_play_isr_pause) return;
    music_play_isr_pause = paused;
    if (paused) music_sound_cut();
}

#endif
