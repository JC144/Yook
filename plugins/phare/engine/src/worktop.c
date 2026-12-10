#pragma bank 255
#include "worktop.h"
#include "bankdata.h"
#include "data_manager.h"
#include "kitchen_neighbors.h"
#include "menu_card.h"
#include "worktop_edges.h"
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
static const UBYTE reversed[] = {0,8,4,12,2,10,6,14,1,9,5,13,3,11,7,15};

static UBYTE station(char code) {
    return code >= 'A' && code <= 'Z';
}

static UBYTE workstation_mask(UBYTE x, UBYTE y) {
    UBYTE i = (y/2)*10 + x/2;
    if (y >= 14 || !station(design.cells[i])) return 0;
    return kitchen_neighbors(i);
}

static UBYTE needs_pattern(UBYTE x, UBYTE y) {
    return y < 14 && (workstation_mask(x,y) || design.cells[y/2*10 + x/2] == 'R');
}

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

void worktop_open_plan(void) BANKED {
    read_tilesets();
    full_screen = PLAN_BACKGROUND;
    // Keep the plan labels available while station art occupies the menu atlas.
    VBK_REG = 1;
    for (UBYTE i = 0; i != sizeof(menu_glyphs); i++) {
        UBYTE id = menu_glyphs[i], bank = (menu_glyph_attrs[i] >> 3) & 1;
        if (id >= 128) id -= gaps[bank];
        const tileset_t *set = sources[bank].ptr;
        SetBankedBkgData(PLAN_FONT_START+i, 1, set->tiles+(UWORD)id*16, sources[bank].bank);
    }
    VBK_REG = 0;
    load_wall_tiles();
}

// GB Studio uses this routine to restore both chunks of a scene's tileset.
void load_bkg_tileset(const tileset_t *tiles, UBYTE bank) BANKED;
void worktop_close_plan(void) BANKED {
    for (UBYTE i = 0; i != 2; i++) {
        VBK_REG = i;
        load_bkg_tileset(sources[i].ptr, sources[i].bank);
    }
    VBK_REG = 0;
    full_screen = SHARED_BACKGROUND;
}

UBYTE worktop_init(const UBYTE *wall_slots) BANKED {
    read_tilesets();
    // Most kitchens fit their joined stations beside the wall graphics.
    // In that case the native background, HUD and recipe atlas stay in VRAM.
    UBYTE available = 0, needed = 0;
    for (UBYTE i = 0; i != 64; i++)
        if (!(wall_slots[i >> 3] & (1u << (i & 7)))) available++;
    for (UBYTE i = 0; i < CELL_COUNT; i++)
        if (needs_pattern(i%10*2,i/10*2)) needed++;
    full_screen = needed > available/4;
    if (!full_screen) {
        UBYTE next = 0;
        for (UBYTE i = 0; i < CELL_COUNT; i++) {
            UBYTE x = i%10*2, y = i/10*2;
            if (!needs_pattern(x,y)) continue;
            UBYTE ids[4];
            for (UBYTE q = 0; q != 4; q++, next++) {
                while (wall_slots[next >> 3] & (1u << (next & 7))) next++;
                ids[q] = BANK_TILES + next;
            }
            set_bkg_tiles(x,y,2,2,ids);
        }
    }
    return full_screen;
}

static void display_tile(UBYTE x, UBYTE y, UBYTE attr, const UBYTE *source, UBYTE bank, UBYTE window_slot) {
    UWORD slot = window_slot ? BANK_TILES + window_slot : (UWORD)y*20+x;
    UBYTE vbank = !full_screen || slot >= BANK_TILES;
    UBYTE tile = full_screen ? (vbank ? slot - BANK_TILES : slot) : get_bkg_tile_xy(x,y);
    UBYTE mask = (window_slot || full_screen == PLAN_BACKGROUND) ? 0 : workstation_mask(x,y);
    if (mask) {
        UBYTE pixels[16], output[16];
        MemcpyBanked(pixels, source, sizeof(pixels), bank);
        UBYTE shape = profile[design.cells[y/2*10 + x/2] - 'A'];
        const UBYTE *edge = edges[edge_index[shape][mask*4 + (y&1)*2 + (x&1)]];
        for (UBYTE row = 0; row < 8; row++) {
            UBYTE src_row = (attr & 0x40) ? 7-row : row;
            for (UBYTE plane = 0; plane != 2; plane++) {
                UBYTE data = pixels[src_row*2+plane];
                if (attr & 0x20) data = (reversed[data & 15] << 4) | reversed[data >> 4];
                output[row*2+plane] = (data & edge[0]) | edge[1+plane];
            }
            edge += 3;
        }
        attr &= ~0x60;
        VBK_REG = vbank;
        set_bkg_data(tile, 1, output);
    } else {
        VBK_REG = vbank;
        SetBankedBkgData(tile, 1, source, bank);
    }
    attr = (attr & ~8u) | (vbank << 3);
    VBK_REG = 1;
    if (window_slot) set_win_tile_xy(x,y,attr);
    else set_bkg_tile_xy(x,y,attr);
    VBK_REG = 0;
    if (window_slot) set_win_tile_xy(x,y,tile);
    else set_bkg_tile_xy(x,y,tile);
}

static void blit(UBYTE sx, UBYTE sy, UBYTE dx, UBYTE dy, UBYTE w, UBYTE h, UBYTE window_slot) {
    UWORD offset = (UWORD)sy * image_tile_width + sx;
    while (h--) {
        for (UBYTE col = 0; col < w; col++) {
            UBYTE attr = ReadBankedUBYTE(image_attr_ptr + offset + col, image_attr_bank);
            UBYTE id = ReadBankedUBYTE(image_ptr + offset + col, image_bank);
            UBYTE bank = (attr >> 3) & 1;
            if (id >= 128) id -= gaps[bank];
            const tileset_t *set = sources[bank].ptr;
            display_tile(dx+col,dy,attr,set->tiles + (UWORD)id*16,sources[bank].bank,window_slot);
            if (window_slot) window_slot++;
        }
        offset += image_tile_width;
        dy++;
    }
}

void kitchen_blit(UBYTE sx, UBYTE sy, UBYTE dx, UBYTE dy, UBYTE w, UBYTE h) BANKED {
    if (!full_screen && !needs_pattern(dx,dy)) stamp(sx,sy,dx,dy,w,h);
    else blit(sx,sy,dx,dy,w,h,FALSE);
}

void kitchen_recipe_icon(UBYTE sx, UBYTE sy, UBYTE column) BANKED {
    if (full_screen) blit(sx,sy,1+column*5,2,2,2,RECIPE_TILES+column*4);
    else vm_overlay_set_submap(NULL,1+column*5,2,2,2,sx,sy);
}

UBYTE worktop_fixture(UBYTE cell, UBYTE picture) BANKED {
    char code = design.cells[cell];
    if (!station(code)) return FALSE;
    UBYTE x = cell % 10 * 2, y = cell / 10 * 2;
    UBYTE mask = workstation_mask(x,y);
    if (!mask && code != 'R' && full_screen != PLAN_BACKGROUND) return FALSE;
    upload_worktop(code,picture,mask,x,y,full_screen);
    return TRUE;
}
