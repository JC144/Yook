#ifndef YOOK_CAMPAIGN_H
#define YOOK_CAMPAIGN_H

#include <gbdk/platform.h>

// Scene selectors used by the GB Studio kitchen transition.
enum restaurant_id { PHARE, HALLES, FAST_FOOD, FOOD_TRUCK, CUSTOM_KITCHEN };
// The shared service script routes these outcomes to the corresponding scene.
enum service_state { SERVICE_RUNNING, SERVICE_WON, SERVICE_EXPIRED, SERVICE_ABANDONED };
enum item {
    EMPTY, TOMATO, CUCUMBER, CUT_TOMATO, CUT_CUCUMBER, SOUP, SALAD, EMPTY_PLATE, EMPTY_BOWL,
    BUN, RAW_STEAK, GRILLED_STEAK, LETTUCE, BURGER, SIDE_SALAD,
    COLD_PANINI, HOT_PANINI, WAFFLE_MIX, BATTER, WAFFLE
};

typedef struct {
    UBYTE seconds, three_stars, two_stars, count;
    UBYTE orders[8];
} service_level_t;

extern service_level_t active_level;
extern UBYTE restaurant, earned_stars, service_state;
void fixed_camera(void) BANKED;
void story_load(UBYTE stage) BANKED;
void campaign_finish(UBYTE seconds_left, UINT16 fraction) BANKED;
void campaign_design_card(UBYTE icon, UBYTE index, UBYTE count, UBYTE details) BANKED;

#endif
