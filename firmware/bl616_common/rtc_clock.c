#include "rtc_clock.h"

#include "bl616_hbn.h"
#include "hardware/hbn_reg.h"

uint64_t rtc_clock_ticks(void)
{
    uint32_t lo, hi;
    HBN_Get_RTC_Timer_Val(&lo, &hi);
    return ((uint64_t)(hi & 0xff) << 32) | lo;
}

uint32_t rtc_clock_s(void)
{
    return (uint32_t)(rtc_clock_ticks() / RTC_HZ);
}
