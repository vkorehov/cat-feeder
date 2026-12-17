#pragma once

/* The two BL616 firmwares are the two images of boot2's FW partition (SOFTWARE.md "Flash layout"): slot 0 at 0x10000
 * (main, 0x200000 long), slot 1 at 0x210000 (setup). */

/* marks the other slot active and resets into it; returns only when the partition table write failed */
int slot_switch(void);
