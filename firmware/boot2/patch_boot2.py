#!/usr/bin/env python3
"""The feeder's one change to the SDK's boot2 (Makefile): hal_boot2_uart_gpio_init() drives IO21 (the red LED D10,
high = on) low instead of making IO21/IO22 UART0's TX/RX; IO22 (the piezo) is left as the reset left it.
    patch_boot2.py <copy of port/bl616/bflb_port_boot2.c>
Stops when the function no longer reads as expected (an SDK update): the patch must be looked at again then."""
import sys

OLD = """void hal_boot2_uart_gpio_init(void)
{
    struct bflb_device_s *gpio;

    gpio = bflb_device_get_by_name(BFLB_NAME_GPIO);
    bflb_gpio_uart_init(gpio, GPIO_PIN_21, GPIO_UART_FUNC_UART0_TX);
    bflb_gpio_uart_init(gpio, GPIO_PIN_22, GPIO_UART_FUNC_UART0_RX);
}"""
NEW = """void hal_boot2_uart_gpio_init(void)
{
    struct bflb_device_s *gpio;

    /* cat feeder: IO21 is the red LED (high = on), IO22 the piezo; no UART download here (firmware/boot2) */
    gpio = bflb_device_get_by_name(BFLB_NAME_GPIO);
    bflb_gpio_init(gpio, GPIO_PIN_21, GPIO_OUTPUT | GPIO_FLOAT | GPIO_SMT_EN | GPIO_DRV_0);
    bflb_gpio_reset(gpio, GPIO_PIN_21);
}"""

path = sys.argv[1]
src = open(path).read()
if src.count(OLD) != 1:
    sys.exit(f"{path}: hal_boot2_uart_gpio_init() not as expected; check the patch against the SDK")
open(path, "w").write(src.replace(OLD, NEW))
print(f"patched {path}")
