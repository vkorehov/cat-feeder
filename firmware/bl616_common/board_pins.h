/*
 * Cat feeder BL616 (Ai-M62-CBS, U11) pin map: SOFTWARE.md "Pins", checked against the V1 schematic (WIFI.SchDoc U11,
 * 2026-11-25; V2 has the same nets).
 *
 * Every output is parked safe by board_pins_park() as the first thing in both firmwares' main(), before board_init():
 * the motor boost and driver off, the stepper inputs low (coast), the vibration motor, the fill-level emitters, the
 * piezo and the red LED off. Nothing else in these two firmwares drives them: the feeding firmware (to come) owns them.
 */
#ifndef FEEDER_BOARD_PINS_H
#define FEEDER_BOARD_PINS_H

#include "bflb_gpio.h"

/* outputs, parked low */
#define PIN_AIN1        GPIO_PIN_0   /* U11.13 IO00 -> DRV8833 AIN1 (stepper coil A) */
#define PIN_AIN2        GPIO_PIN_1   /* U11.6  IO01 -> DRV8833 AIN2 */
#define PIN_BIN1        GPIO_PIN_10  /* U11.14 IO10 -> DRV8833 BIN1 (coil B) */
#define PIN_BIN2        GPIO_PIN_15  /* U11.19 IO15 -> DRV8833 BIN2 */
#define PIN_RED_LED     GPIO_PIN_21  /* U11.37 IO21 -> R26 100 R -> D10 anode, cathode to GND: HIGH = on (blinking: out of granules; faults: DESIGN.md 9.2) */
#define PIN_BUZZ        GPIO_PIN_22  /* U11.38 IO22 -> piezo SMD9018 pin 1, pin 2 to GND */
#define PIN_LEVEL_ON    GPIO_PIN_28  /* U11.41 IO28: fill-level IR emitters, HIGH = on */
#define PIN_VMOT_EN     GPIO_PIN_29  /* U11.42 IO29, 100 k to GND: MT3608 boost + DRV8833 nSLEEP, HIGH = motor power */
#define PIN_VIBRATOR_ON GPIO_PIN_30  /* U11.43 IO30: vibration motor, HIGH = on */

/* inputs */
#define PIN_USB_PGOOD   GPIO_PIN_3   /* U11.7 IO03: BQ24072 PGOOD (open drain, pull-up to 3V3_SLEEP), LOW = USB power;
                                      * the setup firmware's PDS wake (setup_sleep.c) */
#define PIN_HALL_IN     GPIO_PIN_11  /* U11.15 IO11: DRV5032 Hall sensor */
#define PIN_BAT_SENSE   GPIO_PIN_12  /* U11.16 IO12: battery divider, ADC */
#define PIN_LEVEL0      GPIO_PIN_27  /* U11.39 IO27: fill-level phototransistors, ADC */
#define PIN_LEVEL1      GPIO_PIN_20  /* U11.40 IO20 */
#define PIN_LEVEL2      GPIO_PIN_14  /* U11.18 IO14 */
#define PIN_LEVEL3      GPIO_PIN_13  /* U11.17 IO13 */

/* IO16/IO17: the 32.768 kHz crystal. USB DP/DM (U11.27/28): USB-C 1 and PR1.1/PR1.2. IO2 (U11.45): AI_BOOT, PR1.4. */

/* every output above low; first thing in main(), before board_init() */
void board_pins_park(void);

#endif
