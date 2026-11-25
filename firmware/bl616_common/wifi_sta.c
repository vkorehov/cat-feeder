/*
 * The BL616's own Wi-Fi station (wifi_sta.h): Wi-Fi
 * starts at boot in its own task, as the SDK's examples do (examples/wifi/sta, examples/pmu/wl_ble_lp); in the setup
 * firmware the BLE start runs during its 500 ms pause (setup_boot.c), the proven order. Nobody else
 * owns the radio. Rules: skill bl616-wifi-firmware (never block in the Wi-Fi event callback).
 */
#include "wifi_sta.h"

#include "FreeRTOS.h"
#include "task.h"

#include <lwip/tcpip.h>

#include "async_event.h"
#include "fhost_api.h"
#include "wifi_mgmr.h"
#include "wifi_mgmr_ext.h"

#define IDLE_MS 10000                       /* a supplicant scan cycle (~8 s) and its scan */

static void (*volatile local_ev)(int code);
static volatile bool mgmr_ready;

/* the Wi-Fi manager's callback: never blocks */
static void wifi_event(async_input_event_t ev, void *priv)
{
    void (*check)(int) = local_ev;
    int code = (int)ev->code;

    (void)priv;
    if (code == CODE_WIFI_ON_INIT_DONE) {
        if (wifi_mgmr_task_start() != 0)
            vAssertCalled();
        return;
    }
    if (code == CODE_WIFI_ON_MGMR_DONE)
        mgmr_ready = true;
    if (check)
        check(code);
}

/* the SDK examples' wifi_start_firmware_task(); the rest follows from wifi_event() */
static void wifi_start_task(void *arg)
{
    (void)arg;
    wifi_task_create();
    vTaskDelay(pdMS_TO_TICKS(500));
    if (fhost_init() != 0)
        vAssertCalled();
    vTaskDelete(NULL);
}

void wifi_sta_start(void)
{
    tcpip_init(NULL, NULL);
    if (async_register_event_filter(EV_WIFI, wifi_event, NULL) != 0 ||
        xTaskCreate(wifi_start_task, "wifi init", 1024, NULL, 27, NULL) != pdPASS)
        vAssertCalled();
}

/* a connect into a busy station never returns, so leave until the supplicant is idle */
bool wifi_sta_leave(void)
{
    (void)wifi_mgmr_sta_autoconnect_disable();
    for (int ms = 0; ms < IDLE_MS; ms += 20) {
        if (ms % 1000 == 0)
            (void)wifi_sta_disconnect();
        vTaskDelay(pdMS_TO_TICKS(20));
        if (wifi_mgmr_sta_state_get_ext() <= 2)
            return true;
    }
    return false;
}

void wifi_sta_local_begin(void (*ev)(int code))
{
    local_ev = ev;
    if (mgmr_ready)
        ev(CODE_WIFI_ON_MGMR_DONE);  /* else ev gets it from wifi_event() */
}

void wifi_sta_local_end(void)
{
    local_ev = NULL;
}
