/*
 * The chamber's fill level (DESIGN.md 11, tests/test011): four IR beams across the chamber, the emitters D2 D3 D5 D6
 * switched together by Q5 from LEVEL_ON (IO28, on only for a read), the phototransistors Q1-Q4 on ADC pins, a beam free
 * (light) reads low, blocked reads high. LEVEL0 is the lowest beam (20 % of a serving), LEVEL1 40 %, LEVEL2 60 %, LEVEL3
 * the highest (80 %): found on the V1 hardware, the beams covered in the chamber's filling order (user, 2026-11-25,
 * tests/test010 HISTORY; the documents said the reverse until then). Console `level` (one read, ambient and lit per beam) and `level raw [n]` (n reads, a second
 * apart).
 */
#ifndef FEEDER_LEVEL_H
#define FEEDER_LEVEL_H

#include <stdbool.h>
#include <stdint.h>

#define LEVEL_BEAMS 4

/* placeholder until tests/test011: midway between the bench's 40 mV lit and 2.3 V dark (THT pair, 4.7 k) */
#define LEVEL_THRESHOLD_MV 1200

struct level {
    int lit_mv[LEVEL_BEAMS];        /* LEVEL0..3 with the emitters on */
    uint8_t blocked;                /* bit n: beam LEVELn blocked (lit reading above LEVEL_THRESHOLD_MV) */
};

/* the emitters left on between reads (the feeding cycle's fill and empty), or off (parked) */
void level_emitters(bool on);
/* one read with the emitters on (switched on and off around it unless level_emitters(true) holds them) */
void level_read(struct level *l);
/* one beam, fast (~7 ms), with the emitters held on by level_emitters(true): the fill's stop (feed.c), polled while the
 * upper disc opens so that it closes as soon as the beam is blocked */
bool level_beam_blocked(int beam);

#endif
