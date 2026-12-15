#pragma bank 255
#include <string.h>
#include "design_rules.h"
#include "drawer_map.h"
#include "worktop.h"
#include "bankdata.h"
#include "data_manager.h"
#include "kitchen_neighbors.h"
#define PLAN_LABEL_PIXELS
#include "plan_labels.h"
#include "palette.h"
#include "kitchen_palettes.h"
#include "screen_tiles.h"
#include "vm_ui.h"

// Each 8 px screen position owns one pattern. This avoids changing a second
// station (or its HUD icon) when GB Studio deduplicates their source tiles.
// Bank 0 uses slots 0..191, bank 1 uses 0..167. The next 16 in bank 1
// hold recipe illustrations. The UI and wall graphics start at slot 192.
#define BANK_TILES 192u
#define RECIPE_TILES (20u * 18u - BANK_TILES)
static far_ptr_t sources[2];
static UBYTE gaps[2], full_screen;


static void read_tilesets(void) {
    far_ptr_t background;
    ReadBankedFarPtr(&background, &((const scene_t *)current_scene.ptr)->background, current_scene.bank);
    const background_t *bg = background.ptr;
    ReadBankedFarPtr(sources, &bg->tileset, background.bank);
    ReadBankedFarPtr(sources+1, &bg->cgb_tileset, background.bank);
    for (UBYTE i = 0; i != 2; i++) {
        const tileset_t *tiles = sources[i].ptr;
        // GB Studio aligns the second chunk of each color tileset to slot 192.
        UWORD count = ReadBankedUWORD(&tiles->n_tiles, sources[i].bank);
        gaps[i] = count < BANK_TILES ? BANK_TILES - count : 0;
    }
}

// Slots 88..167 in bank 1 correspond to the bottom four rows. The label
// strips occupy seven tiles next to each preview, with one tile of padding.
#define PLAN_BAR_START (20u * KITCHEN_TILE_ROWS - BANK_TILES)
static void label_strip(UBYTE x, UBYTE row, const UBYTE *pixels) {
    UBYTE first = PLAN_BAR_START + row*20 + x + 2;
    set_bkg_data(first,7,pixels);
    set_bkg_data(first+20,7,pixels+7*16);
}

void plan_label(UBYTE x, UBYTE tool) BANKED {
    VBK_REG = 1;
    label_strip(x,2,plan_names[tool]);
    VBK_REG = 0;
}

void worktop_open_plan(void) BANKED {
    read_tilesets();
    full_screen = PLAN_BACKGROUND;
    terrain_cache_init(FALSE);
    static const UBYTE paper[16] = {0};
    static const UBYTE divider[16] = {128,0,128,0,128,0,128,0,128,0,128,0,128,0,128,0};
    VBK_REG = 1;
    set_bkg_data(PLAN_BAR_START,1,paper);
    set_bkg_data(PLAN_BAR_START+1,1,divider);
    label_strip(TOOL_PREVIEW_X,0,plan_headings[0]);
    label_strip(CELL_PREVIEW_X,0,plan_headings[1]);
    fill_bkg_rect(0,KITCHEN_TILE_ROWS,20,5,8);
    VBK_REG = 0;
    for (UBYTE row = 0; row < 4; row++) {
        UBYTE ids[20];
        for (UBYTE x = 0; x < 20; x++)
            ids[x] = x%10 < 3 ? PLAN_BAR_START : PLAN_BAR_START + row*20 + x;
        ids[10] = PLAN_BAR_START+1;
        set_bkg_tiles(0,KITCHEN_TILE_ROWS+row,20,1,ids);
        if (KITCHEN_TILE_ROWS+row == PREVIEW_Y+1) set_bkg_tiles(0,PREVIEW_DRAWER_ROW,20,1,ids);
    }
    // Both the menu transition and the fade after a test use this palette.
    memcpy(BkgPalette,kitchen_palettes,sizeof(BkgPalette));
    memcpy(&BkgPalette[CABINET_SLOT],cabinet_colors[design.cabinet],sizeof(BkgPalette[0]));
}

// Reload the menu's tiles and colours from the scene, without keeping a RAM copy.
void load_bkg_tileset(const tileset_t *tiles, UBYTE bank) BANKED;
UBYTE do_load_palette(palette_entry_t *dest, const palette_t *palette, UBYTE bank) BANKED;
void worktop_close_plan(void) BANKED {
    if (full_screen != PLAN_BACKGROUND) return;
    kitchen_drawer_display(DRAWERS_OFF);
    for (UBYTE i = 0; i != 2; i++) {
        VBK_REG = i;
        load_bkg_tileset(sources[i].ptr, sources[i].bank);
    }
    VBK_REG = 0;
    far_ptr_t colors;
    ReadBankedFarPtr(&colors,&((const scene_t *)current_scene.ptr)->palette,current_scene.bank);
    do_load_palette(BkgPalette,colors.ptr,colors.bank);
    full_screen = SHARED_BACKGROUND;
}

void worktop_init(void) BANKED {
    read_tilesets();
    full_screen = FULL_BACKGROUND;
    // The scene fades in after setup. Its saved palette drives the fade.
    memcpy(&BkgPalette[CABINET_SLOT],cabinet_colors[design.cabinet],sizeof(BkgPalette[0]));
    terrain_cache_init(TRUE);
}

// Copy a short run of atlas entries at once. The HUD, tickets and recipe
// illustrations share this path, including GB Studio's tile flips and banks.
static void blit(UBYTE sx, UBYTE sy, UBYTE dx, UBYTE dy, UBYTE w, UBYTE h, UBYTE window_slot) {
    UWORD offset = (UWORD)sy * image_tile_width + sx;
    while (h--) {
        UBYTE col = 0;
        while (col < w) {
            UBYTE ids[4], attrs[4];
            UBYTE n = w-col;
            if (n > 4) n = 4;
            MemcpyBanked(ids,image_ptr+offset+col,n,image_bank);
            MemcpyBanked(attrs,image_attr_ptr+offset+col,n,image_attr_bank);
            UWORD slot = window_slot ? BANK_TILES+window_slot : (UWORD)dy*20+dx+col;
            for (UBYTE i = 0; i < n; i++, slot++) {
                UBYTE bank = (attrs[i] >> 3) & 1;
                UBYTE id = ids[i];
                if (id >= 128) id -= gaps[bank];
                const tileset_t *set = sources[bank].ptr;
                UBYTE vbank = slot >= BANK_TILES;
                ids[i] = vbank ? slot-BANK_TILES : slot;
                attrs[i] = (attrs[i] & ~8u) | (vbank << 3);
                VBK_REG = vbank;
                SetBankedBkgData(ids[i],1,set->tiles + (UWORD)id*16,sources[bank].bank);
            }
            VBK_REG = 1;
            if (window_slot) set_win_tiles(dx+col,dy,n,1,attrs);
            else {
                set_bkg_tiles(dx+col,dy,n,1,attrs);
                if (dy < KITCHEN_TILE_ROWS && (dy & 1u))
                    set_bkg_tiles(dx+col,dy+DRAWER_MAP_OFFSET,n,1,attrs);
            }
            VBK_REG = 0;
            if (window_slot) {
                set_win_tiles(dx+col,dy,n,1,ids);
                window_slot += n;
            } else {
                set_bkg_tiles(dx+col,dy,n,1,ids);
                if (dy < KITCHEN_TILE_ROWS && (dy & 1u))
                    set_bkg_tiles(dx+col,dy+DRAWER_MAP_OFFSET,n,1,ids);
            }
            col += n;
        }
        offset += image_tile_width;
        dy++;
    }
}

void kitchen_blit(UBYTE sx, UBYTE sy, UBYTE dx, UBYTE dy, UBYTE w, UBYTE h) BANKED {
    if (!full_screen) stamp(sx,sy,dx,dy,w,h);
    else blit(sx,sy,dx,dy,w,h,FALSE);
}

void kitchen_recipe_icon(UBYTE sx, UBYTE sy, UBYTE column) BANKED {
    if (full_screen) blit(sx,sy,1+column*5,2,2,2,RECIPE_TILES+column*4);
    else vm_overlay_set_submap(NULL,1+column*5,2,2,2,sx,sy);
}

UBYTE worktop_fixture(UBYTE cell, UBYTE picture) BANKED {
    char code = design.cells[cell];
    if (code < 'A' || code > 'Z') return FALSE;
    upload_worktop(code, picture, kitchen_neighbors(cell), cell % 10 * 2, cell / 10 * 2);
    return TRUE;
}
