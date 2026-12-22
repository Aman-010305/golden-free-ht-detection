/*
 * ps_collect.c - bare-metal program for the Zynq ARM processor.
 *
 * Role in the project: the ARM only COLLECTS and FORWARDS measurements. All
 * preprocessing, GMM training and anomaly scoring happen on the PC (python/).
 *
 * Steps through the experimental conditions, runs a fixed FIFO workload,
 * reads one sensor snapshot at a time and prints it on the PS UART (UART0,
 * 115200 8N1) as one line:
 *   D,session,split,seq,time_ms,workload,mask,window,temp_mC,vccint_mV,
 *     ro0..ro7,flags,intensity,events,fault,fifo_bad,fifo_checked*XX
 * fifo_bad / fifo_checked: bytes read back from the FIFO that differed from the
 * byte written / bytes checked, since the previous printed sample. A Trojan T4
 * inverts bit 0 of stored bytes, so fifo_bad > 0 is a direct data alarm.
 * XX = two hex digits, the sum of all bytes before the '*' modulo 256.
 * python/collect_uart.py checks it and turns the lines into the CSV format.
 * Lines starting with I, are information, E, are errors (not data).
 *
 * STATUS: not yet built in Vitis and never run on a board.
 * Needs: the .xsa exported by scripts/export_xsa.tcl (PYNQ-Z2 build,
 * TROJAN_FORCE_EN = 1), a standalone BSP with the xadcps driver, and the
 * standard output of the BSP set to ps7_uart_0.
 */
#include <stdint.h>
#include "xil_io.h"
#include "xil_printf.h"
#include "xadcps.h"
#include "xparameters.h"
#ifdef SDT
#include "xiltimer.h"      /* SDT flow (Vitis 2025.2): XTime_GetTime, COUNTS_PER_SECOND */
#else
#include "xtime_l.h"
#endif

extern char inbyte(void);                       /* standalone BSP UART read */

#define CTRL_BASE 0x43C00000U
#define MON_BASE  0x43C10000U

#define C_CTRL 0x00
#define C_DATA_IN 0x08
#define C_DATA_OUT 0x0C
#define C_TROJAN_CFG 0x14
#define C_ACT_MODE 0x18
#define M_ID 0x000
#define M_NSENS 0x018
#define MON_ID_EXPECTED 0x4D4F4E02U
#define SAMPLE_TIMEOUT_MS 3000U
#define M_CTRL 0x004
#define M_STATUS 0x008
#define M_WINDOW 0x00C
#define M_SEQ 0x010
#define M_FLAGS 0x014
#define M_RO0 0x020
#define M_TSTAT 0x040
#define M_TEVENTS 0x044

#define KEY 0x7A5C0000U
/* force, repeat, time limit 2^30 clocks (10.7 s) */
#define ACT_FORCE_REPEAT (0x1U | 0x2U | (30U << 8))

#ifndef PILOT_MODE
#define PILOT_MODE 0       /* 1 = short pilot (normal + T1..T4), 2 = long normal-only run,
                              0 = the full 12-session plan */
#endif
#ifndef NORMAL_BLOCKS
#define NORMAL_BLOCKS 300  /* PILOT_MODE 2: about 20 minutes */
#endif
#define SAMPLES_PER_BLOCK 400
#define WINDOW_LOG2 16
/* Sensors are scanned (not recorded) for this long after "start", so the die
 * temperature settles before the first recorded sample of a session. */
#define WARMUP_SECONDS 60

/* The XADC driver is looked up by device id in the classic flow and by base
 * address in the SDT flow (xadcps 2.7, Vitis 2024.2 and later). */
#ifdef SDT
/* The SDT-generated xparameters.h names it XPAR_XXADCPS_0_BASEADDR (double X) */
#if defined(XPAR_XXADCPS_0_BASEADDR)
#define XADC_LOOKUP_ARG XPAR_XXADCPS_0_BASEADDR
#elif defined(XPAR_XADCPS_0_BASEADDR)
#define XADC_LOOKUP_ARG XPAR_XADCPS_0_BASEADDR
#else
#error "XADC base address macro not found in xparameters.h"
#endif
#else
#define XADC_LOOKUP_ARG XPAR_XADCPS_0_DEVICE_ID
#endif

/* bit i = Trojan T(i+1) */
static const uint8_t conditions[] = {0x0, 0x1, 0x2, 0x4, 0x8, 0x3, 0x5, 0x6, 0xD, 0xF};

static XAdcPs xadc;

/* FIFO read-back check since the last printed sample (see workload()) */
static uint32_t chk_bytes, chk_bad;

static void ctrl_wr(uint32_t off, uint32_t v) { Xil_Out32(CTRL_BASE + off, v); }
static uint32_t ctrl_rd(uint32_t off) { return Xil_In32(CTRL_BASE + off); }
static void mon_wr(uint32_t off, uint32_t v) { Xil_Out32(MON_BASE + off, v); }
static uint32_t mon_rd(uint32_t off) { return Xil_In32(MON_BASE + off); }

/* Fixed workload, run while the sensors are being scanned. Workload 1 keeps
 * the FIFO fuller. Reads never go past what was written. */
static void workload(int id, uint32_t i)
{
    int k, n = id ? 12 : 4;
    ctrl_wr(C_CTRL, 0x2);                       /* empty the FIFO */
    for (k = 0; k < n; k++)
        ctrl_wr(C_DATA_IN, (uint8_t)(i + k));   /* avoids DE,AD and 5A patterns being required */
    for (k = 0; k < n; k++) {
        /* every byte must come back as written; a Trojan T4 flips bit 0 */
        uint32_t got = ctrl_rd(C_DATA_OUT) & 0xFFU;
        chk_bytes++;
        if (got != (uint32_t)(uint8_t)(i + k))
            chk_bad++;
    }
}

static void read_environment(int32_t *temp_mc, int32_t *vcc_mv)
{
    uint32_t t = XAdcPs_GetAdcData(&xadc, XADCPS_CH_TEMP);
    uint32_t v = XAdcPs_GetAdcData(&xadc, XADCPS_CH_VCCINT);
    *temp_mc = (int32_t)(((t >> 4) * 503975ULL) / 4096ULL) - 273150;
    *vcc_mv = (int32_t)(((v >> 4) * 3000U) / 4096U);
}

static uint32_t now_ms(void)
{
    XTime t;
    XTime_GetTime(&t);
    return (uint32_t)(t / (COUNTS_PER_SECOND / 1000));
}

/* Builds one data line in a buffer so the checksum can be appended. */
static char line[160];
static int  line_len;
static uint32_t line_sum;

static void put_char(char c)
{
    if (line_len < (int)sizeof(line) - 1) {
        line[line_len++] = c;
        line_sum += (uint8_t)c;
    }
}

static void put_int(int32_t v)
{
    char tmp[12];
    int n = 0;
    uint32_t u;
    if (v < 0) {
        put_char('-');
        u = (uint32_t)(-(int64_t)v);
    } else {
        u = (uint32_t)v;
    }
    do {
        tmp[n++] = (char)('0' + (u % 10U));
        u /= 10U;
    } while (u);
    while (n)
        put_char(tmp[--n]);
}

static void put_field(int32_t v)
{
    put_char(',');
    put_int(v);
}

/* Scans continuously for the given time, discarding every sample. */
static void warm_up(int seconds)
{
    uint32_t end = now_ms() + (uint32_t)seconds * 1000U;
    uint32_t i = 0;
    mon_wr(M_STATUS, 0x26);
    mon_wr(M_CTRL, 0x2);
    while ((int32_t)(now_ms() - end) < 0) {
        workload(0, i++);
        if (mon_rd(M_STATUS) & 0x2)
            mon_wr(M_STATUS, 0x22);
    }
    mon_wr(M_CTRL, 0);
}

/* Stops continuous scanning, waits (at most 100 ms) for a running scan to end and
 * drops any sample that was still waiting, so the next block cannot start with a
 * stale sample that belongs to the previous Trojan configuration. */
static void stop_and_drain(void)
{
    uint32_t t0 = now_ms();
    mon_wr(M_CTRL, 0);
    while ((mon_rd(M_STATUS) & 0x1U) && (now_ms() - t0) < 100U)
        ;
    mon_wr(M_STATUS, 0x26);
}

/* NATURAL mode (PILOT_MODE 3): the FORCE bit stays 0; after arming, the documented trigger
 * sequence of each Trojan is performed through the registers (docs/Stage_A_Specification_v2.md):
 * T1 pushes 0xDE,0xAD; T2 32 accepted pops; T3 4 rejected pushes (FIFO full); T4 0x5A at level >= 8. */
static int natural_mode;
static int natural_quiet;                       /* 1 while repeating the sequence inside a block */

/* INTERACTIVE mode (PILOT_MODE 5): the PC (board_dashboard.py) sends commands over UART0.
 *   F1..F4  arm + FORCE Trojan n      N1..N4  arm Trojan n and run its documented natural trigger
 *   D1..D4  disarm Trojan n           X       disarm all
 * Several Trojans can be active together (one mode at a time). Natural T3 is refused: its trigger
 * (rejected writes) aborts a bare-metal A9 with an AXI SLVERR error. The D-record mask field always
 * shows which Trojans are commanded, so the PC has the ground truth. */
#define UART0_BASE 0xE0000000U
static int interactive;
static uint8_t im_mask;
static int im_natural;
static char im_pending;
static int uart_rx_ready(void) { return (Xil_In32(UART0_BASE + 0x2CU) & 0x2U) == 0U; }   /* RXEMPTY clear */
static uint8_t uart_rx(void) { return (uint8_t)(Xil_In32(UART0_BASE + 0x30U) & 0xFFU); }
static int natural_now(void) { return interactive ? im_natural : natural_mode; }

static void im_apply(void)
{
    uint32_t cfg = KEY | ((uint32_t)im_mask << 12) | (3U << 8) | 1U;
    ctrl_wr(C_TROJAN_CFG, 0);
    ctrl_wr(C_ACT_MODE, im_natural ? (0x2U | (30U << 8)) : ACT_FORCE_REPEAT);
    if (im_mask)
        ctrl_wr(C_TROJAN_CFG, cfg);
    mon_wr(M_STATUS, 0x26);                     /* drop the sample that was in flight */
    xil_printf("I,cmd applied: mask %d mode %s\r\n", (int)im_mask, im_natural ? "natural" : "forced");
}

static int im_poll(void)                        /* 1 if the configuration changed */
{
    int changed = 0;
    while (uart_rx_ready()) {
        char c = (char)uart_rx();
        if (c == 'X') {
            if (im_mask) { im_mask = 0; changed = 1; }
            im_pending = 0;
        } else if (c == 'F' || c == 'N' || c == 'D') {
            im_pending = c;
        } else if (c >= '1' && c <= '4' && im_pending) {
            uint8_t bit = (uint8_t)(1U << (c - '1'));
            if (im_pending == 'D') {
                im_mask &= (uint8_t)~bit;
                changed = 1;
            } else if (im_pending == 'N' && bit == 0x4) {
                xil_printf("I,natural T3 refused (bare-metal SLVERR); use forced\r\n");
            } else {
                int nat = (im_pending == 'N');
                if (im_mask && nat != im_natural)
                    im_mask = 0;                /* one activation mode at a time */
                im_natural = nat;
                im_mask |= bit;
                changed = 1;
            }
            im_pending = 0;
        } else {
            im_pending = 0;                     /* ignore CR, LF and anything else */
        }
    }
    return changed;
}

static void natural_trigger(uint8_t mask)
{
    int k, r;
    ctrl_wr(C_CTRL, 0x2);                       /* empty the FIFO */
    if (mask & 0x1) {
        ctrl_wr(C_DATA_IN, 0xDE);
        ctrl_wr(C_DATA_IN, 0xAD);
    }
    if (mask & 0x2) {
        for (r = 0; r < 2; r++) {
            for (k = 0; k < 16; k++) ctrl_wr(C_DATA_IN, (uint8_t)(k + 1));
            for (k = 0; k < 16; k++) (void)ctrl_rd(C_DATA_OUT);
        }
    }
    if (mask & 0x4) {
        for (k = 0; k < 16; k++) ctrl_wr(C_DATA_IN, 0x77);
        for (k = 0; k < 4; k++) ctrl_wr(C_DATA_IN, 0x77);   /* rejected: overflow events */
    }
    if (mask & 0x8) {
        /* level >= 8, then 0x5A; the next 4 pushes are corrupted (bit 0 flipped), so push 4 bytes
         * and read everything back: this is the firmware's own data-integrity check. */
        for (k = 0; k < 8; k++) ctrl_wr(C_DATA_IN, 0x10);
        ctrl_wr(C_DATA_IN, 0x5A);
        for (k = 0; k < 4; k++) ctrl_wr(C_DATA_IN, (uint8_t)(0x20 + k));
        for (k = 0; k < 13; k++) {
            uint32_t got = ctrl_rd(C_DATA_OUT) & 0xFFU;
            uint32_t want = (k < 8) ? 0x10U : (k == 8) ? 0x5AU : (uint32_t)(0x20 + k - 9);
            chk_bytes++;
            if (got != want)
                chk_bad++;
        }
    }
    ctrl_wr(C_CTRL, 0x2);
    if (natural_quiet)
        return;
    xil_printf("I,natural trigger sequence done, mask %d, TSTAT 0x%08X\r\n", (int)mask, (unsigned)mon_rd(M_TSTAT));
}

static int run_block(int session, int split, int workload_id, uint8_t mask, int intensity)
{
    uint32_t cfg = KEY | ((uint32_t)mask << 12) | ((uint32_t)intensity << 8) | 1U;
    uint32_t i = 0;
    uint32_t last_sample_ms;
    int taken = 0;
    int32_t temp_mc, vcc_mv;
    int limit = interactive ? 0x7FFFFFFF : SAMPLES_PER_BLOCK;
    uint8_t m = mask;                           /* Trojans active now (changes by command in interactive mode) */

    stop_and_drain();
    ctrl_wr(C_TROJAN_CFG, 0);
    ctrl_wr(C_ACT_MODE, natural_mode ? (0x2U | (30U << 8)) : ACT_FORCE_REPEAT);
    if (mask && PILOT_MODE != 4)                /* PILOT_MODE 4 = control: sequences run, Trojans NOT armed */
        ctrl_wr(C_TROJAN_CFG, cfg);
    if (natural_mode && mask)
        natural_trigger(mask);

    mon_wr(M_STATUS, 0x26);                     /* drop any old sample */
    mon_wr(M_CTRL, 0x2);                        /* continuous */
    mon_wr(M_STATUS, 0x26);
    chk_bytes = 0;
    chk_bad = 0;
    last_sample_ms = now_ms();

    while (taken < limit) {
        uint32_t status, flags, k, bad, checked;
        if (interactive && im_poll()) {
            im_apply();
            m = im_mask;
        }
        workload(workload_id, i++);
        if (natural_now() && m && (i % 20U) == 0U) {   /* the documented sequence recurs during the block */
            natural_quiet = 1;
            natural_trigger(m);
            natural_quiet = 0;
        }
        status = mon_rd(M_STATUS);
        if (!(status & 0x2)) {
            if ((now_ms() - last_sample_ms) > SAMPLE_TIMEOUT_MS) {
                xil_printf("E,no sample for %d ms (monitor not scanning?)\r\n", (int)SAMPLE_TIMEOUT_MS);
                ctrl_wr(C_TROJAN_CFG, 0);
                mon_wr(M_CTRL, 0);
                return 0;
            }
            continue;
        }
        last_sample_ms = now_ms();
        bad = chk_bad;
        checked = chk_bytes;
        chk_bad = 0;
        chk_bytes = 0;
        flags = mon_rd(M_FLAGS);
        read_environment(&temp_mc, &vcc_mv);
        line_len = 0;
        line_sum = 0;
        put_char('D');
        put_field(session);
        put_field(split);
        put_field((int32_t)mon_rd(M_SEQ));
        put_field((int32_t)now_ms());
        put_field(workload_id);
        put_field(m);
        put_field(WINDOW_LOG2);
        put_field(temp_mc);
        put_field(vcc_mv);
        for (k = 0; k < 8; k++)
            put_field((int32_t)mon_rd(M_RO0 + 4 * k));
        put_field((int32_t)flags);
        put_field(intensity);
        put_field((int32_t)mon_rd(M_TEVENTS));
        put_field((int32_t)((status >> 5) & 1));
        put_field((int32_t)bad);
        put_field((int32_t)checked);
        line[line_len] = '\0';
        xil_printf("%s*%02X\r\n", line, (unsigned)(line_sum & 0xFFU));
        mon_wr(M_STATUS, 0x22);                 /* acknowledge */
        taken++;

        /* safety: stop if the die is hot */
        if (temp_mc > 70000) {
            xil_printf("E,temperature limit\r\n");
            ctrl_wr(C_TROJAN_CFG, 0);
            mon_wr(M_CTRL, 0);
            return 0;
        }
    }
    ctrl_wr(C_TROJAN_CFG, 0);                   /* always disarm after a block */
    stop_and_drain();
    return 1;
}

int main(void)
{
    XAdcPs_Config *cfg = XAdcPs_LookupConfig(XADC_LOOKUP_ARG);
    int session, w, c, level;
    /* sessions 0-5 train, 6-8 validation, 9-11 test (normal only in the first nine) */
    const int split_of[12] = {0, 0, 0, 0, 0, 0, 1, 1, 1, 2, 2, 2};

    if (cfg == NULL) {
        xil_printf("E,XADC not found\r\n");
        return 1;
    }
    XAdcPs_CfgInitialize(&xadc, cfg, cfg->BaseAddress);
    /* The Cortex-A9 global timer is NOT started by the SDT-flow start-up code (found on the
     * first board run: counter stuck at 0, so now_ms() never advanced and the 60 s warm-up
     * never ended). Setting control bit 0 of the global timer (0xF8F00200 + 8) starts it. */
    *(volatile uint32_t *)(0xF8F00200U + 0x08U) = 0x1U;
    /* start-up self-check: the monitor must answer with its ID and 8 sensors */
    if (mon_rd(M_ID) != MON_ID_EXPECTED) {
        xil_printf("E,monitor ID 0x%08X, expected 0x%08X (wrong bitstream or address?)\r\n",
                   (unsigned)mon_rd(M_ID), (unsigned)MON_ID_EXPECTED);
        return 1;
    }
    if (mon_rd(M_NSENS) != 8U) {
        xil_printf("E,monitor reports %d sensors, expected 8\r\n", (int)mon_rd(M_NSENS));
        return 1;
    }
    mon_wr(M_WINDOW, WINDOW_LOG2);
    xil_printf("I,ps_collect ready: window 2^%d, %d samples per block\r\n",
               WINDOW_LOG2, SAMPLES_PER_BLOCK);

#if PILOT_MODE == 5
    /* Interactive run: streams samples forever, Trojans are switched by UART commands (see im_poll). */
    {
        interactive = 1;
        xil_printf("I,INTERACTIVE mode: F1-F4 forced, N1-N4 natural, D1-D4 disarm one, X disarm all\r\n");
        xil_printf("I,warm-up %d s\r\n", WARMUP_SECONDS);
        warm_up(WARMUP_SECONDS);
        xil_printf("I,streaming, all Trojans disarmed\r\n");
        (void)run_block(0, 2, 0, 0x0, 3);
        xil_printf("I,done\r\n");
        return 0;
    }
#endif
#if PILOT_MODE == 2
    /* Long normal-only run (build with PILOT_MODE 2): warm-up, then NORMAL_BLOCKS blocks of
     * 400 normal samples, workloads alternating, nothing armed. Looks for baseline wander. */
    {
        int b;
        xil_printf("I,session 0: press any key to start\r\n");
        (void)inbyte();
        xil_printf("I,warm-up %d s\r\n", WARMUP_SECONDS);
        warm_up(WARMUP_SECONDS);
        for (b = 0; b < NORMAL_BLOCKS; b++)
            if (!run_block(0, 0, b & 1, 0x0, 3))
                return 1;
        xil_printf("I,done\r\n");
        return 0;
    }
#endif
#if PILOT_MODE == 1 || PILOT_MODE == 3 || PILOT_MODE == 4
    /* Short pilot (build with PILOT_MODE 1): one warm-up, then normal and T1..T4 forced on
     * at intensity 3, workload 0, 400 samples each, all labelled as test split. */
    {
        static const uint8_t pilot_cond[] = {0x0, 0x1, 0x2, 0x4, 0x8};
        natural_mode = (PILOT_MODE == 3 || PILOT_MODE == 4);
        if (natural_mode)
            xil_printf("I,NATURAL trigger mode: FORCE bit is 0\r\n");
        xil_printf("I,session 0: press any key to start\r\n");
        (void)inbyte();
        xil_printf("I,warm-up %d s\r\n", WARMUP_SECONDS);
        warm_up(WARMUP_SECONDS);
        for (c = 0; c < (int)sizeof(pilot_cond); c++) {
            if (natural_mode && pilot_cond[c] == 0x4) {
                /* T3's trigger is 4 REJECTED pushes; on the bare-metal A9 an AXI SLVERR write aborts and
                 * hangs the program (seen 2026-12-09). T3 natural is tested through xsdb instead. */
                xil_printf("I,T3 natural block skipped (SLVERR abort on bare metal)\r\n");
                continue;
            }
            if (!run_block(0, 2, 0, pilot_cond[c], 3))
                return 1;
        }
        xil_printf("I,done\r\n");
        return 0;
    }
#endif
    for (session = 0; session < 12; session++) {
        xil_printf("I,session %d: press any key to start\r\n", session);
        (void)inbyte();                         /* lets you power-cycle / wait between sessions */
        xil_printf("I,warm-up %d s\r\n", WARMUP_SECONDS);
        warm_up(WARMUP_SECONDS);
        for (w = 0; w < 2; w++) {
            if (split_of[session] != 2) {
                if (!run_block(session, split_of[session], w, 0x0, 3))
                    return 1;
                continue;
            }
            for (level = 0; level < 4; level++)
                for (c = 0; c < (int)sizeof(conditions); c++)
                    if (!run_block(session, 2, w, conditions[c], level))
                        return 1;
        }
    }
    xil_printf("I,done\r\n");
    return 0;
}
