#ifndef YOOK_KITCHEN_LAYOUTS_H
#define YOOK_KITCHEN_LAYOUTS_H

// Each character is one 16 px cell. The artwork and scene collisions use
// these same rows. I and J are the two independent serving shelves.
static const char quay_layout[] =
    "##T#D#C###"
    "B........#"
    "M........G"
    "#...IJ...#"
    "S........X"
    "A...@....#"
    "##########";

static const char fast_food_layout[] =
    "##T#D#L###"
    "K........#"
    "M........G"
    "#...IJ...#"
    "U........X"
    "N...@....S"
    "#######A##";

static const char food_truck_layout[] =
    "##########"
    "##########"
    "#P##D##W##"
    "#...@....G"
    "#H#I#F#JX#"
    "##########"
    "##########";

#endif
