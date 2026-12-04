/*
 * The feeder's BL616 setup firmware, slot 1 (SOFTWARE.md). It sleeps in PDS
 * and advertises BLE every 2 s, so the app can always reach the board; a phone sets the Wi-Fi (ble_pairing.c,
 * provision.c, wifi_check.c). With a network stored it checks in (switch_to_main.c): at every start, after new
 * credentials, on a USB plug and again later while it stays (held after a `cable` start while the phone sets it up
 * anew); an offer in the answer is downloaded into slot 0 (ota.c),
 * then, with a main firmware recorded and intact, the switch to it (slot.c).
 */
#include "blecore.h"
#include "FreeRTOS.h"
#include "task.h"

#include "board.h"
#include "bl616_glb.h"
#include "bl616_hbn.h"

#include "ble_pairing.h"
#include "board_pins.h"
#include "crash_rec.h"
#include "metrics.h"
#include "setup_boot.h"
#include "setup_sleep.h"
#include "switch_to_main.h"
#include "wdg_guard.h"

/* static memory for the idle task (configSUPPORT_STATIC_ALLOCATION) */
void vApplicationGetIdleTaskMemory(StaticTask_t **tcb, StackType_t **stack, uint32_t *size)
{
    static StaticTask_t idle_tcb;
    static StackType_t idle_stack[1024];

    *tcb = &idle_tcb;
    *stack = idle_stack;
    *size = 1024;
}

void ble_credentials_stored(void)
{
    switch_to_main_after_credentials();
}

void setup_usb_plugged(void)
{
    ble_pairing_adv_interval(SETUP_ADV_FAST_MS);   /* awake from now on: the phone connects sooner */
    switch_to_main_on_usb();
}

static void boot_task(void *arg)
{
    (void)arg;
    setup_boot();
    /* with a network stored the check-in task runs and decides on the sleep itself (switch_to_main.c); without one the
     * sleep starts here, the BLE-idle veto holding it until advertising runs (setup_sleep.c) */
    if (!switch_to_main_start())
        setup_sleep_begin(false);
    vTaskDelete(NULL);
}

int main(void)
{
    board_pins_park();              /* the motor, vibrator, emitters, piezo and LED off before anything else */
    /* HBN RAM rule: retention/sleep mode off before the first HBN RAM access */
    BL_WR_REG(HBN_BASE, HBN_SRAM, BL_RD_REG(HBN_BASE, HBN_SRAM) & ~(HBN_RETRAM_RET_MSK | HBN_RETRAM_SLP_MSK));
    metrics_boot();                 /* boots and the reset cause before the PDS reset below (metrics.h) */
    /* the PDS block reset the BLE controller's own init would do (ble_pairing.c keeps that hook empty: done there it
     * took the running USB device with it): here, before board_init() brings USB up, it clears a BLE core left asleep
     * by the run before (a reset during the battery sleep), which no other reset but EN clears */
    blecore_dump(BLECORE_BOOT);     /* the PDS registers the run before left (a wedge's 3459fbb0/03303003/00000300) */
    GLB_AHB_MCU_Software_Reset(GLB_AHB_MCU_SW_PDS);
    board_init();                   /* also the USB console and its shell (defconfig) */
    crash_rec_report();
    (void)wdg_guard_start();
    if (xTaskCreate(boot_task, "boot", 1024, NULL, 10, NULL) != pdPASS)
        vAssertCalled();
    vTaskStartScheduler();
    while (1) {
    }
}
