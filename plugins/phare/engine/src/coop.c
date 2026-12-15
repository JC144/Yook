#pragma bank 255

#include "coop.h"
#include "story_data.h"
#include "input.h"
#include "kitchen_menu.h"
#include <string.h>

// Duplex stream at the standard cable speed. The timer leaves a full tick
// between host transfers for the external-clock peer to reload SB.
#define PACKET 12
#define RING 64
#define SYNC 0x59
#define PROTOCOL_VERSION 4u
enum kind { BEACON = PROTOCOL_VERSION << 4, JOIN, OFFER, HOST_PAD, GUEST_PAD, GOODBYE, DECLINE };
enum phase { SEEKING, OFFERED, PLAYING, REJECTED };
#define BLOCK_FRAMES 8
#define LOST_FRAMES 90

volatile UBYTE coop_wire_mode;
// Linked ROM tests exchange packets at the serial ring boundary.
volatile UBYTE coop_incoming[RING], coop_head, coop_tail;
volatile UBYTE coop_outgoing[2][PACKET], coop_published;
static volatile UBYTE sending, tx_pos, repeating;
static volatile UBYTE armed, spacing, drain;
static UBYTE saved_sio_ie;

static void release_wire(void) NONBANKED {
    SC_REG = 0;
    IF_REG &= ~SIO_IFLAG;
    IE_REG |= saved_sio_ie;
    coop_wire_mode = 0;
}

void coop_wire_tick(void) NONBANKED {
    if (drain && !--drain) { release_wire(); return; }
    if (armed) {
        if (SC_REG & 0x80) {
            // Some emulators leave an internal-clock transfer busy on unplug.
            if (coop_wire_mode != HOST || ++spacing < 16) return;
            SC_REG = 0;
        } else {
            UBYTE next = (coop_head + 1) & (RING - 1);
            if (next != coop_tail) { coop_incoming[coop_head] = SB_REG; coop_head = next; }
        }
        armed = spacing = 0;
        if (coop_wire_mode == HOST) return;
    }
    if (!tx_pos) {
        repeating = sending == coop_published;
        sending = coop_published;
    }
    SB_REG = coop_outgoing[sending][tx_pos];
    if (++tx_pos == PACKET) tx_pos = 0;
    SC_REG = coop_wire_mode == HOST ? 0x81 : 0x80;
    armed = 1;
}

UBYTE coop_role, coop_stage;
chef_input_t coop_inputs[2];
static UBYTE phase, rx[PACKET], used, left, stalled, ended;
static UWORD session, challenge, seq, nonce;
static chef_input_t local, previous, remote;
static UBYTE ready, pending_pressed, pending_directions;

static UWORD crc16(const UBYTE *p) {
    UWORD crc = 0xffff;
    for (UBYTE i = 0; i < PACKET - 2; i++) {
        crc ^= (UWORD)*p++ << 8;
        for (UBYTE b = 0; b < 8; b++)
            crc = (crc << 1) ^ ((crc & 0x8000) ? 0x1021 : 0);
    }
    return crc;
}

static void publish(UBYTE kind, UWORD number) {
    UBYTE p[PACKET] = {SYNC, kind, session, session >> 8, number, number >> 8,
                        local.held, local.pressed, previous.held, previous.pressed};
    // JOIN has four unused payload bytes. Check the campaign before offering
    // a stage, without changing the length of in-game input packets.
    if (kind == JOIN) {
        p[6] = (UBYTE)STORY_FINGERPRINT;
        p[7] = (UBYTE)(STORY_FINGERPRINT >> 8);
        p[8] = (UBYTE)(STORY_FINGERPRINT >> 16);
        p[9] = (UBYTE)(STORY_FINGERPRINT >> 24);
    } else if (kind == OFFER) p[6] = coop_stage;
    UWORD crc = crc16(p);
    p[10] = crc;
    p[11] = crc >> 8;
    // Finish the first copy. A newer block may interrupt a redundant repeat
    // at a byte boundary, so repeats do not add a packet-time of input delay.
    __critical {
        UBYTE next = sending ^ 1;
        memcpy((void *)coop_outgoing[next], p, PACKET);
        coop_published = next;
        if (repeating) tx_pos = 0;
    }
}

static void publish_pad(void) {
    publish(coop_role == HOST ? HOST_PAD : GUEST_PAD, seq);
}

void coop_stop(void) BANKED {
    __critical { if (coop_wire_mode) release_wire(); }
    coop_role = OFFLINE;
}

void coop_open(UBYTE role, UBYTE stage) BANKED {
    coop_stop();
    coop_role = role;
    coop_stage = stage;
    phase = SEEKING;
    // The guest's challenge binds the host's offer to this lobby visit.
    nonce += 1u + DIV_REG + ((UWORD)sys_time << 8);
    challenge = session = nonce;
    seq = used = ready = left = stalled = ended = 0;
    pending_pressed = pending_directions = 0;
    previous.held = previous.pressed = local.held = local.pressed = 0;
    coop_head = coop_tail = armed = spacing = drain = sending = tx_pos = repeating = 0;
    publish(role == GUEST ? JOIN : BEACON, 0);
    __critical {
        saved_sio_ie = IE_REG & SIO_IFLAG;
        IE_REG &= ~SIO_IFLAG;
        SC_REG = 0;
        IF_REG &= ~SIO_IFLAG;
        coop_wire_mode = role;
    }
}

static void receive(void) {
    UBYTE kind = rx[1];
    UWORD id = rx[2] | ((UWORD)rx[3] << 8);
    UWORD number = rx[4] | ((UWORD)rx[5] << 8);
    if (kind == GOODBYE && phase != SEEKING && id == session) {
        ended = TRUE;
        return;
    }
    if (phase == REJECTED) return;
    if (phase != PLAYING) {
        if (coop_role == HOST && kind == JOIN && (phase == SEEKING || id != challenge)) {
            challenge = id;
            if (rx[6] != (UBYTE)STORY_FINGERPRINT || rx[7] != (UBYTE)(STORY_FINGERPRINT >> 8) ||
                rx[8] != (UBYTE)(STORY_FINGERPRINT >> 16) || rx[9] != (UBYTE)(STORY_FINGERPRINT >> 24)) {
                phase = REJECTED;
                publish(DECLINE, challenge);
            } else {
                phase = OFFERED;
                publish(OFFER, challenge);
            }
        } else if (coop_role == GUEST && kind == DECLINE && number == challenge) {
            session = id;
            phase = REJECTED;
        } else if (coop_role == GUEST && kind == OFFER && number == challenge && rx[6] < STORY_LEVELS) {
            session = id;
            coop_stage = rx[6];
            phase = PLAYING;
            publish_pad();
        } else if (phase == OFFERED && kind == GUEST_PAD && id == session && number == 0) {
            phase = PLAYING;
            publish_pad();
        }
    }
    if (phase != PLAYING || id != session) return;
    if (kind != (coop_role == HOST ? GUEST_PAD : HOST_PAD)) return;
    // The next sequence implicitly acknowledges this one. Its redundant copy
    // recovers an asymmetric loss even after the sender has advanced.
    UBYTE offset;
    if (number == seq) offset = 6;
    else if (number == (UWORD)(seq + 1)) offset = 8;
    else return;
    remote.held = rx[offset];
    remote.pressed = rx[offset + 1];
    ready = TRUE;
}

static void poll(void) {
    while (coop_tail != coop_head) {
        UBYTE byte = coop_incoming[coop_tail];
        coop_tail = (coop_tail + 1) & (RING - 1);
        if (!used && byte != SYNC) continue;
        rx[used++] = byte;
        if (used != PACKET) continue;
        if (crc16(rx) == (rx[10] | ((UWORD)rx[11] << 8))) {
            receive();
            used = 0;
        } else {
            // Slide to the next candidate, including sync bytes in the failed
            // payload. An inserted/dropped byte cannot poison the next packet.
            UBYTE i = 1;
            while (i < PACKET && rx[i] != SYNC) i++;
            used -= i;
            memmove(rx, rx + i, used);
        }
    }
}

UBYTE coop_lobby(void) BANKED {
    poll();
    if (ended) { coop_leave(); return COOP_LEFT; }
    if (phase == REJECTED) return COOP_MISMATCH;
    return phase == PLAYING ? COOP_STEP : COOP_WAIT;
}

void coop_leave(void) BANKED {
    if (coop_role) {
        publish(GOODBYE, seq);
        drain = 240; // Keep sending across the scene change for a late peer.
        coop_role = OFFLINE;
    }
}

UBYTE coop_frame(void) BANKED {
    poll();
    if (ended || (stalled >= LOST_FRAMES && INPUT_B_PRESSED)) {
        if (stalled >= LOST_FRAMES) kitchen_link_wait(FALSE);
        coop_leave();
        return COOP_LEFT;
    }
    if (stalled < LOST_FRAMES) {
        pending_pressed |= joy_pressed;
        if (joy & INPUT_DPAD) pending_directions = recent_joy ? recent_joy : (joy & INPUT_DPAD);
    }
    if (!left) {
        if (!ready) {
            if (stalled < LOST_FRAMES && ++stalled == LOST_FRAMES) kitchen_link_wait(TRUE);
            return COOP_WAIT;
        }
        if (stalled == LOST_FRAMES) kitchen_link_wait(FALSE);
        stalled = ready = 0;
        UBYTE me = coop_role == GUEST;
        coop_inputs[me] = local;
        coop_inputs[me ^ 1] = remote;
        previous = local;
        local.held = (joy & ~INPUT_DPAD) | pending_directions;
        local.pressed = pending_pressed;
        pending_pressed = pending_directions = 0;
        seq++;
        publish_pad();
        left = BLOCK_FRAMES;
    } else {
        coop_inputs[0].pressed = coop_inputs[1].pressed = 0;
    }
    left--;
    return COOP_STEP;
}
