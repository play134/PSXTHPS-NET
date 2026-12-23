"""Make patch/thps4_link.c from THPS3-NET/patch/thps3_link.c: THPS 3 -> THPS 4 addresses.

Usage: python -I port_driver.py
Every replacement must hit exactly the expected number of times (else it stops).
"""
from pathlib import Path
SRC = Path(r"Z:\Claude\THPS3-NET\patch\thps3_link.c")
DST = Path(__file__).resolve().parent.parent / "patch" / "thps4_link.c"
R = [  # (old, new, count)
    ("0x8006D0A4)   /* raw pad buffers -> table (THPS 2's 8006b6d8) */", "0x800705DC)   /* raw pad buffers -> table (THPS 3's 8006d0a4) */", 1),
    ("((fn4)0x8006D344)", "((fn4)0x8007087C)", 1),
    ("((fn4)0x8008477C)", "((fn4)0x80086E78)", 1),
    ("((fn4)0x8003D944)", "((fn4)0x800406AC)", 1),
    ("((fn4)0x800238CC)", "((fn4)0x80024D74)", 1),
    ("((fn4)0x80023B40)", "((fn4)0x80024FE8)", 1),
    ("((fn4)0x80084F2C)", "((fn4)0x80087608)", 1),
    ("((void (*)(u32))0x8004F46C)", "((void (*)(u32))0x80052680)", 1),
    ("((fn4)0x8006CE08)", "((fn4)0x80070340)", 1),
    ("0x800D635C          /* 7 = HORSE", "0x800D86F0          /* 7 = HORSE", 1),
    ("#define HORSETURN     0x800D6570", "#define HORSETURN     0x800D88F4", 1),
    ("0x800BCA84          /* vibration option, a word per player (80011558) */", "0x800BF944          /* vibration option, a word per player (800115d4) */", 1),
    ("0x800BF454          /* 2: the rumble is off (80062fd4) */", "0x800C18FC          /* 2: the rumble is off (800663c0) */", 1),
    ("0x1894              /* skater: its player's number (THPS 2: +0x1568) */", "0x187C              /* skater: its player's number (THPS 3: +0x1894) */", 1),
    ("#define SKTAB         0x800B7BD8", "#define SKTAB         0x800B9C3C", 1),
    ("(flags 8/0x10: locked; 80027788 unlocks by cheat 0 / */", "(flags 8/0x10: locked; 8002872c unlocks by cheat 3,   */", 1),
    ("/*  SECRETS bit 2, through 800276a4) */", "/*  through 80028648) */", 1),
    ("#define ALLLEVELS     0x800D6434", "#define ALLLEVELS     0x800D87C8", 1),
    ("((void (*)(u32))0x80076244)", "((void (*)(u32))0x80079660)", 1),
    ("/* what MatchReset (8003bab0) seeds with */", "/* what MatchReset (8003e5b4) seeds with */", 1),
    ("/* what boot (8006e400) seeds Rnd2 with */", "/* what boot (80071850) seeds Rnd2 with */", 1),
    ("((int (*)(int))0x800A57C0)", "((int (*)(int))0x800A7FE4)", 1),
    ("((void *(*)(void (*)(void)))0x800A37C4)", "((void *(*)(void (*)(void)))0x800A5FE8)", 1),
    ("((void *(*)(int, void (*)(void)))0x800A3764)", "((void *(*)(int, void (*)(void)))0x800A5F88)", 1),
    ("R32(0x800D2144)", "R32(0x800D4620)", 1),
    ("R32(0x800D730C)", "R32(0x800D8D08)", 1),
    ("#define VBB       0x800D7310", "#define VBB       0x800D8D0C", 1),
    ("R32(0x800D56A8)", "R32(0x800D7A08)", 1),
    ("R32(0x800D642C)", "R32(0x800D87C0)", 1),
    ("R32(0x800D6364)", "R32(0x800D86F8)", 1),
    ("#define MATCHEXIT 0x800D6410", "#define MATCHEXIT 0x800D87A4", 1),
    ("#define RNG       0x800D88E0", "#define RNG       0x800DA32C", 1),
    ("R32(0x800D65D0)", "R32(0x800D8954)", 1),
    ("R32(0x800D65D4)", "R32(0x800D8958)", 1),
    ("0x2128                /* heap block header 0x21281 (THPS 2: 0x1de0) */", "0x2160                /* new(0x2164) in 8003e9f0, like THPS 3's 0x212c -> 0x2128 */", 1),
    ("#define PAD1      0x800C1194", "#define PAD1      0x800C3668", 1),
    ("#define PAD2      0x800C11B4", "#define PAD2      0x800C3688", 1),
    ("#define RAWPAD1   0x800C1150", "#define RAWPAD1   0x800C3624", 1),
    ("R32(0x800D7420)       /* CD streaming step (80054f50), 0 idle */", "R32(0x800D8E1C)       /* CD streaming step (80058168), 0 idle */", 1),
    ("R32(0x800D8560)", "R32(0x800D9F78)", 1),
    ("#define FEMODE    0x800D8568", "#define FEMODE    0x800D9F80", 1),
    ("#define FECUR     0x800D858C", "#define FECUR     0x800D9FA4", 1),
    ("#define FELEVEL   0x800D856C", "#define FELEVEL   0x800D9F84", 1),
    ("R32(0x800D2FEC)", "R32(0x800D54BC)", 1),
    ("0x800C067C            /* localized strings, a pointer each (511) */", "0x800C2B38            /* localized strings, a pointer each */", 1),
    ("(STRTAB + 4 * 302)", "(STRTAB + 4 * 293)", 1),
    ("(STRTAB + 4 * 303)", "(STRTAB + 4 * 294)", 1),
    ("(STRTAB + 4 * 304)", "(STRTAB + 4 * 295)", 1),
    ("#define MM_SK     0x800BCDF0", "#define MM_SK     0x800BFD04", 1),
    ("#define MM_SK2    0x800C2E48", "#define MM_SK2    0x800C5344", 1),
    ("#define MM_HC     0x800BC98C", "#define MM_HC     0x800BF84C", 1),
    ("/* jal 80039e88: alloc of item 0", "/* jal 8003c4d0: alloc of item 0", 1),
    ("#define JAL_ALLOC 0x0C00E7A2", "#define JAL_ALLOC 0x0C00F134", 1),
    ("#define JAL_ITEM  0x0C0213CB", "#define JAL_ITEM  0x0C021D82", 1),
    ("#define VT_SITE   0x8004F40C            /* sw v0,0x4640(gp)", "#define VT_SITE   0x80052620            /* sw v0,0x3b58(gp)", 1),
    ("#define VT_ORIG   0xAF824640", "#define VT_ORIG   0xAF823B58", 1),
    ("#define VP_SITE   0x8003B3C8", "#define VP_SITE   0x8003DB7C", 1),
    ("#define VP_ORIG   0x8F8337AC", "#define VP_ORIG   0x8F833660", 1),
    ("#define CAM_SITE  0x8003B458", "#define CAM_SITE  0x8003DC0C", 1),
    ("#define GAME_TAG 12                     /* netbridge GAME_TAGS: 12 = thps3 */", "#define GAME_TAG 13                     /* netbridge GAME_TAGS: 13 = thps4 */", 1),
    ("(i >= 0x1C78 && i <= 0x1C84)", "(i >= 0x1CA8 && i <= 0x1CB4)", 1),
    ("/* +0x1c78..+0x1c84: sound voice handles (800532f8 returns them, 80053d60 stops", "/* +0x1ca8..+0x1cb4: sound voice handles (80056510 returns them, 80056f78 stops", 1),
    ("if (i == 0x1D18)", "if (i == 0x1D48)", 1),
    ("/* +0x1d1a: the pad of an SVECTOR copied from the stack", "/* +0x1d4a: the pad of an SVECTOR copied from the stack", 1),
    ("(80019104): whatever", "(80019d48): whatever", 1),
    ("/* replaces 80011558 (its 9 calls)", "/* replaces 800115d4 (its 9 calls)", 1),
    ("/* 8003e314: the match (8003d944).", "/* 8004102c: the match (800406ac).", 1),
]
t = SRC.read_text(encoding="latin-1")
for old, new, n in R:
    c = t.count(old)
    if c != n:
        raise SystemExit("%d x %r (want %d)" % (c, old, n))
    t = t.replace(old, new)
head_old = t[:t.index("typedef unsigned char")]
head_new = """/*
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
""" + head_old[head_old.index(" * Model ("):]
t = head_new + t[len(head_old):]
for left in ("0x800D", "0x800C", "0x800B"):
    pass
DST.write_text(t, encoding="latin-1")
print("wrote", DST)
