        .include "global.s"
        .globl _music_play_isr, _SIO_update, _coop_wire_mode, _coop_wire_tick
        .globl _music_hurry, _music_play_isr_counter

        .area _HEADER_TIMER (ABS)
        .org 0x50
        ei
        jp .timer_ISR

        .area _HOME
; GB Studio 4.3's timer vector. Keep music and the normal GBVM serial driver
; running as usual, and service the duplex byte stream while a Link game owns it.
.timer_ISR::
        push af
        push hl
        push bc
        push de
        ; GB Studio advances hUGE every fourth interrupt. In the last ten
        ; seconds skip one idle count per beat subdivision (256/3 vs 256/4 Hz).
        ; Keep the hardware timer, the SFX player and the Link cadence intact.
        ld a, (_music_hurry)
        or a
        jr z, 3$
        ld hl, #_music_play_isr_counter
        ld a, (hl)
        and #3
        jr nz, 3$
        inc (hl)
3$:
        call _music_play_isr
        ld a, (_coop_wire_mode)
        or a
        jr z, 1$
        call _coop_wire_tick
        jr 2$
1$:     call _SIO_update
2$:     pop de
        pop bc
        pop hl
        WAIT_STAT
        pop af
        reti
