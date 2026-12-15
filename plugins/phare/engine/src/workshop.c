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
#include "plan_labels.h"
static const char * const dish_names[] = DISH_NAMES;
static const char * const templates[] = TEMPLATE_NAMES;
#define TEMPLATE_COUNT (sizeof(templates)/sizeof(*templates))
static const char * const styles[] = STYLE_NAMES;
static const char * const wall_details[] = WALL_DETAILS;
static const char * const floor_details[] = FLOOR_DETAILS;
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

static void arrow(UBYTE x, UBYTE y) { stamp(9,22,x,y,1,1); }
static void choice(UBYTE y, const char *label, UBYTE selected) {
    menu_line(2,y,label,selected ? PAPRIKA_INK : PAPER_INK);
    if (selected) arrow(1,y);
}
static void duration(UBYTE x, UBYTE y, UBYTE value) {
    char t[] = "0:00";
    t[0] += value / 60;
    t[2] += value % 60 / 10;
    t[3] += value % 10;
    menu_line(x,y,t,PAPER_INK);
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

static void counter(UBYTE row, const char *pattern, UBYTE n, UBYTE total) {
    char text[21];
    menu_format(text,pattern,n,total);
    center(row,text);
}

static void library_card(void) {
    UBYTE used = count();
    if (campaign_view) {
        center(CARD_HEADER,TXT_RESTAURANT_MINE);
        campaign_design_card(CLOCHE,index_in_list,used,TRUE);
        return;
    }
    UBYTE is_new = new_entry();
    center(CARD_HEADER,TXT_MENU_EDITOR);
    campaign_design_card(is_new ? BOOK : design.published ? STOVE : KITCHEN_PLAN,
                         index_in_list,used+(used<WORKSHOP_SLOTS),!is_new);
    if (is_new) center(CARD_CAPTION,TXT_EDITOR_NEW);
    else center(CARD_HEADER+1,design.published ? TXT_EDITOR_PUBLISHED : TXT_EDITOR_DRAFT);
    if (is_new || used == WORKSHOP_SLOTS)
        counter(is_new ? CARD_FOOTER : CARD_HEADER+2,TXT_EDITOR_SLOTS,used,0);
}

static void cursor_mark(void) {
    kitchen_blit(9,22,(cursor%10)*2,(cursor/10)*2+1,1,1);
}

static UBYTE brush_detail(char tile) {
    if (tile == '#') return wall_brush;
    if (tile == '.') return floor_brush;
    if (tile == '@' && (design.cells[cursor] == '.' || design.cells[cursor] == '@'))
        return terrain_detail(cursor);
    return 0;
}

static UBYTE unique_tool(char tile) {
    const char *unique = UNIQUE_TOOLS;
    while (*unique && *unique != tile) unique++;
    return *unique != 0;
}

// Show the actual cell and the result of painting it, without modifying the
// map. Moving a unique fixture can remove a neighbouring cabinet or drawer.
static void previews(void) {
    char brush = tools[tool], cell = design.cells[cursor];
    UBYTE mask = kitchen_neighbors(cursor);
    plan_preview(CELL_PREVIEW_X,cell,terrain_detail(cursor),mask);
    if (unique_tool(brush)) {
        if ((mask & 2) && design.cells[cursor+1] == brush) mask &= ~2u;
        if ((mask & 4) && design.cells[cursor+10] == brush) mask &= ~4u;
        if ((mask & 8) && design.cells[cursor-1] == brush) mask &= ~8u;
    }
    plan_preview(TOOL_PREVIEW_X,brush,brush_detail(brush),mask);
}

static void order_list(void) {
    center(CARD_HEADER,TXT_EDITOR_ORDERS);
    menu_picture(CLOCHE,2);
    for (UBYTE i=0; i<design.level.count; i++) {
        char n[] = "1";
        n[0] += i;
        menu_line(2,7+i,n,PAPER_INK);
        menu_line(4,7+i,dish_names[recipe_of(design.level.orders[i])],i==ticket ? PAPRIKA_INK : PAPER_INK);
        if (i==ticket) arrow(1,7+i);
    }
    if (design.level.count<8) choice(8+design.level.count,TXT_EDITOR_ADD_TICKET,ticket==design.level.count);
}

static void draw_ticket_picker(void) {
    center(CARD_HEADER,TXT_EDITOR_PICK_DISH);
    UBYTE row = 4;
    for (UBYTE i=0; i<DISH_COUNT; i++) {
        if (!(design.recipes & (1u<<i))) continue;
        choice(row,dish_names[i],dish_pick==i);
        row += 2;
    }
}

static void sort_card(void) {
    counter(CARD_CAPTION,TXT_EDITOR_POSITION,index_in_list+1,count());
    center(CARD_HEADER,TXT_ACTION_REORDER);
    campaign_design_card(KITCHEN_PLAN,index_in_list,count(),FALSE);
}

void workshop_draw(void) BANKED {
    if (screen != PLAN) {
        worktop_close_plan();
        stamp(0,0,0,0,20,18);
    }
    switch (screen) {
        case LIBRARY: library_card(); break;
        case ACTIONS:
            center(CARD_HEADER,design.name);
            menu_picture(design.published ? STOVE : KITCHEN_PLAN,2);
            for (UBYTE i=0; i<5; i++) choice(7+i*2,actions[i],action_item==i);
            break;
        case TEMPLATE: {
            static const UBYTE icons[] = {KITCHEN_PLAN,LIGHTHOUSE,BURGER_SIGN,TRUCK_SIGN};
            center(CARD_HEADER,TXT_EDITOR_TEMPLATE);
            menu_picture(icons[template_id],3);
            for (UBYTE i=0; i<TEMPLATE_COUNT; i++) choice(9+i*2,templates[i],template_id==i);
            break;
        }
        case DESK:
            center(CARD_HEADER,design.name);
            center(CARD_HEADER+1,design.published ? TXT_EDITOR_PUBLISHED : TXT_EDITOR_DRAFT);
            for (UBYTE i=0; i<=PUBLISH; i++)
                choice(4+2*i,i==PUBLISH && design.published ? TXT_EDITOR_UNPUBLISH : desk_items[i],i==desk_item);
            break;
        case PLAN:
            worktop_open_plan();
            for (UBYTE i=0; i<CELL_COUNT; i++) {
                if (design.cells[i] == '.' && !terrain_detail(i)) i = draw_floor_run(i);
                else draw_plan_cell(i);
            }
            cursor_mark();
            plan_label(TOOL_PREVIEW_X,tool);
            plan_label(CELL_PREVIEW_X,tool_index(design.cells[cursor]));
            previews();
            kitchen_drawer_display(DRAWERS_PLAN);
            break;
        case PALETTE: {
            center(CARD_HEADER,TXT_EDITOR_PALETTE);
            UBYTE start = tool & 0xF8u;
            for (UBYTE row=0; row<8; row++)
                choice(4+row+(row>=4),tool_names[start+row],tool==start+row);
            char page[] = "1 / 3";
            page[0] += start/8;
            center(CARD_FOOTER,page);
            if (start) stamp(8,22,5,CARD_FOOTER,1,1);
            if (start+8 < sizeof(tools)-1) arrow(13,CARD_FOOTER);
            break;
        }
        case APPEARANCE: {
            static const char * const labels[] = {TXT_STYLE_CABINET, TXT_TOOL_WALL, TXT_TOOL_FLOOR, TXT_STYLE_WALL_DETAIL, TXT_STYLE_FLOOR_DETAIL};
            const char *values[] = {styles[design.cabinet], design.wall ? styles[design.wall-1] : TXT_STYLE_PLAIN,
                                    styles[design.floor], wall_details[wall_brush], floor_details[floor_brush]};
            center(CARD_HEADER,TXT_STYLE_TITLE);
            for (UBYTE i = 0; i < 5; i++) {
                choice(3+i*3,labels[i],i==style_row);
                menu_line(4,4+i*3,values[i],SAGE_INK);
            }
            break;
        }
        case RECIPES:
            center(CARD_HEADER,TXT_MENU_RECIPES);
            for (UBYTE i=0; i<DISH_COUNT; i++) {
                choice(4+i*2,dish_names[i],recipe==i);
                if (design.recipes & (1u<<i)) stamp(5,28,18,4+i*2,1,1);
            }
            break;
        case REQUIREMENTS:
            center(CARD_HEADER,dish_names[recipe]);
            menu_line(1,3,TXT_EDITOR_STATION,PAPER_INK);
            menu_line(16,3,TXT_EDITOR_PLACED,PAPER_INK);
            for (UBYTE i=0; required_tool(recipe,i); i++) {
                char code = required_tool(recipe,i);
                UBYTE present = design_find(code)!=NO_CELL;
                menu_line(1,5+2*i,tool_names[tool_index(code)],PAPER_INK);
                menu_line(16,5+2*i,present ? TXT_ANSWER_YES : TXT_ANSWER_NO,present ? SAGE_INK : PAPRIKA_INK);
            }
            break;
        case ORDERS: order_list(); break;
        case PICK_DISH: draw_ticket_picker(); break;
        case TIMING:
            center(CARD_HEADER,TXT_EDITOR_TIMING);
            menu_picture(GEAR,3);
            for (UBYTE i=0; i<3; i++) choice(8+i*2,time_labels[i],timing==i);
            duration(14,8,design.level.seconds);
            duration(14,10,design.level.three_stars);
            duration(14,12,design.level.two_stars);
            if (test_time) { menu_line(1,CARD_FOOTER,TXT_EDITOR_LAST_TEST,SAGE_INK); duration(14,CARD_FOOTER,test_time); }
            break;
        case NAME:
            center(CARD_HEADER,TXT_EDITOR_KITCHEN_NAME);
            menu_picture(KITCHEN_PLAN,CARD_ICON);
            menu_line(4,10,typed,PAPER_INK);
            menu_line(4+name_pos,11,"-",PAPRIKA_INK);
            break;
        case SORT: sort_card(); break;
        case DELETE_CHECK:
            center(CARD_HEADER,TXT_EDITOR_DELETE_KITCHEN);
            campaign_design_card(TRASH,0,1,FALSE);
            choice(13,TXT_ACTION_CANCEL,!action_item);
            choice(15,TXT_ACTION_DELETE,action_item);
            break;
        case PROBLEM:
            center(CARD_HEADER,TXT_EDITOR_INCOMPLETE);
            menu_picture(problem==NO_ORDERS ? CLOCHE : KITCHEN_PLAN,CARD_ICON);
            if (problem==NO_ORDERS) center(CARD_LABEL,TXT_EDITOR_NO_ORDERS);
            else {
                center(CARD_LABEL,tool_names[tool_index(issue_tool)]);
                center(CARD_CAPTION,problem==NEED_TOOL ? TXT_EDITOR_MISSING : TXT_EDITOR_BLOCKED);
            }
            break;
    }
    if (notice) center(16,notice);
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

static void set_terrain_detail(UBYTE cell, UBYTE detail) {
    UBYTE shift = (cell & 3)*2;
    UBYTE *byte = &design.details[cell >> 2];
    *byte = (*byte & ~(3u << shift)) | (detail << shift);
}

static UBYTE edit_cell(char tile, UBYTE detail) {
    if (design.cells[cursor]==tile && (tile == '@' || terrain_detail(cursor)==detail)) return FALSE;
    moved_from = NO_CELL;
    // Dispensers may repeat. Each appliance, shelf, pass and chef has its own state.
    if (unique_tool(tile)) {
        moved_from = design_find(tile);
        if (moved_from!=NO_CELL) {
            moved_tile = tile;
            design.cells[moved_from] = '.';
        }
    }
    undo_cell = cursor;
    old_tile = design.cells[cursor];
    old_detail = terrain_detail(cursor);
    set_terrain_detail(cursor,detail);
    undo_published = design.published;
    undo_stars = design.stars;
    design.cells[cursor] = tile;
    if (old_tile != tile) changed();
    return TRUE;
}

static void place(void) {
    char tile = tools[tool];
    if (!edit_cell(tile, brush_detail(tile))) return;
    if (moved_from != NO_CELL) {
        draw_plan_cell(moved_from);
        redraw_neighbors(moved_from);
    }
    redraw_neighbors(cursor);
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
        UBYTE source = ticket;
        ticket = dest;
        if (l->orders[source] == l->orders[dest]) return;
        UBYTE other = l->orders[dest];
        l->orders[dest] = l->orders[source];
        l->orders[source] = other;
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

static void pick_ticket(INT8 v) {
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
}

UBYTE workshop_tick(void) BANKED {
    if (screen==LIBRARY && campaign_view && recipe_book_input()) return EDITING;
    INT8 v = INPUT_DOWN_PRESSED ? 1 : INPUT_UP_PRESSED ? -1 : 0;
    INT8 h = INPUT_RIGHT_PRESSED ? 1 : INPUT_LEFT_PRESSED ? -1 : 0;
    if (!v && !h && !INPUT_A_PRESSED && !INPUT_B_PRESSED && !INPUT_SELECT_PRESSED && !INPUT_START_PRESSED)
        return EDITING;
    UBYTE result = EDITING;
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
            scroll_index(&template_id,v,TEMPLATE_COUNT-1);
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
                char old = design.cells[cursor];
                if (h && (UBYTE)(cursor%10+h)<10) cursor+=h;
                else if (v && (UBYTE)(cursor+v*10)<CELL_COUNT) cursor+=v*10;
                else if (INPUT_A_PRESSED) place();
                else return EDITING;
                draw_plan_cell(previous);
                cursor_mark();
                if (old != design.cells[cursor]) plan_label(CELL_PREVIEW_X,tool_index(design.cells[cursor]));
                previews();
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
                scroll_index(values[style_row],h,style_row == 1 ? 4 : style_row == 3 ? sizeof(wall_details)/sizeof(*wall_details)-1 :
                             style_row == 4 ? sizeof(floor_details)/sizeof(*floor_details)-1 : 3);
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
        case PICK_DISH: pick_ticket(v); break;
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
    return result == EDITING ? REDRAW_WORKSHOP : result;
}
