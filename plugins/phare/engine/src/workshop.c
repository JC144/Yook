#pragma bank 255
#include "ui_text.h"
#include <string.h>
#include "design_rules.h"
#include "design_store.h"
#include "input.h"
#include "kitchen_neighbors.h"
#include "kitchen_menu.h"
#include "menu_card.h"
#include "worktop.h"
#include "drawer_map.h"

enum screen {
    LIBRARY, ACTIONS, TEMPLATE, DESK, PLAN, PALETTE, RECIPES, REQUIREMENTS,
    ORDERS, PICK_DISH, TIMING, NAME, SORT, DELETE_CHECK, PROBLEM, APPEARANCE
};
enum desk_item { EDIT_PLAN, EDIT_RECIPES, EDIT_ORDERS, EDIT_TIME, EDIT_NAME, TEST, PUBLISH };
static const char tools[] = TOOL_CODES;
static const char * const tool_names[] = {
    TXT_TOOL_FLOOR, TXT_TOOL_WALL, TXT_TOOL_CHEF, TXT_TOOL_PASS, TXT_TOOL_BIN,
    TXT_TOOL_SHELF_ONE, TXT_TOOL_SHELF_TWO, TXT_TOOL_TOMATOES, TXT_TOOL_BOARD, TXT_TOOL_POT,
    TXT_TOOL_CUCUMBERS, TXT_TOOL_BOWLS, TXT_TOOL_SALAD, TXT_TOOL_PLATES, TXT_TOOL_STEAKS,
    TXT_TOOL_BUNS, TXT_TOOL_LETTUCE, TXT_TOOL_BURGER, TXT_TOOL_GRILL, TXT_TOOL_PANINIS,
    TXT_TOOL_MIX, TXT_TOOL_PRESS, TXT_TOOL_MIXING_BOWL, TXT_TOOL_IRON
};
static const char * const dish_names[] = {
    TXT_TICKET_SOUP, TXT_RECIPE_GARDEN_NAME_UPPER, TXT_RECIPE_BURGER_NAME_UPPER,
    TXT_RECIPE_SIDE_NAME_UPPER, TXT_RECIPE_PANINI_NAME_UPPER, TXT_RECIPE_WAFFLE_NAME_UPPER
};
static const char * const templates[] = {
    TXT_EDITOR_EMPTY_PLAN, TXT_RESTAURANT_LIGHTHOUSE, TXT_RESTAURANT_FAST_FOOD,
    TXT_RESTAURANT_TRUCK
};
static const char * const styles[] = {
    TXT_RESTAURANT_FAST_FOOD, TXT_RESTAURANT_TRUCK, TXT_RESTAURANT_LIGHTHOUSE, TXT_RESTAURANT_MARKET
};
static const char * const wall_details[] = {TXT_STYLE_PLAIN, TXT_STYLE_PORTHOLE, TXT_STYLE_WHEEL};
static const char * const floor_details[] = {TXT_STYLE_PLAIN, TXT_STYLE_REPAIR, TXT_STYLE_SCUFF, TXT_STYLE_ROAD};
static UBYTE style_row, wall_brush, floor_brush, old_detail;
static const char * const desk_items[] = {
    TXT_EDITOR_PLAN, TXT_MENU_RECIPES, TXT_EDITOR_ORDERS, TXT_EDITOR_TIMING, TXT_EDITOR_NAME,
    TXT_EDITOR_TEST, TXT_EDITOR_PUBLISH
};
static const char * const actions[] = {
    TXT_ACTION_PLAY, TXT_ACTION_EDIT, TXT_ACTION_DUPLICATE, TXT_ACTION_REORDER,
    TXT_ACTION_DELETE
};
static const char * const time_labels[] = {
    TXT_EDITOR_DURATION, TXT_EDITOR_THREE_STARS, TXT_EDITOR_TWO_STARS
};
static const char alphabet[] = " ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
static UBYTE screen, campaign_view, index_in_list, desk_item, action_item, template_id;
static UBYTE cursor, tool, recipe, ticket, dish_pick, timing, name_pos, problem;
static UBYTE undo_cell, moved_from, undo_published, undo_stars;
static char old_tile, moved_tile, typed[NAME_LENGTH+1];
static const char *notice;
static UBYTE test_time, adjust_after_test;

// Menu glyphs may be flipped or placed in the second CGB VRAM bank.
static void line(UBYTE x, UBYTE y, const char *s) {
    UBYTE tiles[20], attrs[20], n = 0;
    while (*s && x+n<20) {
        UBYTE i = menu_glyph(*s++);
        tiles[n] = screen == PLAN ? PLAN_FONT_START+i : menu_glyphs[i];
        attrs[n++] = menu_glyph_attrs[i] | (screen == PLAN ? 8 : 0);
    }
    if (n) {
        set_bkg_tiles(x,y,n,1,tiles);
        VBK_REG = 1;
        set_bkg_tiles(x,y,n,1,attrs);
        VBK_REG = 0;
    }
}

static void middle(UBYTE y, const char *s) {
    line((20-(UBYTE)strlen(s))/2,y,s);
}
static void arrow(UBYTE x, UBYTE y) { stamp(9,22,x,y,1,1); }
static void choice(UBYTE y, const char *label, UBYTE selected) {
    line(2,y,label);
    if (selected) arrow(0,y);
}
static void duration(UBYTE x, UBYTE y, UBYTE value) {
    char t[] = "0:00";
    t[0] += value / 60;
    t[2] += value % 60 / 10;
    t[3] += value % 10;
    line(x,y,t);
}
static UBYTE tool_index(char code) {
    UBYTE i=0;
    while (tools[i] && tools[i] != code) i++;
    return i;
}
static UBYTE count(void) { return library_count(campaign_view); }
static UBYTE new_entry(void) { return index_in_list == count(); }

static void select_entry(void) {
    UBYTE slot = library_slot(index_in_list,campaign_view);
    if (slot != NO_CELL) {
        library_read(slot);
        active_level = design.level;
    }
}

static void library_card(void) {
    UBYTE used = library_count(FALSE);
    char text[21];
    menu_format(text, TXT_EDITOR_SLOTS, used, 0);
    middle(CARD_HEADER,TXT_MENU_EDITOR);
    middle(CARD_HEADER+1,text);
    UBYTE is_new = new_entry();
    card_vignette(is_new ? BOOK : design.published ? STOVE : KITCHEN_PLAN,
                  index_in_list,used+(used<WORKSHOP_SLOTS));
    if (is_new) {
        middle(CARD_LABEL,TXT_EDITOR_NEW);
        middle(CARD_FOOTER,TXT_HINT_CREATE);
    } else {
        middle(CARD_LABEL,design.name);
        middle(CARD_LABEL+1,design.published ? TXT_EDITOR_PUBLISHED : TXT_EDITOR_DRAFT);
        menu_format(text, TXT_EDITOR_STARS, design.stars, 0);
        middle(CARD_STARS,text);
        menu_format(text, design.level.count == 1 ? TXT_STATS_DISH : TXT_STATS_DISHES, design.level.count, 0);
        line(3,CARD_CAPTION,text);
        duration(13,CARD_CAPTION,design.level.seconds);
        middle(CARD_FOOTER,TXT_HINT_OPEN);
    }
}

static void cursor_mark(void) {
    kitchen_blit(9,22,(cursor%10)*2,(cursor/10)*2+1,1,1);
}
static void plan_bar(void) {
    UBYTE space = menu_glyph(' ');
    fill_bkg_rect(0,14,20,4,PLAN_FONT_START+space);
    VBK_REG = 1;
    fill_bkg_rect(0,14,20,4,menu_glyph_attrs[space] | 8);
    VBK_REG = 0;
    line(0,14,tool_names[tool]);
    line(0,15,TXT_EDITOR_HERE);
    line(4,15,tool_names[tool_index(design.cells[cursor])]);
    if (test_time) { line(15,14,TXT_EDITOR_TRIAL); duration(16,15,test_time); }
    line(0,16,TXT_HINT_PLACE);
    line(0,17,TXT_HINT_TEST);
}
static void show_hovered_tool(void) {
    line(4,15,"                ");
    line(4,15,tool_names[tool_index(design.cells[cursor])]);
}

static void order_list(void) {
    middle(0,TXT_EDITOR_ORDERS);
    for (UBYTE i=0; i<design.level.count; i++) {
        char n[] = "1";
        n[0] += i;
        line(1,i+2,n);
        line(3,i+2,dish_names[recipe_of(design.level.orders[i])]);
        if (i==ticket) arrow(0,i+2);
    }
    if (design.level.count<8) choice(2+design.level.count,TXT_EDITOR_ADD_TICKET,ticket==design.level.count);
    line(0,13,TXT_HINT_CHOOSE);
    line(0,14,TXT_HINT_SORT);
    line(0,15,TXT_HINT_REMOVE);
    line(0,17,notice ? notice : TXT_HINT_BACK);
}

void workshop_draw(void) BANKED {
    stamp(0,0,0,0,20,18);
    switch (screen) {
        case LIBRARY:
            // The large story title needs the stack space used by the library's text buffers.
            if (campaign_view) campaign_design_card(index_in_list,count());
            else library_card();
            break;
        case ACTIONS:
            middle(0,design.name);
            for (UBYTE i=0; i<5; i++) choice(4+i*2,actions[i],action_item==i);
            break;
        case TEMPLATE:
            middle(0,TXT_EDITOR_TEMPLATE);
            for (UBYTE i=0; i<4; i++) choice(4+i*2,templates[i],template_id==i);
            break;
        case DESK:
            middle(0,design.name);
            middle(1,design.published ? TXT_EDITOR_PUBLISHED : TXT_EDITOR_DRAFT);
            for (UBYTE i=0; i<=PUBLISH; i++)
                line(1,3+2*i,i==PUBLISH && design.published ? TXT_EDITOR_UNPUBLISH : desk_items[i]);
            arrow(0,3+2*desk_item);
            line(0,17,TXT_HINT_LIBRARY);
            return;
        case PLAN:
            worktop_open_plan();
            for (UBYTE i=0; i<CELL_COUNT; i++) draw_plan_cell(i);
            cursor_mark();
            plan_bar();
            kitchen_drawer_display(TRUE);
            break;
        case PALETTE: {
            middle(0,TXT_EDITOR_PALETTE);
            UBYTE start = tool & 0xF8u;
            for (UBYTE row=0; row<8; row++)
                choice(3+row,tool_names[start+row],tool==start+row);
            line(0,12,TXT_HINT_STYLE);
            line(0,13,TXT_HINT_PAGE);
            line(0,15,TXT_HINT_CHOOSE_BACK);
            line(0,17,TXT_HINT_UNDO);
            break;
        }
        case APPEARANCE: {
            static const char * const labels[] = {TXT_STYLE_CABINET, TXT_TOOL_WALL, TXT_TOOL_FLOOR, TXT_STYLE_WALL_DETAIL, TXT_STYLE_FLOOR_DETAIL};
            const char *values[] = {styles[design.cabinet], design.wall ? styles[design.wall-1] : TXT_STYLE_PLAIN,
                                    styles[design.floor], wall_details[wall_brush], floor_details[floor_brush]};
            middle(0,TXT_STYLE_TITLE);
            for (UBYTE i = 0; i < 5; i++) {
                choice(2+i*3,labels[i],i==style_row);
                line(3,3+i*3,values[i]);
            }
            break;
        }
        case RECIPES:
            middle(0,TXT_MENU_RECIPES);
            for (UBYTE i=0; i<DISH_COUNT; i++) {
                choice(3+i*2,dish_names[i],recipe==i);
                if (design.recipes & (1u<<i)) line(19,3+i*2,TXT_EDITOR_CHECKED);
            }
            line(0,15,TXT_HINT_TOGGLE);
            line(0,16,TXT_HINT_REQUIREMENTS);
            break;
        case REQUIREMENTS:
            middle(0,dish_names[recipe]);
            line(1,3,TXT_EDITOR_STATION); line(16,3,TXT_EDITOR_PLACED);
            for (UBYTE i=0; required_tool(recipe,i); i++) {
                char code = required_tool(recipe,i);
                line(1,5+i,tool_names[tool_index(code)]);
                line(16,5+i,design_find(code)==NO_CELL ? TXT_ANSWER_NO : TXT_ANSWER_YES);
            }
            break;
        case ORDERS: order_list(); return;
        case PICK_DISH:
            middle(0,TXT_EDITOR_PICK_DISH);
            for (UBYTE i=0; i<DISH_COUNT; i++)
                if (design.recipes & (1u<<i)) choice(3+i*2,dish_names[i],dish_pick==i);
            break;
        case TIMING: {
            middle(0,TXT_EDITOR_TIMING);
            for (UBYTE i=0; i<3; i++) choice(4+i*2,time_labels[i],timing==i);
            duration(14,4,design.level.seconds);
            duration(14,6,design.level.three_stars);
            duration(14,8,design.level.two_stars);
            if (test_time) { line(1,11,TXT_EDITOR_LAST_TEST); duration(14,11,test_time); }
            line(0,14,TXT_HINT_SECONDS);
            break;
        }
        case NAME:
            middle(0,TXT_EDITOR_KITCHEN_NAME);
            line(4,7,typed);
            arrow(4+name_pos,8);
            line(0,12,TXT_HINT_LETTER);
            line(0,14,TXT_HINT_POSITION);
            line(0,16,TXT_HINT_SAVE_CANCEL);
            break;
        case SORT: {
            char n[21];
            menu_format(n, TXT_EDITOR_POSITION, index_in_list+1, count());
            middle(1,design.name);
            middle(7,n);
            middle(12,TXT_HINT_LEFT_RIGHT);
            break;
        }
        case DELETE_CHECK:
            middle(1,TXT_EDITOR_DELETE_KITCHEN);
            middle(6,design.name);
            choice(10,TXT_ACTION_CANCEL,!action_item);
            choice(12,TXT_ACTION_DELETE,action_item);
            break;
        case PROBLEM:
            middle(1,TXT_EDITOR_INCOMPLETE);
            if (problem==NO_ORDERS) middle(7,TXT_EDITOR_NO_ORDERS);
            else {
                middle(6,tool_names[tool_index(issue_tool)]);
                middle(9,problem==NEED_TOOL ? TXT_EDITOR_MISSING : TXT_EDITOR_BLOCKED);
            }
            middle(14,TXT_HINT_FIX);
            break;
    }
    if (notice) line(0,17,notice);
    else if (screen!=LIBRARY && screen!=PLAN && screen!=PALETTE && screen!=NAME) line(0,17,TXT_HINT_BACK);
}

void workshop_open(UBYTE published_only) BANKED {
    campaign_view = published_only;
    screen = LIBRARY;
    index_in_list = 0;
    notice = NULL;
    select_entry();
}

void workshop_return(void) BANKED {
    if (workshop_play == DESIGN_TEST) {
        test_time = workshop_elapsed;
        screen = adjust_after_test ? TIMING : PLAN;
        if (adjust_after_test) { desk_item=EDIT_TIME; timing=0; }
    } else if (workshop_play == DESIGN_SERVICE) {
        screen = LIBRARY;
        if (campaign_view && service_state == SERVICE_WON) {
            UBYTE played = index_in_list, total = count();
            do {
                if (++index_in_list == total) index_in_list = 0;
                select_entry();
            } while (index_in_list != played && design.stars);
        }
    }
    workshop_play = BUILTIN_SERVICE;
}
void workshop_adjust_after_test(void) BANKED { adjust_after_test = TRUE; }

static void changed(void) {
    design.stars = design.published = 0;
    if (screen != PLAN) undo_cell = NO_CELL;
    test_time = 0;
}
static void begin_edit(void) {
    screen = DESK;
    wall_brush = floor_brush = style_row = 0;
    desk_item = tool = recipe = ticket = timing = 0;
    cursor = design_find('@');
    if (cursor==NO_CELL) cursor=34;
    undo_cell = NO_CELL;
    test_time = 0;
}
static UBYTE launch(UBYTE mode) {
    problem = design_validate();
    if (problem) { screen = PROBLEM; return EDITING; }
    active_level = design.level;
    restaurant = CUSTOM_KITCHEN;
    workshop_play = mode;
    workshop_elapsed = 0;
    adjust_after_test = FALSE;
    library_save();
    return LAUNCH_DESIGN;
}
static void enter_name(void) {
    memset(typed,' ',NAME_LENGTH);
    memcpy(typed,design.name,strlen(design.name));
    typed[NAME_LENGTH] = 0;
    name_pos = 0;
    screen = NAME;
}

static void redraw_neighbors(UBYTE cell) {
    if (cell >= 10) draw_plan_cell(cell-10);
    if (cell%10 < 9) draw_plan_cell(cell+1);
    if (cell < CELL_COUNT-10) draw_plan_cell(cell+10);
    if (cell%10) draw_plan_cell(cell-1);
}

static void place(void) {
    char tile = tools[tool];
    UBYTE detail = tile == '#' ? wall_brush : tile == '.' ? floor_brush :
                   tile == '@' && design.cells[cursor] == '.' ? terrain_detail(cursor) : 0;
    if (design.cells[cursor]==tile && (tile == '@' || terrain_detail(cursor)==detail)) return;
    moved_from = NO_CELL;
    // Dispensers may repeat. Each appliance, shelf, pass and chef has its own state.
    const char *unique = "@GIJDMUSRVHW";
    while (*unique && *unique != tile) unique++;
    if (*unique) {
        moved_from = design_find(tile);
        if (moved_from!=NO_CELL) {
            moved_tile = tile;
            design.cells[moved_from] = '.';
            draw_plan_cell(moved_from);
        }
    }
    undo_cell = cursor;
    old_tile = design.cells[cursor];
    old_detail = terrain_detail(cursor);
    set_terrain_detail(cursor,detail);
    undo_published = design.published;
    undo_stars = design.stars;
    design.cells[cursor] = tile;
    redraw_neighbors(cursor);
    if (moved_from != NO_CELL) redraw_neighbors(moved_from);
    if (old_tile != tile) changed();
    library_save();
}
static void undo(void) {
    if (undo_cell==NO_CELL) return;
    design.cells[undo_cell] = old_tile;
    set_terrain_detail(undo_cell,old_detail);
    if (moved_from!=NO_CELL) design.cells[moved_from] = moved_tile;
    cursor = undo_cell;
    undo_cell = NO_CELL;
    design.published = undo_published;
    design.stars = undo_stars;
    library_save();
}

static void adjust_time(INT8 direction) {
    service_level_t *l = &design.level;
    UBYTE *value = timing==0 ? &l->seconds : timing==1 ? &l->three_stars : &l->two_stars;
    INT16 next = (INT16)*value + direction*5;
    if (next<5 || next>250 || (timing && next>l->seconds) ||
        (timing==1 && next>l->two_stars) || (timing==2 && next<l->three_stars)) return;
    *value = next;
    if (l->two_stars>l->seconds) l->two_stars=l->seconds;
    if (l->three_stars>l->two_stars) l->three_stars=l->two_stars;
    UBYTE last = test_time;
    changed();
    test_time = last;
    library_save();
}
static void scroll_index(UBYTE *n, INT8 dir, UBYTE max) {
    INT16 target = (INT16)*n + dir;
    if (target>=0 && target<=max) *n = target;
}

static void change_ticket(INT8 vertical, INT8 horizontal) {
    service_level_t *l = &design.level;
    if (vertical) scroll_index(&ticket,vertical,l->count<8 ? l->count : 7);
    else if (horizontal && ticket<l->count) {
        UBYTE dest = ticket + horizontal;
        if (dest>=l->count) return;
        UBYTE other=l->orders[dest];
        l->orders[dest]=l->orders[ticket];
        l->orders[ticket]=other;
        ticket=dest;
        changed();
        library_save();
    } else if (INPUT_SELECT_PRESSED && ticket<l->count) {
        for (UBYTE i=ticket+1; i<l->count; i++) l->orders[i-1]=l->orders[i];
        l->orders[--l->count]=EMPTY;
        changed();
        library_save();
    } else if (INPUT_A_PRESSED) {
        if (!design.recipes) { notice=TXT_EDITOR_CHOOSE_RECIPES; return; }
        dish_pick = ticket<l->count ? recipe_of(l->orders[ticket]) : 0;
        while (!(design.recipes & (1u<<dish_pick))) dish_pick++;
        screen=PICK_DISH;
    }
}

UBYTE workshop_tick(void) BANKED {
    if (screen==LIBRARY && campaign_view && recipe_book_input()) return EDITING;
    INT8 v = INPUT_DOWN_PRESSED ? 1 : INPUT_UP_PRESSED ? -1 : 0;
    INT8 h = INPUT_RIGHT_PRESSED ? 1 : INPUT_LEFT_PRESSED ? -1 : 0;
    if (!v && !h && !INPUT_A_PRESSED && !INPUT_B_PRESSED && !INPUT_SELECT_PRESSED && !INPUT_START_PRESSED)
        return EDITING;
    UBYTE result = EDITING, previous_screen = screen;
    notice=NULL;
    if (INPUT_B_PRESSED) {
        switch (screen) {
            case LIBRARY: return CLOSE_WORKSHOP;
            case TEMPLATE: case ACTIONS: case DESK: screen=LIBRARY; select_entry(); break;
            case SORT: case DELETE_CHECK: screen=ACTIONS; action_item=0; break;
            case PALETTE: screen=PLAN; break;
            case APPEARANCE: screen=PALETTE; break;
            case PICK_DISH: screen=ORDERS; break;
            case REQUIREMENTS: screen=RECIPES; break;
            default: screen=DESK; break;
        }
    } else switch (screen) {
        case LIBRARY:
            if (h) {
                UBYTE total=count();
                scroll_index(&index_in_list,h,(!campaign_view && total<WORKSHOP_SLOTS) ? total : total-1);
                select_entry();
            } else if (INPUT_A_PRESSED) {
                if (new_entry()) { screen=TEMPLATE; template_id=0; }
                else if (campaign_view) result=launch(DESIGN_SERVICE);
                else { screen=ACTIONS; action_item=0; }
            }
            break;
        case TEMPLATE:
            scroll_index(&template_id,v,3);
            if (INPUT_A_PRESSED) {
                design_template(template_id);
                menu_format(design.name, TXT_EDITOR_DEFAULT_NAME, index_in_list+1, 0);
                library_append();
                begin_edit();
            }
            break;
        case ACTIONS:
            scroll_index(&action_item,v,4);
            if (INPUT_A_PRESSED) switch (action_item) {
                case 0:
                    if (design.published) result=launch(DESIGN_SERVICE);
                    else { begin_edit(); result=launch(DESIGN_TEST); }
                    break;
                case 1: begin_edit(); break;
                case 2:
                    if (count()==WORKSHOP_SLOTS) notice=TXT_EDITOR_FULL;
                    else {
                        index_in_list=count();
                        // Keep a recognizable prefix and give the copy its own name.
                        UBYTE n=strlen(design.name);
                        if (n>NAME_LENGTH-2) n=NAME_LENGTH-2;
                        design.name[n++]=' ';
                        design.name[n++]='1'+index_in_list;
                        design.name[n]=0;
                        design.published=design.stars=0;
                        library_append();
                        begin_edit();
                    }
                    break;
                case 3: screen=SORT; break;
                case 4: screen=DELETE_CHECK; action_item=0; break;
            }
            break;
        case SORT:
            if (h) {
                UBYTE prev=index_in_list;
                scroll_index(&index_in_list,h,count()-1);
                if (prev!=index_in_list) library_move(h);
            } else if (INPUT_A_PRESSED) screen=ACTIONS;
            break;
        case DELETE_CHECK:
            scroll_index(&action_item,v,1);
            if (INPUT_A_PRESSED) {
                if (action_item) { library_remove(); screen=LIBRARY; select_entry(); }
                else screen=ACTIONS;
                action_item=0;
            }
            break;
        case DESK:
            scroll_index(&desk_item,v,PUBLISH);
            if (INPUT_A_PRESSED) switch (desk_item) {
                case EDIT_PLAN: screen=PLAN; break;
                case EDIT_RECIPES: screen=RECIPES; break;
                case EDIT_ORDERS: screen=ORDERS; break;
                case EDIT_TIME: screen=TIMING; break;
                case EDIT_NAME: enter_name(); break;
                case TEST: result=launch(DESIGN_TEST); break;
                case PUBLISH:
                    problem=design.published ? DESIGN_OK : design_validate();
                    if (problem) screen=PROBLEM;
                    else { design.published=!design.published; library_save(); screen=LIBRARY; select_entry(); }
                    break;
            }
            break;
        case PLAN:
            if (INPUT_START_PRESSED) result=launch(DESIGN_TEST);
            else if (INPUT_SELECT_PRESSED) screen=PALETTE;
            else {
                UBYTE previous=cursor;
                if (h && (UBYTE)(cursor%10+h)<10) cursor+=h;
                else if (v && (UBYTE)(cursor+v*10)<CELL_COUNT) cursor+=v*10;
                else if (INPUT_A_PRESSED) { place(); plan_bar(); }
                draw_plan_cell(previous);
                cursor_mark();
                if (previous!=cursor) show_hovered_tool();
                return EDITING;
            }
            break;
        case PALETTE:
            scroll_index(&tool,v,sizeof(tools)-2);
            if (h) {
                INT16 target=(INT16)tool+h*8;
                tool=target<0 ? 0 : target>=(INT16)sizeof(tools)-1 ? sizeof(tools)-2 : target;
            }
            if (INPUT_A_PRESSED) screen=PLAN;
            if (INPUT_START_PRESSED) screen=APPEARANCE;
            if (INPUT_SELECT_PRESSED) { undo(); screen=PLAN; }
            break;
        case APPEARANCE: {
            scroll_index(&style_row,v,4);
            static UBYTE * const values[] = {&design.cabinet, &design.wall, &design.floor, &wall_brush, &floor_brush};
            if (h) {
                scroll_index(values[style_row],h,style_row == 1 ? 4 : style_row == 3 ? 2 : 3);
                if (style_row < 3) library_save();
            }
            if (INPUT_A_PRESSED) screen=PALETTE;
            break;
        }
        case RECIPES:
            scroll_index(&recipe,v,DISH_COUNT-1);
            if (INPUT_SELECT_PRESSED) screen=REQUIREMENTS;
            if (INPUT_A_PRESSED) {
                for (UBYTE i=0; i<design.level.count; i++)
                    if (design.level.orders[i]==dish_at(recipe)) notice=TXT_EDITOR_REMOVE_TICKETS;
                if (!notice) { design.recipes ^= 1u<<recipe; changed(); library_save(); }
            }
            break;
        case REQUIREMENTS: if (INPUT_SELECT_PRESSED || INPUT_A_PRESSED) screen=RECIPES; break;
        case ORDERS: change_ticket(v,h); break;
        case PICK_DISH:
            if (v) {
                UBYTE i=dish_pick+v;
                while (i<DISH_COUNT && !(design.recipes & (1u<<i))) i+=v;
                if (i<DISH_COUNT) dish_pick=i;
            } else if (INPUT_A_PRESSED) {
                UBYTE dish=dish_at(dish_pick);
                if (ticket==design.level.count || design.level.orders[ticket]!=dish) {
                    if (ticket==design.level.count) design.level.count++;
                    design.level.orders[ticket]=dish;
                    changed();
                    library_save();
                }
                screen=ORDERS;
            }
            break;
        case TIMING: scroll_index(&timing,v,2); if (h) adjust_time(h); break;
        case NAME:
            scroll_index(&name_pos,h,NAME_LENGTH-1);
            if (v) {
                UBYTE i=0;
                while (alphabet[i]!=typed[name_pos]) i++;
                i=(i+(v>0 ? 1 : sizeof(alphabet)-2))%(sizeof(alphabet)-1);
                typed[name_pos]=alphabet[i];
            } else if (INPUT_A_PRESSED) {
                UBYTE n=NAME_LENGTH;
                while (n && typed[n-1]==' ') n--;
                if (!n) notice=TXT_EDITOR_ENTER_NAME;
                else { typed[n]=0; strcpy(design.name,typed); library_save(); screen=DESK; }
            }
            break;
        case PROBLEM:
            if (INPUT_A_PRESSED) {
                if (problem==NO_ORDERS) { screen=ORDERS; ticket=0; }
                else {
                    screen=PLAN;
                    tool=tool_index(issue_tool);
                    if (issue_cell!=NO_CELL) cursor=issue_cell;
                }
            }
            break;
    }
    if (result==EDITING) {
        if (previous_screen==PLAN && screen!=PLAN) worktop_close_plan();
        workshop_draw();
    }
    return result;
}
