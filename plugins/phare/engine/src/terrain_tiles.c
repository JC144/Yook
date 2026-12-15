#pragma bank 255
#include "worktop.h"
#include "kitchen_neighbors.h"
#include "cell_upload.h"
#include "wall_tiles.h"

// The bank-1 slots above the recipe pictures are free during service. Cache
// floors and common plain-wall joins there. Rare mixed skins keep private slots.
static UBYTE cache_enabled, cache_wall;
static UWORD cache_used;

void terrain_cache_init(UBYTE service) BANKED {
    cache_enabled = service;
    cache_wall = 255;
    cache_used = 0;
}

static void cached_terrain(UBYTE x, UBYTE y, UBYTE group, const UWORD *parts, UBYTE palette) {
    UBYTE ids[4], tile = 192 + 4*group;
    UWORD bit = 1u << group;
    VBK_REG = 1;
    for (UBYTE q = 0; q < 4; q++) {
        ids[q] = tile+q;
        if (!(cache_used & bit)) set_bkg_data(tile+q,1,terrain_pixels[parts[q]]);
    }
    cache_used |= bit;
    fill_bkg_rect(x,y,2,2,8|palette);
    fill_bkg_rect(x,y+1+DRAWER_MAP_OFFSET,2,1,8|palette);
    VBK_REG = 0;
    set_bkg_tiles(x,y,2,2,ids);
    set_bkg_tiles(x,y+1+DRAWER_MAP_OFFSET,2,1,ids+2);
}

// Paint a horizontal run of undecorated floor in two tile-map writes. Most
// kitchen aisles share these four patterns, including after a service restart.
UBYTE draw_floor_run(UBYTE cell) BANKED {
    static const UBYTE top[20] = {192,193,192,193,192,193,192,193,192,193,192,193,192,193,192,193,192,193,192,193};
    static const UBYTE bottom[20] = {194,195,194,195,194,195,194,195,194,195,194,195,194,195,194,195,194,195,194,195};
    UBYTE x = cell%10, last = cell, end = cell+(9-x);
    while (last < end && design.cells[last+1] == '.' && !terrain_detail(last+1)) last++;
    UBYTE width = (last-cell+1)*2, y = cell/10*2;
    UBYTE palette = terrain_palette[FLOOR_START+design.floor];
    VBK_REG = 1;
    if (!(cache_used & 1)) {
        const UWORD *parts = floor_parts[floor_row[design.floor]];
        for (UBYTE q = 0; q < 4; q++) set_bkg_data(192+q,1,terrain_pixels[parts[q]]);
        cache_used |= 1;
    }
    fill_bkg_rect(x*2,y,width,2,8|palette);
    fill_bkg_rect(x*2,y+1+DRAWER_MAP_OFFSET,width,1,8|palette);
    VBK_REG = 0;
    set_bkg_tiles(x*2,y,width,1,top);
    set_bkg_tiles(x*2,y+1,width,1,bottom);
    set_bkg_tiles(x*2,y+1+DRAWER_MAP_OFFSET,width,1,bottom);
    return last;
}

static void paint_terrain(UBYTE x, UBYTE y, UBYTE style, UBYTE floor, UBYTE detail, UBYTE mask) {
    const UWORD *parts;
    UBYTE row, group = 255;
    if (floor) {
        row = detail*FLOOR_STYLES + style;
        parts = floor == START_MARKER ? start_parts[start_row[row]] : floor_parts[floor_row[row]];
        row += FLOOR_START;
        group = detail;
    } else {
        row = detail*WALL_STYLES + style;
        parts = wall_parts[wall_row[row]] + 4*mask;
        // Groups 0..3 hold floor finishes. Cache connected walls in 4..15.
        if (!detail && mask && mask < 13) {
            if (cache_wall == 255) cache_wall = style;
            if (style == cache_wall) group = 3+mask;
        }
    }
    if (cache_enabled && group < 16) {
        cached_terrain(x,y,group,parts,terrain_palette[row]);
        return;
    }
    upload_cell(x,y,terrain_pixels,parts,terrain_palette[row],terrain_palette[row]);
}

void draw_terrain(UBYTE cell, UBYTE style, UBYTE floor) BANKED {
    paint_terrain(cell%10*2,cell/10*2,style,floor,terrain_detail(cell),floor ? 0 : kitchen_neighbors(cell));
}

void plan_preview(UBYTE x, char code, UBYTE detail, UBYTE mask) BANKED {
    if (code == '#') paint_terrain(x,PREVIEW_Y,design.wall,WALL_TERRAIN,detail,mask);
    else if (code == '.' || code == '@')
        paint_terrain(x,PREVIEW_Y,design.floor,code == '@' ? START_MARKER : FLOOR_TERRAIN,detail,0);
    else upload_worktop(code,0,mask,x,PREVIEW_Y);
}
