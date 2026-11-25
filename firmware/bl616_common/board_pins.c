#include "board_pins.h"

#include <stdio.h>

#include "bflb_core.h"
#include "bflb_irq.h"
#include "bflb_mtimer.h"
#include "bl616_glb.h"
#include "shell.h"

/* Driven low, not left floating: from reset the pads are inputs. On the board VMOT_EN (R25) and VIBRATOR_ON (R18) have
 * a 100 k pull-down, LEVEL_ON one only on the emitter board (R15 at Q5, through J2 -> J4); AIN1/AIN2/BIN1/BIN2, BUZZ
 * and RED_LED have none (V1 schematic, 2026-11-25, tests/test003): a floating DRV8833 input or emitter gate could
 * switch on. bflb_gpio_init() writes the pad's whole GLB config word
 * (BL616: output value 0, set/clear mode) and needs no clock or driver set-up, so this runs before board_init(); the
 * reset after it only states the level. */
void board_pins_park(void)
{
    static const uint8_t out[] = { PIN_VMOT_EN, PIN_AIN1, PIN_AIN2, PIN_BIN1, PIN_BIN2, PIN_VIBRATOR_ON,
                                   PIN_LEVEL_ON, PIN_BUZZ, PIN_RED_LED };
    struct bflb_device_s *gpio = bflb_device_get_by_name("gpio");

    for (unsigned i = 0; i < sizeof(out); i++) {
        bflb_gpio_init(gpio, out[i], GPIO_OUTPUT | GPIO_FLOAT | GPIO_SMT_EN | GPIO_DRV_0);
        bflb_gpio_reset(gpio, out[i]);
    }
    /* HALL_IN as a plain input in both firmwares: at its reset default (function 15, not GPIO) the setup firmware's
     * `pins` read it low with no magnet near (tests/test003 HISTORY 2026-11-25); U2 drives it push-pull, no pull */
    bflb_gpio_init(gpio, PIN_HALL_IN, GPIO_INPUT | GPIO_FLOAT | GPIO_SMT_EN | GPIO_DRV_0);
}

/* `pins` (tests/test003): every GPIO's live configuration straight from GLB_GPIO_CFGn (GLB_BASE + 0x8C4 + 4 n): what
 * the firmware really set, not what the code meant to set, and the pad's own level. One parseable line per pin, the
 * net's name for the pins this board uses, ending with `pins: 35`. */
static const char *pin_func_name(unsigned f)
{
    switch (f) {
    case 0: return "SDH";
    case 5: return "I2C0";
    case 7: return "UART";
    case 10: return "ANALOG";
    case 11: return "GPIO";
    case 12: return "SDU";
    case 26: return "JTAG";
    default: return "other";
    }
}

static const char *pin_net(unsigned pin)
{
    switch (pin) {
    case PIN_AIN1: return "AIN1";
    case PIN_AIN2: return "AIN2";
    case 2: return "AI_BOOT";
    case PIN_USB_PGOOD: return "PGOOD";
    case PIN_BIN1: return "BIN1";
    case PIN_HALL_IN: return "HALL_IN";
    case PIN_BAT_SENSE: return "BAT_SENSE";
    case PIN_LEVEL3: return "LEVEL3";
    case PIN_LEVEL2: return "LEVEL2";
    case PIN_BIN2: return "BIN2";
    case 16: return "XTAL32K_IN";
    case 17: return "XTAL32K_OUT";
    case PIN_LEVEL1: return "LEVEL1";
    case PIN_RED_LED: return "RED_LED";
    case PIN_BUZZ: return "BUZZ";
    case PIN_LEVEL0: return "LEVEL0";
    case PIN_LEVEL_ON: return "LEVEL_ON";
    case PIN_VMOT_EN: return "VMOT_EN";
    case PIN_VIBRATOR_ON: return "VIBRATOR_ON";
    default: return "-";
    }
}

static void cmd_pins(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    /* the SDK drives outputs in set/clear mode, where the config word does not show the output: the pad itself is
     * read (GLB_GPIO_CFG128/129), for a pin without its input buffer with the buffer on for the one read */
    uint64_t in = getreg32(GLB_BASE + 0xAC4) | ((uint64_t)getreg32(GLB_BASE + 0xAC8) << 32);
    for (unsigned pin = 0; pin <= 34; pin++) {
        uint32_t c = getreg32(GLB_BASE + 0x8C4 + pin * 4);
        unsigned f = (c >> 8) & 0x1f;
        unsigned pad = (unsigned)((in >> pin) & 1);
        bool read = true;
        if (f == 10 || pin == 16 || pin == 17) {
            read = false;                           /* analog pads and the crystal: the input buffer stays off */
        } else if (!(c & 1)) {
            uintptr_t flag = bflb_irq_save();
            putreg32(c | 1, GLB_BASE + 0x8C4 + pin * 4);
            bflb_mtimer_delay_us(2);
            pad = (getreg32(GLB_BASE + (pin < 32 ? 0xAC4 : 0xAC8)) >> (pin & 31)) & 1;
            putreg32(c, GLB_BASE + 0x8C4 + pin * 4);
            bflb_irq_restore(flag);
        }
        printf("pin %02u %-11s raw %08lx func %-6s ie %lu oe %lu pu %lu pd %lu drv %lu smt %lu pad %c\r\n", pin,
               pin_net(pin), (unsigned long)c, pin_func_name(f), (unsigned long)(c & 1), (unsigned long)((c >> 6) & 1),
               (unsigned long)((c >> 4) & 1), (unsigned long)((c >> 5) & 1), (unsigned long)((c >> 2) & 3),
               (unsigned long)((c >> 1) & 1), read ? (char)('0' + pad) : '-');
    }
    printf("pins: 35\r\n");
}
SHELL_CMD_EXPORT_ALIAS(cmd_pins, pins, every GPIO configuration and pad level);
