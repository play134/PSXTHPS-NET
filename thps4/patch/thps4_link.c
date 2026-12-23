/*
 * thps4_link.c - link-cable (SIO1) 2-player for Tony Hawk's Pro Skater 4 (SLUS-01485).
 *
 * Port of THPS3-NET's thps3_link.c (itself from THPS2-NET / THPS-NET): THPS 4 on the PS1 is the
 * THPS 3 engine; the addresses come from THPS4-NET/tools/datamap.py (THPS 3 -> THPS 4) and
 * port_driver.py generates this file from thps3_link.c (STATUS.md). Linked at 0x800DECC4, over
 * libgpu's FntOpen text pool (800decc4..800e30c4): its only user is a debug screen behind a flag
 * the game never sets. The region is .bss, but the EXE image holds its bytes, so the code ships
 * inside the original EXE; crt0's .bss clear is cut short to keep it. Build: ccpsx -O2 -G0 (the
 * game owns $gp), see build_patch.py.
 *
 * Model (validated first in emulator/probe.lua, see STATUS.md): both consoles run the game's own
 * split-screen 2-player match, in lockstep. Each console's pad is its port 1; the host plays P1,
 * the guest P2. Each console renders only its own player (one full-screen viewport).
 *
 *  link layer   frame := 7E type body crc16 7E (7E/7D escaped as 7D, b^20)
 *               'D' seq payload   reliable byte stream (go-back-N, 15-frame window)
 *               'A' next seq      'P' presence (1 | game tag)   'B' boot id
 *               A boot id change (the other console restarted) resets the stream and the game
 *               state. The lower boot id is the host.
 *  messages     type len16 payload, on the reliable stream:
 *               'I' S f pad k   input of frame f (+ the vblanks the sender's last frame took)
 *               'C' S f sum     consistency check        'X' S f   abort (desync / peer lost)
 *               'H' S           guest at StartGame       'G' S level mode menu-memory: host's
 *               'L' round       waiting on LINK 2 PLAYERS (0 = not)
 *               'Z' round       host: pair now           'Y' round   guest: paired
 *               'M' memory      host's menu memory (skaters, handicaps, level, mode), before Z
 *               'T' E t pad c   link-menu pad of tick t, epoch E, calm flag
 *               'Q'             the peer left the link menus
 *  game         main menu: 2 PLAYER opens a submenu (the game's own 2 PLAYER GAMES screen with
 *                         two items): LINK 2 PLAYERS, and LOCAL, dimmed without a pad in port 2.
 *                         LINK waits for the other console (WAITING FOR PLAYER, same screen);
 *                         the host sends Z for the guest's round, the guest answers Y; both then
 *                         enter the 2 PLAYER GAMES menu.
 *               link menus: from there on each pad read is a lockstep tick (pads delayed LDELAY
 *                         ticks): port 1 = host's pad, port 2 = guest's pad, on both consoles.
 *                         Suspended in StartGame (load, the match, its panels), resumed when it
 *                         returns. The main menu ends them.
 *               StartGame: the guest sends HELLO, the host answers CFG (level, mode, menu
 *                         memory); both seed Rnd2 and load the same level.
 *               match   : 8003d944 is session S (RETRY calls it again: S+1, same config).
 *                         Virtual time (vbB advances K = max(K_A, K_B) per frame, not per vblank),
 *                         one full-screen viewport, inputs delayed by DELAY frames, checksum
 *                         every CHK frames; a mismatch ends the match on both (matchExit = 8,
 *                         QUIT). The post-match panels run inside the match loop: lockstep too.
 */

typedef unsigned char  u8;
typedef unsigned short u16;
typedef unsigned int   u32;

#define R8(a)   (*(volatile u8  *)(a))
#define R16(a)  (*(volatile u16 *)(a))
#define R32(a)  (*(volatile u32 *)(a))

/* ---------------- game (SLUS-01419) ---------------- */
typedef int (*fn4)(int, int, int, int);
#define PadToTable    ((fn4)0x800705DC)   /* raw pad buffers -> table (THPS 3's 8006d0a4) */
#define ReadPads      ((fn4)0x8007087C)
#define StartGame     ((fn4)0x80086E78)   /* (level, mode) */
#define MatchRun      ((fn4)0x800406AC)
#define ScreenLoad    ((fn4)0x80024D74)   /* front-end module: (name, 1) */
#define ScreenRun     ((fn4)0x80024FE8)   /* (name, 0, 0, &result) */
#define MenuItemNew   ((fn4)0x80087608)   /* (obj, value, text, list); obj+8 = 0: dimmed, skipped */
#define SeedRandom    ((void (*)(u32))0x80052680)
#define Rumble        ((fn4)0x80070340)   /* (port, vblanks, motor, strength) */
#define GAMEMODE      0x800D86F0          /* 7 = HORSE: one skater, the players take turns */
#define HORSETURN     0x800D88F4
#define VIBOPT        0x800BF944          /* vibration option, a word per player (800115d4) */
#define PADMENU       0x800C18FC          /* 2: the rumble is off (800663c0) */
#define SK_PLAYER     0x187C              /* skater: its player's number (THPS 3: +0x1894) */
/* unlockables (see unlock) */
#define SKTAB         0x800B9C3C          /* 18 skaters, 0x154 bytes each: +0 available, +4 flags */
#define SKTAB_N       18                  /* (flags 8/0x10: locked; 8002872c unlocks by cheat 3,   */
#define SKTAB_STEP    0x154               /*  through 80028648) */
#define ALLLEVELS     0x800D87C8          /* the game's "all levels" cheat: every level open */
#define SeedRandom2   ((void (*)(u32))0x80079660)
#define RNG_SEED      0x12A6CC58          /* what MatchReset (8003e5b4) seeds with */
#define RNG2_SEED     0x0009F6AD          /* what boot (80071850) seeds Rnd2 with */
#define VSync         ((int (*)(int))0x800A7FE4)
#define VSyncCallback ((void *(*)(void (*)(void)))0x800A5FE8)
#define IntrCallback  ((void *(*)(int, void (*)(void)))0x800A5F88)

#define VCOUNT    R32(0x800D4620)       /* libetc vblank counter */
#define VBA       R32(0x800D8D08)       /* game: +1 per vblank */
#define VBB       0x800D8D0C            /* game timer: +1 per unpaused vblank (virtual in a match) */
#define PAUSE1    R32(0x800D7A08)
#define PAUSE2    R32(0x800D87C0)
#define PLAYERS   R32(0x800D86F8)
#define MATCHEXIT 0x800D87A4            /* the match loop ends when nonzero; 8 = QUIT */
#define RNG       0x800DA32C            /* 3 words */
#define SKOBJ1    R32(0x800D8954)
#define SKOBJ2    R32(0x800D8958)
#define SKSIZE    0x2160                /* new(0x2164) in 8003e9f0, like THPS 3's 0x212c -> 0x2128 */
#define PAD1      0x800C3668            /* the game's pad table: 00 type lo hi, 0x20 per port */
#define PAD2      0x800C3688
#define RAWPAD1   0x800C3624            /* the BIOS's pad 1 buffer (status type lo hi), every vblank */
#define CDSTATE   R32(0x800D8E1C)       /* CD streaming step (80058168), 0 idle */
/* front end */
#define FESTATE   R32(0x800D9F78)       /* 0 main menu, 9 TWO PLAYER GAMES (multisel), ... */
#define FEMODE    0x800D9F80            /* game mode chosen in the front end */
#define FECUR     0x800D9FA4            /* multisel: cursor in, choice out */
#define FELEVEL   0x800D9F84
#define MODLIST   R32(0x800D54BC)       /* loaded front-end modules; +4 = code base */
#define STRTAB    0x800C2B38            /* localized strings, a pointer each */
#define STR_TITLE (STRTAB + 4 * 293)    /* two player games */
#define STR_ITEM0 (STRTAB + 4 * 294)    /* Trick attack */
#define STR_ITEM1 (STRTAB + 4 * 295)    /* Graffiti */
/* menu memory: the menus start their cursors from these (what the last game picked) */
#define MM_SK     0x800BFD04            /* skaters P1/P2 */
#define MM_SK2    0x800C5344            /* skaters again, 12 bytes per player (set on selection) */
#define MM_HC     0x800BF84C            /* handicaps P1/P2 */

/* multisel module (TWO PLAYER GAMES): its item calls, from its base (THPS 2's + 0x7c) */
#define MS_ALLOC0 0x3F0                 /* jal 8003c4d0: alloc of item 0 (Trick attack, 5) */
#define MS_ITEM0  0x40C                 /* jal MenuItemNew, item 0 */
#define MS_ALLOC1 0x418                 /* item 1 (Graffiti, 8) */
#define MS_ITEM1  0x434
#define MS_ALLOC2 0x440                 /* Horse */
#define MS_ALLOC3 0x468                 /* Tag */
#define MS_ALLOC4 0x490                 /* Free Skate */
#define JAL_ALLOC 0x0C00F134
#define JAL_ITEM  0x0C021D82
#define V0_ZERO   0x00001021            /* addu v0,zero,zero: no item */
#define V_LINK    5                     /* item values in the submenu */
#define V_LOCAL   8

/* code patched while a session runs (original, session value) */
#define VT_SITE   0x80052620            /* sw v0,0x3b58(gp): vbB += 1 in the vblank callback */
#define VT_ORIG   0xAF823B58
#define VP_SITE   0x8003DB7C            /* split screen -> one viewport */
#define VP_ORIG   0x8F833660
#define VP_ON     0x00001821
#define CAM_SITE  0x8003DC0C            /* that viewport shows player index 1 (guest) */
#define CAM_ORIG  0x00002821
#define CAM_ON    0x24050001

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
#ifdef DEBUG_DESYNC
#define TXSIZE 512
#else
#define TXSIZE 1024
#endif
#define RXSIZE 256                      /* full: frames are not acked, the peer resends */
#define CHUNK 128
#define WINDOW 15
#define RTO 20
#define PEER_TIMEOUT 300                /* 5 s: the internet path and a PC emulator have hiccups */
#define GATE_STUCK 600                  /* a match: 10 s without the peer's input while it's present */
#define BEACON 30
#define GAME_TAG 13                     /* netbridge GAME_TAGS: 13 = thps4 */

/* ---------------- protocol constants ---------------- */
#define NEUTRAL 0xFFFF
#define BTN_CROSS 0x4000                /* pad bits are active low */
#define DELAY 2
#define KMAX 6
#define K0 3                            /* the split screen runs at 20 fps: 3 vblanks a frame */
#ifdef DEBUG_DESYNC
#define CHK 1                           /* debug: a check every frame */
#else
#define CHK 16
#endif
#define RING 32
#define LDELAY 6                        /* link menus: input delay in ticks (hides the round trip) */
#define TRING 16                        /* > 2 * LDELAY + 1 */
#define CALM 20                         /* link menus: ticks without CD work before pads count */
#define LM_STUCK 600                    /* link menus: vblanks without the peer's tick = lost */
#define NSUM 8                          /* checksums in flight (CHK frames each) */
#define MMSIZE 32                       /* menu memory */
#define CFGMAX 64                       /* the largest message, G: 3 + 32 */

/* ---------------- state ---------------- */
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
    /* front end */
    int prevfe;                         /* the last front-end state before 2 PLAYER GAMES */
    int waiting;                        /* the WAITING FOR PLAYER screen is up */
    int mskind;                         /* multisel patched: 1 submenu, 2 waiting, 0 not */
    u32 mswords[8];
    u32 strsave[3];
    u8 p2real;                          /* a pad really is in port 2 */
    /* link menus */
    int lm;                             /* 0 off, 1 lockstep menus, 2 suspended (StartGame) */
    u8 round, lw, lsent, rl, zn, zrx, go, ep;
    u32 t;
    u16 lp1, lp2;                       /* the pads of the last tick */
    u8 cdpoll, cdseen, calm, quitrx;
    int hello_ok; u8 hello_s;
    int cfg_ok; u8 cfg_s, cfg_level, cfg_mode;
    u8 mm[MMSIZE];                      /* host: the menu memory sent with G */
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
    u32 lsum[NSUM], lsumf[NSUM];
    u32 rsum[NSUM], rsumf[NSUM]; u8 rsums[NSUM];
    u32 tk[TRING]; u16 tp[TRING]; u16 tl[TRING]; u8 ts[TRING], tls[TRING];
    u8 ptype[2], ptset;                 /* the pads' real type bytes (see th_padcopy) */
    int xpulse;                         /* the X pulse when paired */
    u32 latch;                          /* buttons pressed while waiting for the peer */
    u32 keep_all;                       /* unlock(): the player's own values, while linked */
    u32 keep_sk[SKTAB_N][2];
    u8 unl;
    /* buffers */
    u8 msg[CFGMAX];
    u8 outbuf[CHUNK];
    u8 rxring[RXSIZE];
    u8 tx_ring[TXSIZE];
} S;

/* read from the emulator probe: counters and the last result of each session */
u32 th_stats[24];
/* 0 irq, 1 data frames ok, 2 bad crc, 3 frames sent, 4 retransmits, 5 line errors,
   6 sends dropped, 7 sessions, 8 stall loops, 9 checks, 10 desync frame+1, 11 last end
   (1 match end 2 abort 3 desync 4 lost), 12 frames of last session, 13 resets, 14 msgs rx, 15 role,
   16 link-menu drops, 17 why (1 peer gone 2 not linked 3 left 4 Q 5 stuck), 18 its tick,
   19 vblanks since the peer's last frame then, 20 bytes received, 21 most in one IRQ,
   22 link-menu ticks whose press was dropped (not calm), 23 ticks that applied a press */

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

static int pad_ok(u8 type)
{
    return type == 0x41 || type == 0x73;
}

/* the menus' memory, 32 bytes: skaters (two copies), handicaps, level, mode */
static void mm_get(u8 *p)
{
    put32(p, R32(MM_SK));       put32(p + 4, R32(MM_SK + 4));
    put32(p + 8, R32(MM_SK2));  put32(p + 12, R32(MM_SK2 + 12));
    put32(p + 16, R32(MM_HC));  put32(p + 20, R32(MM_HC + 4));
    put32(p + 24, R32(FELEVEL)); put32(p + 28, R32(FEMODE));
}

static void mm_set(const u8 *p)
{
    R32(MM_SK) = get32(p);       R32(MM_SK + 4) = get32(p + 4);
    R32(MM_SK2) = get32(p + 8);  R32(MM_SK2 + 12) = get32(p + 12);
    R32(MM_HC) = get32(p + 16);  R32(MM_HC + 4) = get32(p + 20);
    R32(FELEVEL) = get32(p + 24); R32(FEMODE) = get32(p + 28);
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
        S.rxring[S.tw] = b;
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
    u32 k = 0;
    th_stats[0]++;
    SIO1_CTRL = S.ctrl | CT_ACK;
    while (SIO1_STAT & ST_RXNE)
    {
        rx_byte(SIO1_DATA);
        k++;
    }
    th_stats[20] += k;
    if (k > th_stats[21])
        th_stats[21] = k;
    /* receive queue drained: say so by toggling DTR (written by tx_pump below). PCSX-Redux
       reports every CTRL write to its SIO1 peer, and THPS3-NET/tools/sio1pb.py sends the next
       <= 8 bytes only then, so its queue never holds the > 8 bytes it throws away. Nothing
       reads DTR on a real PS1 (bridge or link cable) */
    if (k)
        S.ctrl ^= CT_DTR;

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

/* replaces the game's VSyncCallback(8004f3b4) at boot (8006e3e4) */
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
    S.prevfe = -1;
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

/* wait for the next vblank or new received data, with interrupts on. A loop of tx_kick (interrupts
   off most of the time) left the SIO1 IRQ waiting long enough for the emulator's receive queue to
   overflow (up to 117 bytes in one IRQ). The ISR takes the bytes and the vblank callback sends. */
static void spin(void)
{
    u32 v = VCOUNT, w = S.rxw, n = 0;
    while (VCOUNT == v && S.rxw == w && ++n < 4000000)
        ;
    /* the game reads no pad while we wait: keep what was pressed, or a short press is lost */
    if (R8(RAWPAD1) == 0 && pad_ok(R8(RAWPAD1 + 1)))
        S.latch |= (u16)~(R8(RAWPAD1 + 2) | (R8(RAWPAD1 + 3) << 8));
}

/* the local pad for the next tick or frame: what is held now plus what was pressed meanwhile */
static u16 take_pad(void)
{
    u16 p = S.lastpad & (u16)~S.latch;
    S.latch = 0;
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
        spin();                         /* acks come in the ISR */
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
    u8 *b = S.outbuf;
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
    R32(VT_SITE) = on ? 0 : VT_ORIG;
    R32(VP_SITE) = on ? VP_ON : VP_ORIG;
    /* HORSE has one skater (index 0) that the players take turns with: both consoles show it */
    R32(CAM_SITE) = (on && S.role == 2 && R32(GAMEMODE) != 7) ? CAM_ON : CAM_ORIG;
    flush_cache();
}

/* RNG and both skaters. Skipped: per-console fields (+0 "not drawn" flag; +0xe8/+0xec/+0xf0, set
   only for the skater a console shows: a pointer there and 0 on the other console; +0x1c78..+0x1c84
   voice handles; +0x1d1a, stack garbage) and anything that looks like a RAM pointer (allocation order
   may differ). THPS 3's skater is THPS 2's + 0x348 from +0x1000 on (STATUS.md). */
#ifdef DEBUG_SUMS
/* debug: per check, frame + 1 and 32 partial sums: [1 + k*8 + c] skater k's eighth c,
   [17 + k*8 + m] skater k's words with (offset / 4) % 8 == m. Read from RAM after the freeze. */
u32 th_dbg[4][33];
#endif

static u32 state_sum(int f)
{
    u32 s = 0, o, w;
    int i, k;
#ifdef DEBUG_SUMS
    u32 *d = th_dbg[f & 3];
    for (i = 0; i < 33; i++)
        d[i] = 0;
    d[0] = f + 1;
#endif
    for (i = 0; i < 12; i += 4)
        s = s * 31 + R32(RNG + i);
    for (k = 0; k < 2; k++)
    {
        o = k ? SKOBJ2 : SKOBJ1;
        if (!o)
            continue;
        for (i = 4; i < SKSIZE; i += 4)
        {
            /* +0x1ca8..+0x1cb4: sound voice handles (80056510 returns them, 80056f78 stops
               them): which SPU voice was free differs between a real PS1 and an emulator */
            if (i == 0xE8 || i == 0xEC || i == 0xF0 || (i >= 0x1CA8 && i <= 0x1CB4))
                continue;
            w = R32(o + i);
            if ((w & 0xFFE00000) == 0x80000000)
                continue;
            if (i == 0x1D48)
                w &= 0xFFFF;            /* +0x1d4a: the pad of an SVECTOR copied from the stack
                                           (80019d48): whatever the stack held, per console */
            s = s * 31 + w;
#ifdef DEBUG_SUMS
            d[1 + k * 8 + i * 8 / SKSIZE] = d[1 + k * 8 + i * 8 / SKSIZE] * 31 + w;
            d[17 + k * 8 + ((i >> 2) & 7)] = d[17 + k * 8 + ((i >> 2) & 7)] * 31 + w;
#endif
        }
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

/* Everything unlocked while linked, the player's own values back afterwards: both consoles then
   offer the same skaters (secret ones too) and every level, whatever their memory cards hold.
   The cheat flag ALLLEVELS opens every level (80026200, 800262dc, 80026400). A skater is offered
   when its table word +0 is set; unlocking (800276a4) sets it and clears flags 8/0x10. The game
   only ever unlocks (front-end start, career load: 80027788), so putting the old words back when
   the link flow ends is safe. */
static void unlock(int on)
{
    int i;
    u32 a;
    if (S.unl == on)
        return;
    S.unl = (u8)on;
    if (on)
        S.keep_all = R32(ALLLEVELS);
    R32(ALLLEVELS) = on ? 1 : S.keep_all;
    for (i = 0, a = SKTAB; i < SKTAB_N; i++, a += SKTAB_STEP)
    {
        if (on)
        {
            S.keep_sk[i][0] = R32(a);
            S.keep_sk[i][1] = R32(a + 4);
            if (!R32(a))
            {
                R32(a) = 1;
                R32(a + 4) &= ~0x18u;
            }
        }
        else
        {
            R32(a) = S.keep_sk[i][0];
            R32(a + 4) = S.keep_sk[i][1];
        }
    }
}

/* (re)start the lockstep menus at tick 0 of epoch ep. The ring is not cleared: the peer's first
   ticks may already be in it. Stale entries can't match, because consecutive runs never share an
   epoch: pairing uses 0x80 | round (the guest's rounds count 1..127), a StartGame return ep + 1 in
   0..127. */
static void lm_start(u8 ep)
{
    S.ep = ep;
    S.t = 0;
    S.lm = 1;
    unlock(1);
    S.calm = S.cdseen = S.quitrx = 0;
    S.lp1 = S.lp2 = NEUTRAL;
    S.latch = 0;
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
    if (why == 4)
        lf_end();                       /* peer lost: local from here */
}

/* consistency failure or lost peer: tell the other side, leave lockstep, and end the match the
   way QUIT does (the match loop leaves when matchExit != 0) */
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
    R32(MATCHEXIT) = 8;
    set_pads(NEUTRAL, NEUTRAL);
}

static void compare(void)
{
    int i;
    for (i = 0; i < NSUM; i++)
        if (S.lsumf[i] && S.rsumf[i] == S.lsumf[i] && S.rsums[i] == S.S)
        {
            S.checks++;
            th_stats[9]++;
            if (S.lsum[i] != S.rsum[i] && !S.desync)
            {
                S.desync = (int)S.lsumf[i];         /* frame + 1 */
                th_stats[10] = S.desync;
#ifndef DEBUG_DESYNC
                S.abort = S.desync;
                S.abort_local = 1;
#endif
            }
            S.lsumf[i] = 0;
            S.rsumf[i] = 0;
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
        S.rsums[i] = p[0];
        S.rsumf[i] = f + 1;
        S.rsum[i] = get32(p + 5);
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
        S.tk[i] = ((u32)p[0] << 24) | ((f + 1) & 0xFFFFFF);
        S.tp[i] = (u16)(p[5] | (p[6] << 8));
        S.ts[i] = n > 7 ? p[7] : 1;
        break;
    case 'Q':                           /* the peer left the link menus (lost us or got stuck) */
        S.quitrx = 1;
        break;
    case 'L':
        S.rl = p[0];
        if (!p[0])
            S.zn = 0;                   /* the guest left the waiting screen */
        break;
    case 'M':                           /* host's menu memory (see waiting_tick) */
        if (S.role == 2 && n == MMSIZE)
            mm_set(p);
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
        S.hello_s = p[0];
        S.hello_ok = 1;
        break;
    case 'G':                           /* the guest waits in StartGame: apply at once */
        if (n == 3 + MMSIZE && S.role == 2)
        {
            S.cfg_s = p[0];
            S.cfg_level = p[1];
            S.cfg_mode = p[2];
            mm_set(p + 3);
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
        c = S.rxring[S.rxr];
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

/* wait for the next vblank or new data while servicing the link; 0 once the peer is gone */
static int wait_vbl(void)
{
    service();
    spin();
    service();
    return present();
}

/* the link fell (or the peer stopped ticking) inside the link menus: tell the peer and leave the
   link flow. The menus stay where they are, with local pads (TRIANGLE backs out of them). */
static void link_drop(int why)
{
    u8 b = 0;
    th_stats[16]++;
    th_stats[17] = why;
    th_stats[18] = S.t;
    th_stats[19] = VCOUNT - S.last_rx_vbl;
    msg_send('Q', &b, 1);
    lf_end();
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
    int i = t & (TRING - 1), r;

    if (S.quitrx)
    {
        link_drop(4);
        return;
    }
    if (S.cdseen || CDSTATE)
        S.calm = S.cdseen = 0;
    else if (S.calm < CALM)
        S.calm++;
    mine = take_pad();
    S.tl[g & (TRING - 1)] = mine;
    S.tls[g & (TRING - 1)] = b[7] = S.calm >= CALM;
    b[0] = S.ep;
    put32(b + 1, g);
    b[5] = (u8)mine;
    b[6] = (u8)(mine >> 8);
    mine = NEUTRAL;
    msg_send('T', b, 8);
    if (t >= LDELAY)
    {
        w0 = VCOUNT;
        while (S.tk[i] != (((u32)S.ep << 24) | ((t + 1) & 0xFFFFFF)))
        {
            th_stats[8]++;
            r = !wait_vbl() ? 1 : !S.rl ? 2 : S.lm != 1 ? 3 : S.quitrx ? 4 :
                (u32)(VCOUNT - w0) > LM_STUCK ? 5 : 0;
            if (r)
            {
                link_drop(r);               /* peer gone, stuck or out of the link flow */
                return;
            }
        }
        if (S.tls[i] && S.ts[i])
        {
            mine = S.tl[i];
            other = S.tp[i];
            if ((mine & other) != NEUTRAL)
                th_stats[23]++;
        }
        else if ((S.tl[i] & S.tp[i]) != NEUTRAL)
            th_stats[22]++;             /* a press dropped: a console was not calm */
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
    S.lsum[i] = state_sum(f);
    S.lsumf[i] = f + 1;
    b[0] = S.S;
    put32(b + 1, f);
    put32(b + 5, S.lsum[i]);
    msg_send('C', b, 9);
    compare();
}

/* per pad read of the WAITING FOR PLAYER screen: the pairing handshake */
static void waiting_tick(void)
{
    u8 b;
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
            /* the menus start their cursors from what the last game picked: the guest takes the
               host's, so the same pads pick the same things on both. Sent before 'Z', so
               applied first */
            mm_get(S.mm);
            msg_send('M', S.mm, MMSIZE);
            msg_send('Z', &S.zn, 1);
        }
    }
    else if (S.zrx && S.zrx == S.lw && !S.go)
    {
        b = S.zrx;
        msg_send('Y', &b, 1);
        S.go = b;
    }
}

/* ---------------- hooks ---------------- */

/* 8006d3e8: ReadPads' copy of the raw pad buffers into the game's table (every pad read) */
int th_padcopy(int a0, int a1, int a2, int a3)
{
    int r, f, k, fe;
    u16 mine, other;
    u32 now;

    /* set_pads writes type 41 (digital) into the game's pad table, the same on both consoles.
       The copy restarts the pad when the table's type differs from the pad's own (THPS 1:
       80070e5c), so with a DualShock (73) it did that on every read and the pad never answered
       on a real console. Put the real type back before the copy. */
    if (S.ptset)
    {
        R8(PAD1 + 1) = S.ptype[0];
        R8(PAD2 + 1) = S.ptype[1];
    }
    r = PadToTable(a0, a1, a2, a3);
    S.ptype[0] = R8(PAD1 + 1);
    S.ptype[1] = R8(PAD2 + 1);
    S.ptset = 1;
    S.p2real = (u8)(R8(PAD2) == 0 && pad_ok(S.ptype[1]));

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
#ifdef FREEZE_AT
        if (f == FREEZE_AT)             /* debug: hold the match here to compare both consoles */
            for (;;)
                wait_vbl();
#endif
#ifdef DEBUG_DESYNC
        if (S.desync && f == S.desync - 1 + 3)  /* debug: both stop 3 frames after the first bad sum */
        {
            /* and send the frozen state to the peer: messages it skips (longer than CFGMAX), but
               the bridge or sio1pb dump on the far side keeps them (tools/desync_cap.py) */
            /* one side at a time: a sender waiting for acks does not drain its own receive
               ring, so both sending at once stall each other. The guest waits 45 s */
            u32 t0 = VCOUNT;
            while (S.role == 2 && (u32)(VCOUNT - t0) < 2700)
                wait_vbl();
            msg_send('U', (const u8 *)RNG, 12);
            msg_send('V', (const u8 *)SKOBJ1, SKSIZE);
            msg_send('W', (const u8 *)SKOBJ2, SKSIZE);
            for (;;)
                wait_vbl();
        }
#endif
        S.n = f + 1;
        return r;
    }

    fe = (int)FESTATE;
    if (fe != 9)
        S.prevfe = fe;
    if (S.waiting)
    {
        /* WAITING FOR PLAYER: X is ours. Once paired, hold it down: the screen takes it and
           returns; before that the player's X does nothing (TRIANGLE still backs out). */
        waiting_tick();
        /* a pulse, not a held button: X held from before the screen took input is no press */
        if (S.go && (++S.xpulse & 4))
            R8(PAD1 + 3) &= (u8)~(BTN_CROSS >> 8);
        else
            R8(PAD1 + 3) |= (u8)(BTN_CROSS >> 8);
        return r;
    }
    if (S.lm == 1)
    {
        if (fe == 0 && !S.cdpoll)
        {
            lf_end();                   /* back at the main menu: the link flow ends */
            return r;
        }
        if (S.cdpoll)
        {
            S.cdseen = 1;               /* not a tick: the pads stay as the last tick left them */
            set_pads(S.lp1, S.lp2);
        }
        else
            lm_tick();
        return r;
    }
    if (!S.lm && fe == 0 && !S.p2real)
    {
        /* main menu: 2 PLAYER needs a pad in port 2 (the menu dims it without one). It now opens
           the LINK / LOCAL submenu, so it is always there: show port 2 as an idle pad. */
        R8(PAD2) = 0; R8(PAD2 + 1) = 0x41; R8(PAD2 + 2) = 0xFF; R8(PAD2 + 3) = 0xFF;
    }
    return r;
}

/* 80055020: the CD streaming step's ReadPads, once per frame while a read is in flight. How many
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

/* 8003c82c: the gameplay loop's ReadPads (FrameInput), the lockstep gate */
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
                u16 p = take_pad();
                S.lin[g & (RING - 1)] = p;
                S.lk[g & (RING - 1)] = (u8)S.lastk;
                b[0] = S.S;
                put32(b + 1, g);
                b[5] = (u8)p;
                b[6] = (u8)(p >> 8);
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
                /* the first frame waits for the other console's "PRESS X" for as long as it is
                   there; later frames give up after GATE_STUCK */
                if (!wait_vbl() || (f > DELAY && (u32)(VCOUNT - w0) > GATE_STUCK))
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

/* 800841a4: StartGame(level, mode) - the match handshake; returns after the last match */
int th_startgame(int level, int mode, int a2, int a3)
{
    u8 S2;
    u8 *c;
    int r;

    service();
    if (!S.lm)
        return StartGame(level, mode, a2, a3);          /* not a linked game */
    if (!present() || !S.role)
    {
        lf_end();
        return StartGame(level, mode, a2, a3);
    }
    S.lm = 2;                           /* loading, matches, their panels: lockstep sessions */
    S2 = (u8)(S.sess + 1);
    if (S.role == 2)
    {
        msg_send('H', &S2, 1);
        while (!(S.cfg_ok && S.cfg_s == S2))
            if (!wait_vbl() || S.quitrx)
            {
                lf_end();
                return StartGame(level, mode, a2, a3);  /* peer gone: play locally */
            }
        level = S.cfg_level;
        mode = S.cfg_mode;
    }
    else
    {
        while (!(S.hello_ok && S.hello_s == S2))
            if (!wait_vbl() || S.quitrx)
            {
                lf_end();
                return StartGame(level, mode, a2, a3);
            }
        c = S.msg;                      /* free: no message spans frames toward the host */
        c[0] = S2;
        c[1] = (u8)level;
        c[2] = (u8)mode;
        mm_get(c + 3);
        msg_send('G', c, 3 + MMSIZE);
    }
    S.ready = S2;
    S.cfg_ok = S.hello_ok = 0;
    /* the level load shuffles with Rnd2 (80022854), whose state each console's own history left */
    SeedRandom2(RNG2_SEED);
    r = StartGame(level, mode, a2, a3);
    service();
    if (S.lm == 2 && present())
        lm_start((u8)((S.ep + 1) & 0x7F));  /* back in the front end: lockstep menus */
    else
        lf_end();
    return r;
}

/* replaces 800115d4 (its 9 calls): rumble for a skater's player. The game shakes the port of the
   player's number; linked, the local pad is always in port 1: it gets the local player's only */
void th_rumble(int sk, int len, int motor, int val)
{
    int p = R32(sk + SK_PLAYER);
    if (R32(GAMEMODE) == 7)
        p ^= R32(HORSETURN);
    if (S.lm || S.active)
    {
        if (p != S.role - 1)
            return;
        p = 0;
    }
    if (R32(VIBOPT + 4 * p) && R32(PADMENU) != 2)
        Rumble(p, len & 0xFFFF, motor & 0xFF, val & 0xFF);
}

/* 8004102c: the match (800406ac). RETRY calls it again: next session, same configuration. */
int th_match(int a0, int a1, int a2, int a3)
{
    int r;
    service();
    /* ready = the session the last StartGame handshake opened (sess + 1); every later match
       without a new StartGame is a RETRY of that same config: sess >= ready (u8, wrap-safe) */
    if (S.lm == 2 && present() && PLAYERS == 2 && S.role && S.ready &&
        (S.ready == (u8)(S.sess + 1) || (S.sess && (u8)(S.sess - S.ready) < 128)))
    {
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
            S.lsumf[r] = 0;             /* local sums of an earlier session */
        S.ended = 0;
        S.ingate = 0;
        S.latch = 0;
        S.active = 1;
        th_stats[7]++;
        th_stats[11] = 0;               /* how this session ended: not yet */
        /* MatchReset seeds it too; a RETRY must start from the same RNG on both */
        SeedRandom(RNG_SEED);
        virtual_time(1);
    }
    else if (S.lm)
        lf_end();
    r = MatchRun(a0, a1, a2, a3);
    end_session(S.abort ? 2 : 1);
    return r;
}

/* ---------------- front end: 2 PLAYER -> LINK 2 PLAYERS / LOCAL ---------------- */

/* replaces the second item's MenuItemNew in the submenu: LOCAL is dimmed (and skipped by the
   cursor) without a pad in port 2 */
int th_mkitem(int obj, int value, int text, int list)
{
    int r = MenuItemNew(obj, value, text, list);
    if (S.mskind == 1 && value == V_LOCAL && !S.p2real)
        R32(r + 8) = 0;
    return r;
}

static u32 ms_base(void)
{
    u32 m = MODLIST;
    return m ? R32(m + 4) : 0;
}

/* turn the loaded multisel into the submenu (kind 1: title "2 PLAYER", LINK 2 PLAYERS, LOCAL) or
   the waiting screen (kind 2: title "LINK 2 PLAYERS", WAITING FOR PLAYER). Its items are made in
   ScreenRun, so the code can still change here. 0 if the module is not the expected one. */
static int ms_patch(int kind)
{
    static const char t_2p[] = "TWO PLAYER";
    static const char t_link[] = "LINK 2 PLAYERS";
    static const char t_local[] = "LOCAL";
    static const char t_wait[] = "WAITING FOR PLAYER";
    static const u16 offs[7] = { MS_ALLOC0, MS_ITEM0, MS_ALLOC1, MS_ITEM1, MS_ALLOC2, MS_ALLOC3, MS_ALLOC4 };
    static const u32 want[7] = { JAL_ALLOC, JAL_ITEM, JAL_ALLOC, JAL_ITEM, JAL_ALLOC, JAL_ALLOC, JAL_ALLOC };
    u32 base = ms_base();
    int i;
    if (!base)
        return 0;
    for (i = 0; i < 7; i++)
        if (R32(base + offs[i]) != want[i])
            return 0;
    S.strsave[0] = R32(STR_TITLE);
    S.strsave[1] = R32(STR_ITEM0);
    S.strsave[2] = R32(STR_ITEM1);
    R32(STR_TITLE) = (u32)(kind == 1 ? t_2p : t_link);
    R32(STR_ITEM0) = (u32)(kind == 1 ? t_link : t_wait);
    R32(STR_ITEM1) = (u32)t_local;
    R32(base + MS_ALLOC2) = V0_ZERO;
    R32(base + MS_ALLOC3) = V0_ZERO;
    R32(base + MS_ALLOC4) = V0_ZERO;
    if (kind == 1)
        R32(base + MS_ITEM1) = 0x0C000000 | (((u32)th_mkitem >> 2) & 0x3FFFFFF);
    else
        R32(base + MS_ALLOC1) = V0_ZERO;
    flush_cache();
    S.mskind = kind;
    S.mswords[0] = base;
    return 1;
}

static void ms_unpatch(void)
{
    u32 base = S.mswords[0];
    if (!S.mskind)
        return;
    R32(base + MS_ALLOC1) = JAL_ALLOC;
    R32(base + MS_ITEM1) = JAL_ITEM;
    R32(base + MS_ALLOC2) = JAL_ALLOC;
    R32(base + MS_ALLOC3) = JAL_ALLOC;
    R32(base + MS_ALLOC4) = JAL_ALLOC;
    flush_cache();
    R32(STR_TITLE) = S.strsave[0];
    R32(STR_ITEM0) = S.strsave[1];
    R32(STR_ITEM1) = S.strsave[2];
    S.mskind = 0;
}

/* the waiting screen; 1 once paired (both consoles then enter 2 PLAYER GAMES) */
static int link_wait(int a0, int a1, int a2, int *res)
{
    if (++S.round > 127)
        S.round = 1;
    S.lw = S.round;
    S.zn = S.zrx = S.go = 0;
    if (!ms_patch(2))
        return 0;
    R32(FECUR) = V_LINK;
    S.waiting = 1;
    ScreenRun(a0, a1, a2, (int)res);
    S.waiting = 0;
    ms_unpatch();
    S.lw = 0;
    if (!S.go)
    {
        say(0);
        return 0;
    }
    lm_start((u8)(S.go | 0x80));
    return 1;
}

/* 800842a0: ScreenRun of the TWO PLAYER GAMES screen (front-end state 9). Coming from the main
   menu, first the submenu: LINK 2 PLAYERS (pair, then this screen in lockstep) or LOCAL. */
int th_multirun(int a0, int a1, int a2, int a3)
{
    int *res = (int *)a3;
    int r, cur;
    if (S.lm || S.prevfe != 0)
        return ScreenRun(a0, a1, a2, a3);
    cur = (int)R32(FECUR);
    for (;;)
    {
        if (!ms_patch(1))
            break;                      /* not the module we know: the game's own screen */
        R32(FECUR) = V_LINK;
        r = ScreenRun(a0, a1, a2, a3);
        ms_unpatch();
        if (*res == -1)
        {
            R32(FECUR) = cur;
            return r;                   /* back to the main menu */
        }
        if (R32(FECUR) == V_LOCAL)
            break;
        if (link_wait(a0, a1, a2, res))
        {
            cur = (int)R32(FEMODE);     /* the host's (menu memory) */
            break;
        }
    }
    S.prevfe = 9;
    R32(FECUR) = cur;
    return ScreenRun(a0, a1, a2, a3);
}
