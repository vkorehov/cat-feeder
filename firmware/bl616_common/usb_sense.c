#include "usb_sense.h"

#include <stdio.h>

#include "shell.h"

#include "metrics.h"

static unsigned plugs, unplugs;
static const char *wake = "boot";

void usb_sense_edge(bool plugged)
{
    if (plugged)
        plugs++;
    else
        unplugs++;
    printf("usb: %s\r\n", plugged ? "plugged" : "unplugged");
}

void usb_sense_wake(const char *what)
{
    wake = what;
}

static void cmd_usb(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    printf("usb: %s, wake %s, edges %u (plugged %u, unplugged %u)\r\n", metrics_usb_power() ? "power" : "no power",
           wake, plugs + unplugs, plugs, unplugs);
}
SHELL_CMD_EXPORT_ALIAS(cmd_usb, usb, USB power on PGOOD: state and this boot s wake and edges);
