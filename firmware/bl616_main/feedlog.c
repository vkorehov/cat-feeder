#include "feedlog.h"

#include <stdio.h>
#include <string.h>

#include "easyflash.h"
#include "shell.h"

#define KEY   "feed_log"
#define MAGIC 0x31474c46u                    /* "FLG1" */

/* appended only (the number is what flash keeps): "short" 2026-12-04, the portion checked on the closed chamber; 9 was
 * "over" (fed more than the portion) until 2026-12-05, gone (user: "remove that over reporting": upright every normal
 * serving fills all four beams): an old record with it reads "ok"; 5 "battery" (not run for a low battery) is no longer
 * written since 2026-12-09 (the board never stops for its battery), kept for the numbering */
static const char *const names[] = { "started", "ok", "stall", "home", "empty", "battery", "nofood", "reset", "short",
                                     "ok" };
enum { R_STARTED, R_RESET = 7 };

static struct {
    uint32_t magic;
    struct feedlog_rec r[FEEDLOG_N];
} lg;
static bool loaded;

static void load(void)
{
    size_t n = 0;
    if (loaded)
        return;
    /* a log of an older record size (24 bytes before open_ms, 2026-12-04; 32 before jam_at, 2026-12-13): each
     * record's first bytes are the same, read them over (the numbers must go on: the server holds the highest it
     * got) */
    static struct { uint32_t magic; uint8_t r[FEEDLOG_N * 32]; } old;
    ef_get_env_blob(KEY, NULL, 0, &n);       /* the stored size only */
    size_t rec = n > sizeof(old.magic) ? (n - sizeof(old.magic)) / FEEDLOG_N : 0;
    if ((rec == 24 || rec == 32) && n == sizeof(old.magic) + FEEDLOG_N * rec &&
        ef_get_env_blob(KEY, &old, n, NULL) == n && old.magic == MAGIC) {
        memset(&lg, 0, sizeof(lg));
        lg.magic = MAGIC;
        for (int i = 0; i < FEEDLOG_N; i++)
            memcpy(&lg.r[i], old.r + (size_t)i * rec, rec);
        printf("feedlog: the log of the older size (%u B a record) read over\r\n", (unsigned)rec);
    } else if (ef_get_env_blob(KEY, &lg, sizeof(lg), &n) != sizeof(lg) || lg.magic != MAGIC) {
        memset(&lg, 0, sizeof(lg));
        lg.magic = MAGIC;
    }
    loaded = true;
}

static void store(void)
{
    if (ef_set_env_blob(KEY, &lg, sizeof(lg)) != EF_NO_ERR)
        printf("feedlog: NOT stored\r\n");   /* the feeding goes on; its report then lives in RAM only */
}

static struct feedlog_rec *newest(void)
{
    struct feedlog_rec *best = NULL;
    load();
    for (int i = 0; i < FEEDLOG_N; i++)
        if (lg.r[i].seq && (!best || lg.r[i].seq > best->seq))
            best = &lg.r[i];
    return best;
}

const char *feedlog_result(const struct feedlog_rec *r)
{
    return names[r->result < sizeof(names) / sizeof(names[0]) ? r->result : R_RESET];
}

void feedlog_boot(void)
{
    bool changed = false;
    load();
    for (int i = 0; i < FEEDLOG_N; i++)
        if (lg.r[i].seq && lg.r[i].result == R_STARTED) {
            lg.r[i].result = R_RESET;        /* cut by a reset, a crash or a power loss: a failed feeding, reported */
            changed = true;
            printf("feedlog: feeding %lu did not end (a reset in it): reported as reset\r\n", (unsigned long)lg.r[i].seq);
        }
    if (changed)
        store();
}

uint32_t feedlog_start(long order)
{
    struct feedlog_rec *n = newest(), *slot = &lg.r[0];
    uint32_t seq = n ? n->seq + 1 : 1;
    for (int i = 0; i < FEEDLOG_N; i++)      /* the oldest slot (an empty one first) */
        if (lg.r[i].seq < slot->seq)
            slot = &lg.r[i];
    *slot = (struct feedlog_rec){ .seq = seq, .order = (int32_t)order, .result = R_STARTED, .bat_min = -1 };
    store();
    return seq;
}

void feedlog_end(uint32_t seq, const char *result, const struct feed_result *r, uint32_t at)
{
    load();
    for (int i = 0; i < FEEDLOG_N; i++) {
        struct feedlog_rec *e = &lg.r[i];
        if (e->seq != seq)
            continue;
        e->result = R_RESET;
        for (unsigned k = 1; k < sizeof(names) / sizeof(names[0]); k++)
            if (!strcmp(names[k], result))
                e->result = (uint8_t)k;
        e->at = at;
        e->servings = (uint8_t)r->servings;
        e->steps = r->fill_steps < 0 ? -r->fill_steps : r->fill_steps;
        e->fill_before = r->fill_before;
        e->fill_after = r->fill_after;
        e->home_err = (int16_t)r->home_err;
        e->bat_min = (int16_t)r->bat_min;
        e->open_ms = r->open_ms;
        e->tries = (uint8_t)(r->tries > 255 ? 255 : r->tries);
        e->jam_at = (int16_t)r->jam_at;
        e->freed = 0;
        for (int k = 0; k < FEED_KINDS; k++) {
            e->retries[k] = r->retries[k];
            e->freed |= (uint8_t)((r->freed[k] > 3 ? 3 : r->freed[k]) << (2 * k));
        }
        store();
        return;
    }
}

uint32_t feedlog_newest(void)
{
    struct feedlog_rec *n = newest();
    return n ? n->seq : 0;
}

long feedlog_last_order(void)
{
    struct feedlog_rec *best = NULL;
    load();
    for (int i = 0; i < FEEDLOG_N; i++)
        if (lg.r[i].seq && lg.r[i].order > 0 && (!best || lg.r[i].seq > best->seq))
            best = &lg.r[i];
    return best ? best->order : 0;
}

bool feedlog_has_order(long order)
{
    load();
    for (int i = 0; i < FEEDLOG_N; i++)
        if (lg.r[i].seq && order > 0 && lg.r[i].order == order)
            return true;
    return false;
}

bool feedlog_next(uint32_t above, struct feedlog_rec *out)
{
    struct feedlog_rec *best = NULL;
    load();
    for (int i = 0; i < FEEDLOG_N; i++)
        if (lg.r[i].seq > above && lg.r[i].result != R_STARTED && (!best || lg.r[i].seq < best->seq))
            best = &lg.r[i];
    if (best)
        *out = *best;
    return best != NULL;
}

/* `feedlog`: the kept records; `feedlog clear` (test only) */
static void cmd_feedlog(int argc, char **argv)
{
    load();
    if (argc > 1 && !strcmp(argv[1], "clear")) {
        memset(lg.r, 0, sizeof(lg.r));
        store();
    }
    for (int i = 0; i < FEEDLOG_N; i++)
        if (lg.r[i].seq)
            printf("feedlog: %lu %s, order %ld, servings %u, steps %ld, beams %x -> %x, home err %d, bat min %d mV, at %lu\r\n",
                   (unsigned long)lg.r[i].seq, feedlog_result(&lg.r[i]), (long)lg.r[i].order, lg.r[i].servings,
                   (long)lg.r[i].steps, lg.r[i].fill_before, lg.r[i].fill_after, lg.r[i].home_err, lg.r[i].bat_min,
                   (unsigned long)lg.r[i].at);
    printf("feedlog: newest %lu, last order %ld\r\n", (unsigned long)feedlog_newest(), feedlog_last_order());
}
SHELL_CMD_EXPORT_ALIAS(cmd_feedlog, feedlog, the feeding log in flash [clear]);
