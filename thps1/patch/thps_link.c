/*
 * thps_link.c - link-cable (SIO1) 2-player for Tony Hawk's Pro Skater (SLUS-00860).
 *
 * Linked at 0x800D78A0, over libgpu's FntPrint text buffers (800d78a0..800dbca0): the only
 * FntOpen call (800240d8) is a debug line behind a flag the game never sets, and the patch
 * skips that call. The region is .bss, but the EXE image holds its bytes, so the code ships
 * inside the original EXE; crt0's .bss clear is cut short to keep it.
 * Build: ccpsx -O2 -G0 (the game owns $gp) - see build_patch.py.
 *
 * Model (validated first in emulator/probe.lua): both consoles run the game's own split-screen
 * 2-player match, in lockstep. Each console's pad is its port 1; the host plays P1, the guest
 * P2. Each console renders only its own player.
 *
 *  link layer   frame := 7E type body crc16 7E (7E/7D escaped as 7D, b^20)
 *               'D' seq payload   reliable byte stream (go-back-N, 15-frame window)
 *               'A' next seq      'P' presence (1 | game tag)   'B' boot id
 *               A boot id change (the other console restarted) resets the stream and the game
 *               state. The lower boot id is the host.
 *  messages     type len16 payload, on the reliable stream:
 *               'I' S f pad k   input of frame f (+ the vblanks the sender's last frame took)
 *               'C' S f sum     consistency check        'X' S f   abort (desync / peer lost)
 *               'H' S p2sk var2   'G' S level p1sk blocks
 *               'L' round       waiting on LINK 2 PLAYERS (0 = not)
 *               'Z' round       host: pair now           'Y' round   guest: paired
 *               'T' E t pad     link-menu pad of tick t, epoch E
 *  game         main menu: a new item, LINK 2 PLAYERS, waits for the other console (the host
 *                         sends Z for the guest's round, the guest answers Y; both then enter the
 *                         2 PLAYERS menu). Every other menu keeps local pads.
 *               link menus: from there on each pad read is a lockstep tick (pads delayed LDELAY
 *                         ticks): port 1 = host's pad, port 2 = guest's pad, on both consoles.
 *                         Suspended from StartLevel to the match, resumed when the match ends.
 *                         The main menu ends it.
 *               StartLevel: the guest sends HELLO, the host answers CFG (level, skaters, mode,
 *                         skater table entries); both then load the same match.
 *               match   : 80025e00 is session S (RETRY calls it again: S+1, same config).
 *                         Virtual time (vbB advances K = max(K_A, K_B) per frame, not per vblank),
 *                         one full-screen viewport, inputs delayed by DELAY frames, checksum
 *                         every CHK frames; a mismatch ends the match on both (Doom's
 *                         "consistency failure"). Ends at the GAME OVER panel or loop exit.
 */

typedef unsigned char  u8;
typedef unsigned short u16;
typedef unsigned int   u32;

#define R8(a)   (*(volatile u8  *)(a))
#define R16(a)  (*(volatile u16 *)(a))
#define R32(a)  (*(volatile u32 *)(a))

/* ---------------- game (SLUS-00860) ---------------- */
typedef int (*fn4)(int, int, int, int);
#define PadCopy       ((fn4)0x80070D10)
#define ReadPads      ((fn4)0x80070FF4)
#define StartLevel    ((fn4)0x8006B434)
#define MatchRun      ((fn4)0x80025E00)
#define SeedRandom    ((void (*)(u32))0x80047928)
#define RNG_SEED      0x12A6CC58        /* what the level setup (800259fc) seeds with */
#define GameOver7     ((fn4)0x8001A1C8)
#define GameOverPanel ((fn4)0x8001A2BC)
#define VSync         ((int (*)(int))0x8008EEBC)
#define VSyncCallback ((void *(*)(void (*)(void)))0x80096C14)
#define IntrCallback  ((void *(*)(int, void (*)(void)))0x80096BB4)

#define VCOUNT    R32(0x800D01E4)       /* libetc vblank counter */
#define VBA       R32(0x800D1A20)       /* game: +1 per vblank */
#define VBB       0x800D1A24            /* game timer: +1 per unpaused vblank (virtual in a match) */
#define PAUSE1    R32(0x800D140C)
#define PAUSE2    R32(0x800D16FC)
#define PLAYERS   R32(0x800D1780)       /* gp+0x700 */
#define MODE      0x800D16A4            /* gp+0x624 */
#define P2SK      0x800D16D8            /* gp+0x658 */
#define MENUMEM   0x800A7068            /* menus' memory: skaters P1/P2, boards, ..., course (+8) */
#define VAR1      0x800A706A
#define VAR2      0x800A706B
#define HORSE     0x800A42A4            /* length word + text, 20 bytes */
#define SKTAB     0x800A44FC
#define SKSIZE    340
#define RNG       0x800D2238            /* 3 words */
#define SKOBJ1    R32(0x800D17C8)       /* gp+0x748 */
#define SKOBJ2    R32(0x800D17CC)
#define TIMEUP    0x800D1784            /* gp+0x704 flag, +0x708 countdown, +0x70c 0x40 */
#define PAD1      0x800C0D64
#define PAD2      0x800C0D84

/* code patched while a session runs (original, session value) */
#define VT_SITE   0x800478C8            /* sw v0,0x9a4(gp): vbB += 1 in the vblank callback */
#define VT_ORIG   0xAF8209A4
#define VP_SITE   0x80025140            /* split screen -> one viewport */
#define VP_ORIG   0x8F8306BC
#define VP_ON     0x00001821
#define CAM_SITE  0x800251C8            /* that viewport shows player index 1 (guest) */
#define CAM_ORIG  0x00002821
#define CAM_ON    0x24050001

/* menus */
typedef int (*menufn)(u32 *, u32 *, int, int, int *, void (*)(int), int, int, int);
#define MenuRun   ((menufn)0x8005E0E0)  /* items, disabled flags, n, base, &preselect, per-frame */
#define MainCB    ((void (*)(int))0x8005E728)
#define Menu1     ((int (*)(int))0x8005E8E0)    /* CAREER */
#define Menu2     ((int (*)(int))0x8005EA00)    /* 2 PLAYERS */
#define Menu5     ((int (*)(int))0x80060274)    /* OPTIONS */
#define Menu6     ((int (*)(int))0x800604C8)    /* VIEW VIDEOS */
#define Rumble    ((fn4)0x80070A80)             /* port, vblanks, motor, strength */
#define MAINITEMS 0x800A1C44                    /* 6 item strings */
/* unlockables (see unlock): career records, 2P courses opened so far, "Officer Dick seen" */
#define CAREER    0x800A684C                    /* 11 skaters x 14: tapes, 3 medal counts, 10 level bits */
#define CAREERSZ  154
#define OPENLV    0x800BF2C8                    /* 10 words; the 2P course menu only ever sets them */
#define DICKSEEN  0x800D1C24                    /* 0 -> the skater cursor jumps to him once */
#define VIBOPT    0x800A718C                    /* vibration option, a word per player */

/* dead code of the game, used as RAM: the original main menu (8005e754..8005e8df, replaced by
   th_mainmenu) and a hidden debug menu only it called (80060854..800609c7). build_patch.py
   zeroes them in the EXE. */
#define RXRING    ((u8 *)0x8005E754)            /* RXSIZE */
#define OUTBUF    ((u8 *)0x8005E854)            /* CHUNK */
#define KEEP      D.keep
#define D         (*(struct dead *)0x80060854)  /* at most 372 bytes */
#define D2        (*(struct dead2 *)0x8002F8F0) /* at most 144: the rumble function th_rumble replaces */

#define EXITMENUS R32(0x800D1CB8)               /* nonzero: the menu loops return 1638 */
#define CDSTATE   R32(0x800D1AFC)               /* gp+0xa7c: CD streaming step (8004cc18), 0 idle */

/* ---------------- SIO1 ---------------- */
#define SIO1_DATA   R8(0x1F801050)
#define SIO1_STAT   R32(0x1F801054)
#define SIO1_MODE   R16(0x1F801058)
#define SIO1_CTRL   R16(0x1F80105A)
#define SIO1_BAUD   R16(0x1F80105E)
#define I_MASK      R32(0x1F801074)
#define ST_TXRDY    0x0001
#define ST_RXNE     0x0002
#define ST_ERRS     0x0038
#define CT_TXEN     0x0001
#define CT_DTR      0x0002
#define CT_RXEN     0x0004
#define CT_ACK      0x0010
#define CT_RTS      0x0020
#define CT_RESET    0x0040
#define CT_TXIEN    0x0400
#define CT_RXIEN    0x0800
#ifndef BAUD_RELOAD
#define BAUD_RELOAD 18                  /* 33868800 / (16 * 18) = 117600 baud */
#endif

#define FLAG 0x7E
#define ESC  0x7D
#define TXSIZE 2048
#define RXSIZE 256                      /* full: frames are not acked, the peer resends */
#define CHUNK 128
#define WINDOW 15
#define RTO 20
#define PEER_TIMEOUT 300                /* 5 s: the internet path and a PC emulator have hiccups */
#define GATE_STUCK 600                  /* a match: 10 s without the peer's input while it's present */
#define BEACON 30
#define GAME_TAG 8                      /* netbridge GAME_TAGS: 8 = thps */

/* ---------------- protocol constants ---------------- */
#define NEUTRAL 0xFFFF
#define DELAY 2
#define KMAX 4
#define K0 2
#define CHK 16
#define RING 32
#define LDELAY 6                        /* link menus: input delay in ticks (hides the round trip) */
#define TRING 16                        /* > 2 * LDELAY + 1 */
#define CALM 20                         /* link menus: ticks without CD work before pads count */
#define LM_STUCK 600                    /* link menus: vblanks without the peer's tick = lost */
#define NSUM 8                          /* checksums in flight (CHK frames each) */
#define CFGMAX 720                      /* the largest message, G: 717 bytes */

/* ---------------- state ---------------- */
struct dead2 { u32 tk[TRING]; u16 tp[TRING]; u16 tl[TRING]; };  /* link menus' ticks, see S.t */
struct dead
{
    u8 keep[196];                       /* the player's own unlockables, while linked */
    u32 lsum[NSUM]; u32 lsumf[NSUM];
    u32 rsum[NSUM]; u32 rsumf[NSUM]; u8 rsums[NSUM];
    u8 ts[TRING], tls[TRING];            /* link menus, with D2 */
};

static struct
{
    /* link: TX */
    u32 tx_head, tx_send, tx_ack;
    u32 fstart[16];
    u8 tx_seq, una;
    int in_frame;
    u32 last_progress;
    int dupacks;
    u8 ctl_buf[12];
    int ctl_len, ctl_pos;
    int ack_pending, pres_pending, bid_pending;
    u8 ack_val;
    /* link: RX */
    int rx_state, rx_esc, rx_lag, rx_cnt, rx_ok;
    u8 rx_type, rx_val, l1, l2;
    u16 rx_crc;
    u32 tw;
    volatile u32 rxw;
    u32 rxr;
    u8 rx_expect;
    /* link: control */
    u16 ctrl;
    int installed;
    int heard;
    volatile u32 last_rx_vbl;
    u8 my_id, peer_id, new_peer_id;
    volatile int peer_changed;
    int beacon_tick;
    void (*game_vcb)(void);
    /* message parser */
    int m_state, m_len, m_got;
    u8 m_type;
    /* game: network state */
    int role;                           /* 0 unknown, 1 host (P1), 2 guest (P2) */
    u8 sess, ready;
    u16 lastpad;
    /* link menus */
    int lm;                             /* 0 off, 1 lockstep menus, 2 suspended (load + match) */
    u8 round, lw, lsent, rl, zn, zrx, go, ep, exitset;
    u32 t;
    u16 lp1, lp2;                       /* the pads of the last tick */
    u8 cdpoll, cdseen, calm, quitrx, dropexit, unl;
    int hello_ok; u8 hello_s, hello_sk, hello_var;
    int cfg_ok; u8 cfg_s, cfg_level, cfg_sk;
    /* game: lockstep session */
    int active, ended, ingate, port;
    u8 S;
    int n, sent;
    u32 vbaprev; int vbaprev_ok;
    int lastk;
    u16 lin[RING]; u8 lk[RING];
    u16 rin[RING]; u8 rk[RING]; u8 rs[RING]; u32 rf[RING];
    int checks, desync, abort, abort_local;
    u32 stalls;
    u8 ptype[2], ptset;                 /* the pads' real type bytes (see th_padcopy) */
    /* buffers */
    u8 msg[CFGMAX];
    u8 tx_ring[TXSIZE];
} S;

/* read from the emulator probe: counters and the last result of each session */
u32 th_stats[16];
/* 0 irq, 1 data frames ok, 2 bad crc, 3 frames sent, 4 retransmits, 5 line errors,
   6 sends dropped, 7 sessions, 8 stall loops, 9 checks, 10 desync frame+1, 11 last end
   (1 gameover 2 exit 3 desync 4 lost), 12 frames of last session, 13 resets, 14 msgs rx, 15 role */

/* ---------------- small helpers ---------------- */
static u32 irq_off(void)
{
    u32 sr;
    __asm__ volatile ("mfc0 %0, $12" : "=r"(sr));
    __asm__ volatile ("mtc0 %0, $12; nop; nop" : : "r"(sr & ~0x401));
    return sr;
}

static void irq_restore(u32 sr)
{
    __asm__ volatile ("mtc0 %0, $12; nop" : : "r"(sr));
}

/* BIOS A(44h) FlushCache: needed after rewriting game code */
static void flush_cache(void)
{
    __asm__ volatile (
        "addiu $9, $0, 0x44\n\t"
        "addiu $10, $0, 0xa0\n\t"
        "jalr $10\n\t"
        "nop"
        : : : "$2", "$3", "$4", "$5", "$6", "$7", "$8", "$9", "$10", "$11", "$12", "$13",
              "$14", "$15", "$24", "$25", "$31", "memory");
}

static void code_put(u32 a, u32 w)
{
    R32(a) = w;
}

static u16 crc_step(u16 c, u8 b)
{
    int i;
    c ^= (u16)b << 8;
    for (i = 0; i < 8; i++)
        c = (c & 0x8000) ? (u16)((c << 1) ^ 0x1021) : (u16)(c << 1);
    return c;
}

static void put32(u8 *p, u32 v)
{
    p[0] = (u8)v; p[1] = (u8)(v >> 8); p[2] = (u8)(v >> 16); p[3] = (u8)(v >> 24);
}

static u32 get32(const u8 *p)
{
    return p[0] | (p[1] << 8) | (p[2] << 16) | ((u32)p[3] << 24);
}

static void copy(u8 *d, u32 src, int n)
{
    int i;
    for (i = 0; i < n; i++)
        d[i] = R8(src + i);
}

static void poke(u32 dst, const u8 *s, int n)
{
    int i;
    for (i = 0; i < n; i++)
        R8(dst + i) = s[i];
}

/* Everything unlocked while linked, the player's own career back afterwards. Both consoles then
   show the same menus whatever their memory cards hold. Values as the game's own hidden
   "GET ALL TAPES"; nothing in the link flow saves to the memory card. */
static void unlock(int on)
{
    int i;
    if (S.unl == on)
        return;
    S.unl = (u8)on;
    if (on)
    {
        copy(KEEP, CAREER, CAREERSZ);
        copy(KEEP + CAREERSZ, OPENLV, 40);
        KEEP[CAREERSZ + 40] = R8(DICKSEEN);
        for (i = 0; i < CAREERSZ; i++)
            R8(CAREER + i) = i % 14 == 0 ? 50 : (i % 14 < 4 ? 10 : 255);
        R32(DICKSEEN) = 1;
    }
    else
    {
        poke(CAREER, KEEP, CAREERSZ);
        poke(OPENLV, KEEP + CAREERSZ, 40);
        R32(DICKSEEN) = KEEP[CAREERSZ + 40];
    }
}

/* =========================== link layer (after DUKE-NET) =========================== */

static int ctl_put(int n, u8 b)
{
    if (b == FLAG || b == ESC)
    {
        S.ctl_buf[n++] = ESC;
        b ^= 0x20;
    }
    S.ctl_buf[n++] = b;
    return n;
}

static void ctl_build(u8 type, u8 val)
{
    u16 c = crc_step(crc_step(0xFFFF, type), val);
    int n = 0;
    S.ctl_buf[n++] = FLAG;
    n = ctl_put(n, type);
    n = ctl_put(n, val);
    n = ctl_put(n, (u8)(c >> 8));
    n = ctl_put(n, (u8)c);
    S.ctl_buf[n++] = FLAG;
    S.ctl_len = n;
    S.ctl_pos = 0;
}

/* push bytes while the UART takes them; interrupts off (ISR or kick) */
static void tx_pump(void)
{
    u8 b;
    while (SIO1_STAT & ST_TXRDY)
    {
        if (!S.in_frame)
        {
            if (S.ctl_pos >= S.ctl_len)
            {
                if (S.ack_pending) { S.ack_pending = 0; ctl_build('A', S.ack_val); }
                else if (S.pres_pending) { S.pres_pending = 0; ctl_build('P', (u8)(1 | (GAME_TAG << 1))); }
                else if (S.bid_pending) { S.bid_pending = 0; ctl_build('B', S.my_id); }
            }
            if (S.ctl_pos < S.ctl_len)
            {
                SIO1_DATA = S.ctl_buf[S.ctl_pos++];
                continue;
            }
        }
        if (S.tx_send < S.tx_ack)
        {
            S.tx_send = S.tx_ack;
            S.in_frame = 0;
        }
        if (S.tx_send >= S.tx_head)
            break;
        b = S.tx_ring[S.tx_send & (TXSIZE - 1)];
        S.tx_send++;
        if (b == FLAG)
        {
            S.in_frame = !S.in_frame;
            if (!S.in_frame)
                th_stats[3]++;
        }
        SIO1_DATA = b;
    }
    if (S.tx_send < S.tx_head || S.ctl_pos < S.ctl_len || S.ack_pending || S.pres_pending || S.bid_pending)
        S.ctrl |= CT_TXIEN;
    else
        S.ctrl &= ~CT_TXIEN;
    SIO1_CTRL = S.ctrl;
}

static void tx_kick(void)
{
    u32 sr = irq_off();
    if (S.installed)
        tx_pump();
    irq_restore(sr);
}

static void link_reset(void)
{
    u32 sr = irq_off();
    S.tx_head = S.tx_send = S.tx_ack = 0;
    S.tx_seq = S.una = 0;
    S.fstart[0] = 0;
    S.in_frame = 0;
    S.ack_pending = 0;
    S.rx_expect = 0;
    S.rx_state = 0;
    S.rxw = S.rxr = 0;
    S.m_state = 0;
    S.last_progress = VCOUNT;
    irq_restore(sr);
}

static void got_ack(u8 e)
{
    u8 inflight = (u8)(S.tx_seq - S.una);
    u8 adv = (u8)(e - S.una);
    if (adv == 0)
    {
        if (inflight && ++S.dupacks >= 2)
        {
            S.dupacks = -(int)inflight - 2;
            S.tx_send = S.tx_ack;
            S.in_frame = 0;
            S.last_progress = VCOUNT;
            th_stats[4]++;
        }
        return;
    }
    if (adv > inflight)
        return;
    S.dupacks = 0;
    S.una = e;
    S.tx_ack = S.fstart[e & 15];
    S.last_progress = VCOUNT;
}

static void rx_commit(u8 b)
{
    u32 next;
    S.rx_crc = crc_step(S.rx_crc, b);
    if (S.rx_cnt++ == 0)
    {
        S.rx_val = b;
        return;
    }
    if (S.rx_type != 'D')
        return;
    next = (S.tw + 1) & (RXSIZE - 1);
    if (next == S.rxr)
        S.rx_ok = 0;                    /* ring full: drop, the peer resends */
    else
    {
        RXRING[S.tw] = b;
        S.tw = next;
    }
}

static void rx_end(void)
{
    if (S.rx_lag != 2 || S.rx_cnt == 0)
        return;
    if (S.rx_crc != (u16)((S.l1 << 8) | S.l2))
    {
        th_stats[2]++;
        return;
    }
    S.last_rx_vbl = VCOUNT;
    S.heard = 1;
    if (S.rx_type == 'B')
    {
        if (S.rx_val != S.peer_id)
        {
            S.new_peer_id = S.rx_val;
            S.peer_changed = 1;         /* handled in the main context (service) */
        }
    }
    else if (S.rx_type == 'A')
        got_ack(S.rx_val);
    else if (S.rx_type == 'D' && S.peer_id && !S.peer_changed)
    {
        if (S.rx_val == S.rx_expect && S.rx_ok)
        {
            S.rxw = S.tw;               /* publish */
            S.rx_expect++;
            th_stats[1]++;
        }
        S.ack_val = S.rx_expect;
        S.ack_pending = 1;
    }
}

static void rx_byte(u8 c)
{
    if (c == FLAG)
    {
        if (S.rx_state == 2)
            rx_end();
        S.rx_state = 1;
        S.rx_esc = 0;
        return;
    }
    if (S.rx_state == 0)
        return;
    if (c == ESC)
    {
        S.rx_esc = 1;
        return;
    }
    if (S.rx_esc)
    {
        c ^= 0x20;
        S.rx_esc = 0;
    }
    if (S.rx_state == 1)
    {
        S.rx_type = c;
        S.rx_crc = crc_step(0xFFFF, c);
        S.rx_lag = S.rx_cnt = 0;
        S.rx_ok = 1;
        S.tw = S.rxw;
        S.rx_state = 2;
        return;
    }
    if (S.rx_lag == 2)
    {
        rx_commit(S.l1);
        S.l1 = S.l2;
        S.l2 = c;
    }
    else if (S.rx_lag == 1)
    {
        S.l2 = c;
        S.rx_lag = 2;
    }
    else
    {
        S.l1 = c;
        S.rx_lag = 1;
    }
}

static void sio_isr(void)
{
    th_stats[0]++;
    SIO1_CTRL = S.ctrl | CT_ACK;
    while (SIO1_STAT & ST_RXNE)
        rx_byte(SIO1_DATA);
    if (SIO1_STAT & ST_ERRS)
    {
        th_stats[5]++;
        SIO1_CTRL = S.ctrl | CT_ACK;
    }
    tx_pump();
}

/* the game's vblank callback, then our retransmit timer and beacons */
static void th_vsync(void)
{
    if (S.game_vcb)
        S.game_vcb();
    if (!S.installed)
        return;
    if (S.tx_seq != S.una && (u32)(VCOUNT - S.last_progress) > RTO)
    {
        S.tx_send = S.tx_ack;           /* go-back-N */
        S.in_frame = 0;
        S.last_progress = VCOUNT;
        th_stats[4]++;
    }
    if (++S.beacon_tick >= BEACON)
    {
        S.beacon_tick = 0;
        S.pres_pending = 1;
        S.bid_pending = 1;
    }
    tx_pump();
}

/* replaces the game's VSyncCallback(80047870) at boot (80071dfc) */
void *th_vsynccallback(void (*f)(void))
{
    S.game_vcb = f;
    return VSyncCallback(th_vsync);
}

static void port_up(void)
{
    int i;
    u32 t;
    if (S.installed)
        return;
    link_reset();
    SIO1_CTRL = CT_RESET;
    for (i = 0; i < 100; i++) { }
    SIO1_CTRL = 0;
    SIO1_MODE = 0x004E;                 /* 8N1, x16 */
    SIO1_BAUD = BAUD_RELOAD;
    S.ctrl = CT_TXEN | CT_DTR | CT_RTS | CT_RXEN | CT_RXIEN;
    SIO1_CTRL = S.ctrl | CT_ACK;
    while (SIO1_STAT & ST_RXNE)
        (void)SIO1_DATA;
    /* boot id: vblank count and root counter 0 at the first pad read (differs per console) */
    t = VCOUNT * 2654435761u + R16(0x1F801100) * 40503u;
    S.my_id = (u8)((t >> 24) ^ (t >> 8));
    if (S.my_id == 0)
        S.my_id = 1;
    S.pres_pending = S.bid_pending = 1;
    S.lastpad = NEUTRAL;
    S.lsent = 0xFF;
    IntrCallback(8, sio_isr);
    I_MASK |= (1 << 8);
    S.installed = 1;
}

/* the game's ResetCallback() calls can wipe libetc's table: register IRQ8 again */
static void ensure_irq(void)
{
    IntrCallback(8, sio_isr);
    I_MASK |= (1 << 8);
}

static u32 enc(u32 p, u8 b)
{
    if (b == FLAG || b == ESC)
    {
        S.tx_ring[p++ & (TXSIZE - 1)] = ESC;
        b ^= 0x20;
    }
    S.tx_ring[p++ & (TXSIZE - 1)] = b;
    return p;
}

/* queue one data frame (n <= CHUNK); 0 if the link stayed stuck for 3 s */
static int send_frame(const u8 *p, int n)
{
    u32 pos, t0;
    u16 c;
    u8 seq;
    int i;

    t0 = VCOUNT;
    while ((u8)(S.tx_seq - S.una) >= WINDOW || (TXSIZE - (S.tx_head - S.tx_ack)) < (u32)(2 * n + 12))
    {
        tx_kick();
        if ((u32)(VCOUNT - t0) > 180)
            return 0;
    }
    seq = S.tx_seq;
    pos = S.tx_head;
    S.fstart[seq & 15] = pos;
    S.tx_ring[pos++ & (TXSIZE - 1)] = FLAG;
    c = crc_step(0xFFFF, 'D');
    pos = enc(pos, 'D');
    c = crc_step(c, seq);
    pos = enc(pos, seq);
    for (i = 0; i < n; i++)
    {
        c = crc_step(c, p[i]);
        pos = enc(pos, p[i]);
    }
    pos = enc(pos, (u8)(c >> 8));
    pos = enc(pos, (u8)c);
    S.tx_ring[pos++ & (TXSIZE - 1)] = FLAG;
    S.fstart[(seq + 1) & 15] = pos;
    if (seq == S.una && S.tx_head == S.tx_ack)
        S.last_progress = VCOUNT;
    S.tx_head = pos;
    S.tx_seq = (u8)(seq + 1);
    tx_kick();
    return 1;
}

static int present(void)
{
    return S.installed && S.heard && S.peer_id && (u32)(VCOUNT - S.last_rx_vbl) < PEER_TIMEOUT;
}

/* one message: type len16 payload, split in data frames (the first one carries the header) */
static void msg_send(u8 type, const u8 *p, int n)
{
    int k, i;
    u8 *b = OUTBUF;
    if (!present())
        return;
    b[0] = type;
    b[1] = (u8)n;
    b[2] = (u8)(n >> 8);
    k = n < CHUNK - 3 ? n : CHUNK - 3;
    for (i = 0; i < k; i++)
        b[3 + i] = p[i];
    if (!send_frame(b, k + 3))
        goto drop;
    for (p += k, n -= k; n > 0; p += k, n -= k)
    {
        k = n > CHUNK ? CHUNK : n;
        if (!send_frame(p, k))
            goto drop;
    }
    return;
drop:
    th_stats[6]++;
}

/* =========================== game logic =========================== */

static void set_pads(u16 p1, u16 p2)
{
    R8(PAD1) = 0; R8(PAD1 + 1) = 0x41; R8(PAD1 + 2) = (u8)p1; R8(PAD1 + 3) = (u8)(p1 >> 8);
    R8(PAD2) = 0; R8(PAD2 + 1) = 0x41; R8(PAD2 + 2) = (u8)p2; R8(PAD2 + 3) = (u8)(p2 >> 8);
}

static void virtual_time(int on)
{
    code_put(VT_SITE, on ? 0 : VT_ORIG);
    code_put(VP_SITE, on ? VP_ON : VP_ORIG);
    code_put(CAM_SITE, (on && S.role == 2) ? CAM_ON : CAM_ORIG);
    flush_cache();
}

static u32 state_sum(void)
{
    u32 s = 0, o;
    int i, k;
    for (i = 0; i < 12; i += 4)
        s = s * 31 + R32(RNG + i);
    for (k = 0; k < 2 && k < (int)PLAYERS; k++)
    {
        o = k ? SKOBJ2 : SKOBJ1;
        if (!o)
            continue;
        /* skip per-console fields: +0 viewport bit, +0x138..0x143 render pointers,
           +0x1d8 pointer into the small-object pool 801f0600.. (same contents, but after a
           RETRY the GAME OVER panel and menus have allocated it in a different order),
           +0x420 heap handle serial, +0x6c8.. voice handles */
        for (i = 0x004; i < 0x138; i += 4) s = s * 31 + R32(o + i);
        for (i = 0x144; i < 0x1D8; i += 4) s = s * 31 + R32(o + i);
        for (i = 0x1DC; i < 0x420; i += 4) s = s * 31 + R32(o + i);
        for (i = 0x424; i < 0x6C8; i += 4) s = s * 31 + R32(o + i);
    }
    return s;
}

/* tell the peer whether we wait on LINK 2 PLAYERS (round) or not (0) */
static void say(u8 v)
{
    if (S.lsent != v && present())
    {
        msg_send('L', &v, 1);
        S.lsent = v;
    }
}

/* (re)start the lockstep menus at tick 0 of epoch ep. The ring is not cleared: the peer's first
   ticks may already be in it. Stale entries can't match, because consecutive runs never share an
   epoch: pairing uses 0x80 | round (the guest's rounds count 1..127), a match end ep + 1 in 0..127. */
static void lm_start(u8 ep)
{
    S.ep = ep;
    S.t = 0;
    S.lm = 1;
    S.calm = S.cdseen = S.quitrx = 0;
    S.lp1 = S.lp2 = NEUTRAL;
}

/* leave the link flow: local pads, no handshake, no session */
static void lf_end(void)
{
    unlock(0);
    S.lm = 0;
    S.ready = 0;
    S.lw = 0;
    say(0);
}

static void end_session(int why)
{
    if (!S.active)
        return;
    S.active = 0;
    S.ended = 1;
    th_stats[11] = why;
    th_stats[12] = S.n;
    virtual_time(0);
    /* GAME OVER panel and the menus after it: lockstep. After a desync too (both consoles
       leave through the same time-up path; a RETRY reseeds everything). Peer lost: local. */
    if (why <= 3)
        lm_start((u8)((S.ep + 1) & 0x7F));
    else
        lf_end();
}

/* consistency failure or lost peer: tell the other side, leave lockstep, and end the match
   through the game's own time-up path (80024434 values); the loop opens GAME OVER */
static void do_abort(int why)
{
    u8 b[5];
    if (S.abort_local && present())
    {
        b[0] = S.S;
        put32(b + 1, (u32)S.abort);
        msg_send('X', b, 5);
    }
    end_session(why);
    R32(TIMEUP + 4) = 1;
    R32(TIMEUP) = 1;
    R32(TIMEUP + 8) = 0x40;
    set_pads(NEUTRAL, NEUTRAL);
}

static void compare(void)
{
    int i;
    for (i = 0; i < NSUM; i++)
        if (D.lsumf[i] && D.rsumf[i] == D.lsumf[i] && D.rsums[i] == S.S)
        {
            S.checks++;
            th_stats[9]++;
            if (D.lsum[i] != D.rsum[i] && !S.desync)
            {
                S.desync = (int)D.lsumf[i];         /* frame + 1 */
                th_stats[10] = S.desync;
                S.abort = S.desync;
                S.abort_local = 1;
            }
            D.lsumf[i] = 0;
            D.rsumf[i] = 0;
        }
}

static void app_reset(void)
{
    if (S.active)
    {
        S.abort_local = 0;
        S.abort = S.n + 1;
        do_abort(4);
    }
    S.sess = S.ready = 0;
    S.hello_ok = S.cfg_ok = 0;
    S.lm = 0;
    S.rl = S.zn = S.zrx = 0;
    S.lsent = 0xFF;                     /* the new peer knows nothing: say it again */
    S.role = 0;
    th_stats[13]++;
}

static void handle_msg(u8 type, const u8 *p, int n)
{
    int i;
    u32 f;
    th_stats[14]++;
    switch (type)
    {
    case 'I':                           /* S f pad k */
        f = get32(p + 1);
        i = f & (RING - 1);
        S.rs[i] = p[0];
        S.rf[i] = f + 1;
        S.rin[i] = (u16)(p[5] | (p[6] << 8));
        S.rk[i] = p[7];
        break;
    case 'C':                           /* S f sum */
        f = get32(p + 1);
        i = (f / CHK) & (NSUM - 1);
        D.rsums[i] = p[0];
        D.rsumf[i] = f + 1;
        D.rsum[i] = get32(p + 5);
        if (S.active)
            compare();
        break;
    case 'X':                           /* S f */
        if (S.active && p[0] == S.S && !S.abort)
        {
            S.abort = (int)get32(p + 1);
            S.desync = S.abort;
            th_stats[10] = S.abort;
        }
        break;
    case 'T':                           /* E t pad calm */
        f = get32(p + 1);
        i = f & (TRING - 1);
        D2.tk[i] = ((u32)p[0] << 24) | ((f + 1) & 0xFFFFFF);
        D2.tp[i] = (u16)(p[5] | (p[6] << 8));
        D.ts[i] = n > 7 ? p[7] : 1;
        break;
    case 'Q':                           /* the peer left the link menus (lost us or got stuck) */
        S.quitrx = 1;
        break;
    case 'L':
        S.rl = p[0];
        if (!p[0])
            S.zn = 0;                   /* the guest left the waiting screen */
        break;
    case 'M':                           /* host's menu memory (see wait_cb) */
        if (S.role == 2 && n == 12)
            poke(MENUMEM, p, 12);
        break;
    case 'Z':
        if (S.role == 2)
            S.zrx = p[0];
        break;
    case 'Y':
        if (S.role == 1 && S.lw && S.zn && p[0] == S.zn)
            S.go = p[0];
        break;
    case 'H':
        S.hello_s = p[0]; S.hello_sk = p[1]; S.hello_var = p[2];
        S.hello_ok = 1;
        break;
    case 'G':                           /* the guest waits in StartLevel: apply at once */
        if (n == 3 + 4 + 2 + 4 + 4 + 20 + 2 * SKSIZE && S.role == 2)
        {
            S.cfg_s = p[0];
            S.cfg_level = p[1];
            S.cfg_sk = p[2];
            i = 3;
            poke(P2SK, p + i, 4);   i += 4;
            poke(VAR1, p + i, 2);   i += 2;
            poke(MODE, p + i, 4);   i += 4;
            poke(0x800D1780, p + i, 4); i += 4;
            poke(HORSE, p + i, 20); i += 20;
            poke(SKTAB + SKSIZE * S.cfg_sk, p + i, SKSIZE); i += SKSIZE;
            poke(SKTAB + SKSIZE * R32(P2SK), p + i, SKSIZE);
            S.cfg_ok = 1;
        }
        break;
    }
}

/* main-context work: peer changes, message parsing, TX */
static void service(void)
{
    u8 c;
    if (!S.installed)
        return;
    if (S.peer_changed)
    {
        u8 id = S.new_peer_id;
        int was = S.peer_id;
        link_reset();
        S.peer_id = id;
        S.peer_changed = 0;
        if (was || S.active)
            app_reset();
        if (S.my_id == id)
        {
            /* tie: pick another id from the root counter now. A fixed formula would make
               both consoles pick the same new id and tie again, forever. */
            u32 t = R16(0x1F801100) * 40503u + VCOUNT * 2654435761u;
            S.my_id = (u8)(S.my_id + 1 + ((t >> 8) % 254));
            if (!S.my_id) S.my_id = 1;  /* 1..254 away from id: never id; 0 only if id > 1 */
            S.bid_pending = 1;
        }
        S.role = (S.my_id < id) ? 1 : 2;
        th_stats[15] = S.role;
        S.bid_pending = 1;
    }
    while (S.rxr != S.rxw)
    {
        c = RXRING[S.rxr];
        S.rxr = (S.rxr + 1) & (RXSIZE - 1);
        if (S.m_state == 0) { S.m_type = c; S.m_state = 1; }
        else if (S.m_state == 1) { S.m_len = c; S.m_state = 2; }
        else if (S.m_state == 2)
        {
            S.m_len |= c << 8;
            S.m_got = 0;
            S.m_state = 3;
            if (S.m_len > CFGMAX) S.m_state = 4;           /* skip */
            else if (S.m_len == 0) { handle_msg(S.m_type, S.msg, 0); S.m_state = 0; }
        }
        else
        {
            if (S.m_state == 3)
                S.msg[S.m_got] = c;
            if (++S.m_got >= S.m_len)
            {
                if (S.m_state == 3)
                    handle_msg(S.m_type, S.msg, S.m_len);
                S.m_state = 0;
            }
        }
    }
    tx_kick();
}

/* wait one vblank while servicing the link; 0 once the peer is gone */
static int wait_vbl(void)
{
    service();
    VSync(1);
    service();
    return present();
}

/* one pad read of the link menus: both consoles see the same pads at the same tick */
/* the link fell (or the peer stopped ticking) inside the link menus: tell the peer, leave the
   link flow and unwind the menus to the main menu (th_mainmenu catches it) */
static void link_drop(void)
{
    u8 b = 0;
    msg_send('Q', &b, 1);
    lf_end();
    EXITMENUS = 1;
    S.dropexit = 1;
}

/* one pad read of the link menus: both consoles see the same pads at the same tick. A console
   that loads from CD runs its menu frames while the other doesn't, and a menu may ignore the pad
   until its data is in: the pads count only when both consoles were calm (no CD work for CALM
   ticks) when they sent that tick; both decide from the same two flags. */
static void lm_tick(void)
{
    u32 t = S.t, g = t + LDELAY, w0;
    u16 mine = NEUTRAL, other = NEUTRAL;
    u8 b[8];
    int i = t & (TRING - 1);

    if (S.quitrx)
    {
        link_drop();
        return;
    }
    if (S.cdseen || CDSTATE)
        S.calm = S.cdseen = 0;
    else if (S.calm < CALM)
        S.calm++;
    D2.tl[g & (TRING - 1)] = S.lastpad;
    D.tls[g & (TRING - 1)] = b[7] = S.calm >= CALM;
    b[0] = S.ep;
    put32(b + 1, g);
    b[5] = (u8)S.lastpad;
    b[6] = (u8)(S.lastpad >> 8);
    msg_send('T', b, 8);
    if (t >= LDELAY)
    {
        w0 = VCOUNT;
        while (D2.tk[i] != (((u32)S.ep << 24) | ((t + 1) & 0xFFFFFF)))
        {
            th_stats[8]++;
            if (!wait_vbl() || !S.rl || S.lm != 1 || S.quitrx || (u32)(VCOUNT - w0) > LM_STUCK)
            {
                link_drop();                /* peer gone, stuck or out of the link flow */
                return;
            }
        }
        if (D.tls[i] && D.ts[i])
        {
            mine = D2.tl[i];
            other = D2.tp[i];
        }
    }
    if (S.role == 1)
        set_pads(mine, other);
    else
        set_pads(other, mine);
    S.lp1 = R8(PAD1 + 2) | (R8(PAD1 + 3) << 8);
    S.lp2 = R8(PAD2 + 2) | (R8(PAD2 + 3) << 8);
    S.t = t + 1;
}

static void check(int f)
{
    u8 b[9];
    int i = (f / CHK) & (NSUM - 1);
    D.lsum[i] = state_sum();
    D.lsumf[i] = f + 1;
    b[0] = S.S;
    put32(b + 1, f);
    put32(b + 5, D.lsum[i]);
    msg_send('C', b, 9);
    compare();
}

/* ---------------- hooks ---------------- */

/* 80071098: ReadPads' copy of the raw pad buffers into the game's table (every pad read) */
int th_padcopy(int a0, int a1, int a2, int a3)
{
    int r, f, k;
    u16 mine, other;
    u32 now;

    /* set_pads writes type 41 (digital) into the game's pad table, the same on both consoles.
       PadCopy restarts the pad when the table's type differs from the pad's own (80070e5c ->
       80096070/80096050), so with a DualShock (73) it did that on every read and the pad never
       answered on a real console. Put the real type back before the copy. */
    if (S.ptset)
    {
        R8(PAD1 + 1) = S.ptype[0];
        R8(PAD2 + 1) = S.ptype[1];
    }
    r = PadCopy(a0, a1, a2, a3);
    S.ptype[0] = R8(PAD1 + 1);
    S.ptype[1] = R8(PAD2 + 1);
    S.ptset = 1;

    if (!S.installed)
        port_up();
    ensure_irq();
    service();
    if (R8(PAD1) == 0)
        S.lastpad = (u16)(R8(PAD1 + 2) | (R8(PAD1 + 3) << 8));
    else
        S.lastpad = NEUTRAL;

    if (S.active)
    {
        if (!S.ingate)
        {
            set_pads(NEUTRAL, NEUTRAL);     /* not the gameplay loop's read */
            return r;
        }
        if (S.abort)
        {
            do_abort(S.abort_local ? 3 : (S.desync ? 3 : 4));
            return r;
        }
        f = S.n;
        now = VBA;
        if (S.vbaprev_ok)
        {
            k = (int)(now - S.vbaprev);
            S.lastk = k < 1 ? 1 : (k > KMAX ? KMAX : k);
        }
        S.vbaprev = now;
        S.vbaprev_ok = 1;
        mine = f >= DELAY ? S.lin[f & (RING - 1)] : NEUTRAL;
        other = f >= DELAY ? S.rin[f & (RING - 1)] : NEUTRAL;
        if (S.port == 2)
            set_pads(other, mine);
        else
            set_pads(mine, other);
        k = K0;
        if (f >= DELAY)
        {
            k = S.lk[f & (RING - 1)];
            if (S.rk[f & (RING - 1)] > k)
                k = S.rk[f & (RING - 1)];
        }
        if (PAUSE1 == 0 && PAUSE2 == 0)     /* like the vblank callback: no time while paused */
            R32(VBB) += k;
        if (f % CHK == 0)
            check(f);
        S.n = f + 1;
        return r;
    }
    if (S.lm == 1)
    {
        if (S.cdpoll)
        {
            S.cdseen = 1;               /* not a tick: the pads stay as the last tick left them */
            set_pads(S.lp1, S.lp2);
        }
        else
            lm_tick();
    }
    return r;
}

/* 8004cce8: the CD streaming step's ReadPads, once per frame while a read is in flight. How many
   depends on the drive (a console's CD is slower than the emulator's): not a link-menu tick. */
int th_cdpads(int a0, int a1, int a2, int a3)
{
    int r;
    S.cdpoll = 1;
    r = ReadPads(a0, a1, a2, a3);
    S.cdpoll = 0;
    return r;
}

static int have_remote(int f)
{
    int i = f & (RING - 1);
    return S.rf[i] == (u32)(f + 1) && S.rs[i] == S.S;
}

/* 800268a4: the gameplay loop's ReadPads, the lockstep gate */
int th_gate(int a0, int a1, int a2, int a3)
{
    int f, g, r;
    u32 w0;
    u8 b[8];
    if (S.active && !S.abort)
    {
        f = S.n;
        while (S.sent < f + DELAY)
        {
            g = ++S.sent;
            if (g >= DELAY)
            {
                S.lin[g & (RING - 1)] = S.lastpad;
                S.lk[g & (RING - 1)] = (u8)S.lastk;
                b[0] = S.S;
                put32(b + 1, g);
                b[5] = (u8)S.lastpad;
                b[6] = (u8)(S.lastpad >> 8);
                b[7] = (u8)S.lastk;
                msg_send('I', b, 8);
            }
        }
        w0 = VCOUNT;
        if (f >= DELAY)
            while (!have_remote(f) && !S.abort)
            {
                th_stats[8]++;
                S.stalls++;
                if (!wait_vbl() || (u32)(VCOUNT - w0) > GATE_STUCK)
                {
                    /* peer gone, or present but no longer in this match (it gave up alone, e.g.
                       after not hearing us for a while): still linked, so tell it ('X') */
                    S.abort = f + 1;
                    S.abort_local = present();
                }
            }
    }
    S.ingate = 1;
    r = ReadPads(a0, a1, a2, a3);
    S.ingate = 0;
    return r;
}

/* 8005c374: StartLevel(level, p1 skater) - the match handshake */
int th_startlevel(int level, int sk, int a2, int a3)
{
    u8 S2;
    u8 *c;
    int n;

    service();
    if (!S.lm)
        return StartLevel(level, sk, a2, a3);           /* not a linked game */
    if (!present() || PLAYERS != 2 || !S.role)
    {
        lf_end();
        return StartLevel(level, sk, a2, a3);
    }
    S.lm = 2;                           /* loading and its "press X": local pads */
    S2 = (u8)(S.sess + 1);
    if (S.role == 2)
    {
        u8 b[3];
        b[0] = S2;
        b[1] = R8(P2SK);
        b[2] = R8(VAR2);
        msg_send('H', b, 3);
        while (!(S.cfg_ok && S.cfg_s == S2))
            if (!wait_vbl() || S.quitrx)
            {
                lf_end();
                return StartLevel(level, sk, a2, a3);   /* peer gone: play locally */
            }
        level = S.cfg_level;
        sk = S.cfg_sk;
    }
    else
    {
        while (!(S.hello_ok && S.hello_s == S2))
            if (!wait_vbl() || S.quitrx)
            {
                lf_end();
                return StartLevel(level, sk, a2, a3);
            }
        R32(P2SK) = S.hello_sk;
        R8(VAR2) = S.hello_var;
        c = S.msg;                      /* free: no message spans frames toward the host */
        c[0] = S2;
        c[1] = (u8)level;
        c[2] = (u8)sk;
        n = 3;
        copy(c + n, P2SK, 4);   n += 4;
        copy(c + n, VAR1, 2);   n += 2;
        copy(c + n, MODE, 4);   n += 4;
        copy(c + n, 0x800D1780, 4); n += 4;
        copy(c + n, HORSE, 20); n += 20;
        copy(c + n, SKTAB + SKSIZE * sk, SKSIZE); n += SKSIZE;
        copy(c + n, SKTAB + SKSIZE * R32(P2SK), SKSIZE); n += SKSIZE;
        msg_send('G', c, n);
    }
    S.ready = S2;
    S.cfg_ok = S.hello_ok = 0;
    return StartLevel(level, sk, a2, a3);
}

/* replaces 8002f8f0: rumble for a skater's player. The game shakes the port of the player's number;
   linked, the local pad is always in port 1: it gets the local player's rumble only. */
void th_rumble(int sk, int len, int motor, int val)
{
    int p = R32(sk + 2160);
    if (R32(MODE) == 7)                 /* HORSE: one skater, the players take turns */
        p ^= R32(0x800D179C);
    if (S.lm || S.active)
    {
        if (p != S.role - 1)
            return;
        p = 0;
    }
    if (R32(VIBOPT + 4 * p) && R32(0x800BF318) != 2 && R32(0x800BF3D8) != 2)
        Rumble(p, len & 0xFFFF, motor & 0xFF, val & 0xFF);
}

/* 80027038: the match (80025e00). RETRY calls it again: next session, same configuration. */
int th_match(int a0, int a1, int a2, int a3)
{
    int r;
    service();
    /* ready = the session the last StartLevel handshake opened (sess + 1); every later match
       without a new StartLevel is a RETRY of that same config: sess >= ready (u8, wrap-safe) */
    if (S.lm && present() && PLAYERS == 2 && S.role && S.ready &&
        (S.ready == (u8)(S.sess + 1) || (S.sess && (u8)(S.sess - S.ready) < 128)))
    {
        S.lm = 2;                       /* RETRY comes from the lockstep menus */
        S.sess++;
        S.S = S.sess;
        S.port = S.role;
        S.n = 0;
        S.sent = -1;
        S.vbaprev_ok = 0;
        S.lastk = K0;
        S.checks = S.desync = S.abort = S.abort_local = 0;
        S.stalls = 0;
        for (r = 0; r < NSUM; r++)
            D.lsumf[r] = 0;             /* local sums of an earlier session */
        S.ended = 0;
        S.ingate = 0;
        S.active = 1;
        th_stats[7]++;
        /* a RETRY skips the level setup's SeedRandom, and the GAME OVER panel and menus ran a
           different number of frames on each console: start every session from the same RNG */
        SeedRandom(RNG_SEED);
        virtual_time(1);
    }
    else if (S.lm)
        lf_end();
    r = MatchRun(a0, a1, a2, a3);
    end_session(2);
    return r;
}

/* 80026760 / 80026770: the GAME OVER panel (mode 7 / others) - end of the session */
int th_gameover7(int a0, int a1, int a2, int a3)
{
    end_session(1);
    return GameOver7(a0, a1, a2, a3);
}

int th_gameover(int a0, int a1, int a2, int a3)
{
    end_session(1);
    return GameOverPanel(a0, a1, a2, a3);
}

/* ---------------- main menu: LINK 2 PLAYERS ---------------- */

/* per frame of the waiting screen (a0 = the menu object) */
static void wait_cb(int menu)
{
    u8 b;
    service();
    if (!present() || !S.role)
    {
        S.zn = 0;                       /* nothing promised to a console that is gone */
        return;
    }
    say(S.lw);
    if (S.role == 1)
    {
        if (S.rl && !S.zn && !S.go)
        {
            S.zn = S.rl;                /* pair with the guest's current round */
            /* the menus start their cursors from what the last game picked (a local 2 PLAYERS
               game leaves its skaters, boards and course here): the guest takes the host's, so
               the same pads pick the same things on both. Sent before 'Z', so applied first */
            msg_send('M', (const u8 *)MENUMEM, 12);
            msg_send('Z', &S.zn, 1);
        }
    }
    else if (S.zrx && S.zrx == S.lw && !S.go)
    {
        b = S.zrx;
        msg_send('Y', &b, 1);
        S.go = b;
    }
    if (S.go)
    {
        EXITMENUS = 1;                  /* the menu loop returns 1638 after its next pad read */
        S.exitset = 1;
    }
}

/* the waiting screen; 1 once paired (both consoles then enter the 2 PLAYERS menu) */
static int link_wait(void)
{
    static const char wait_txt[] = "WAITING FOR PLAYER";
    u32 it[1], fl[1];
    int r, cur;

    if (++S.round > 127)
        S.round = 1;
    S.lw = S.round;
    S.zn = S.zrx = S.go = 0;
    for (;;)
    {
        it[0] = (u32)wait_txt;
        fl[0] = 0;
        cur = 0;
        r = MenuRun(it, fl, 1, 0, &cur, wait_cb, 0, 0, 0);
        if (S.exitset)
        {
            EXITMENUS = 0;
            S.exitset = 0;
        }
        if (S.go)
            break;
        if (r == -1)                    /* back (a guest that already answered Y gets our L 0
                                           and drops back to local pads) */
            break;
    }
    S.lw = 0;
    if (!S.go)
    {
        say(0);
        return 0;
    }
    unlock(1);
    lm_start((u8)(S.go | 0x80));
    return 1;
}

/* 8005bc24: leaving the menus through EXITMENUS makes the game start over: it wipes the career in
   memory, then the title screen reads the memory card again. Not when the link dropped. */
void th_newcareer(void)
{
    if (S.dropexit)
        R32(0x800D1CB4) = 0;            /* the title's "read the card" flag, just set */
    else
        ((void (*)(void))0x80010000)();
}

/* replaces 8005e754 (called from 8005e024): the main menu with one more item. a0 is a menu
   path (nibbles, set by the game to come back into a submenu after a match): when nonzero the
   menu returns its first step without showing, and the original codes are dispatched. */
int th_mainmenu(int arg)
{
    static const char link_txt[] = "LINK 2 PLAYERS";
    u32 it[7], fl[7];
    int r, i, pre;

    ReadPads(0, 0, 0, 0);
    if (R8(0x800C0A88) && R8(0x800C0AA8))
        R32(0x800D1D2C) = 1;
    for (;;)
    {
        if (S.dropexit)
        {
            S.dropexit = 0;             /* the link menus unwound to here (link_drop) */
            EXITMENUS = 0;
            arg = 0;
        }
        pre = arg != 0;
        if (!pre && S.lm)
            lf_end();                   /* the main menu is shown: the link flow ends */
        for (i = 0; i < 7; i++)
        {
            fl[i] = 0;
            it[i] = R32(MAINITEMS + 4 * (i < 2 ? i : i - 1));
        }
        it[2] = (u32)link_txt;          /* item 0 stays CAREER MODE: the idle timer keys on it */
        r = MenuRun(it, fl, 7, 0, &arg, MainCB, 0, 0, 0);
        if (r == -1)
            return -1;
        if (!pre && r == 3)
            r = link_wait() ? Menu2(0) : -1;
        else
        {
            if (!pre && r > 3 && r <= 7)
                r--;
            switch (r)
            {
            case 1: r = Menu1(arg); break;
            case 2: r = Menu2(arg); break;
            case 5: r = Menu5(arg); break;
            case 6: r = Menu6(arg); break;
            }
        }
        if (S.dropexit)
            continue;
        if (r != -1)
            return r;
        arg = 0;
    }
}
