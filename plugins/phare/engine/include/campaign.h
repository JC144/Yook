#ifndef YOOK_CAMPAIGN_H
#define YOOK_CAMPAIGN_H

#include <gbdk/platform.h>

enum item { EMPTY, TOMATO, CUCUMBER, CUT_TOMATO, CUT_CUCUMBER, SOUP, SALAD, EMPTY_PLATE, EMPTY_BOWL };

typedef struct {
    UBYTE seconds, three_stars, two_stars, count;
    UBYTE orders[8];
} service_level_t;

extern service_level_t active_level;
extern UBYTE restaurant, earned_stars;
void campaign_finish(UBYTE seconds_left, UINT16 fraction) BANKED;

#endif
