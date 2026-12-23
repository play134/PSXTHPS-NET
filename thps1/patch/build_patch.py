#!/usr/bin/env python3
"""
build_patch.py - put the link driver (thps_link.c) into Tony Hawk's Pro Skater (SLUS_008.60).

  python -I build_patch.py ORIG_EXE OUT_EXE

Needs thps.bin / thps.map from:
  ccpsx -O2 -G0 -c -o thps_link.obj thps_link.c
  psylink /p /m /c /q @thps.lnk,thps.bin,thps.sym,thps.map

The driver lives in libgpu's FntPrint text buffers (800d78a0..800dbca0, inside .bss but
present as zeros in the EXE image). The output EXE has the same size as the original, so it
can replace the file on the disc in place (Z:\\Claude\\DUKE-NET\\tools\\inject_exe.py).
"""
import argparse, os, re, struct

HERE = os.path.dirname(os.path.abspath(__file__))
REGION = (0x800D78A0, 0x800DBCA0)
SHA1_ORIG = "91f58d6bf98dad0d5dbf04536b687776bfbd743b"

# call sites: replacement symbol -> (original target, [jal sites])
SITES = {
    "th_padcopy":       (0x80070D10, [0x80071098]),
    "th_gate":          (0x80070FF4, [0x800268A4]),
    "th_startlevel":    (0x8006B434, [0x8005C374]),
    "th_match":         (0x80025E00, [0x80027038]),
    "th_gameover7":     (0x8001A1C8, [0x80026760]),
    "th_gameover":      (0x8001A2BC, [0x80026770]),
    "th_vsynccallback": (0x80096C14, [0x80071DFC]),
    "th_mainmenu":      (0x8005E754, [0x8005E024]),
    "th_cdpads":        (0x80070FF4, [0x8004CCE8]),
    "th_newcareer":     (0x80010000, [0x8005BC24]),
    "th_rumble":        (0x8002F8F0, [0x8002F8D8, 0x80033460, 0x80034A44, 0x80038578, 0x8003C80C,
                                      0x8003C9A4, 0x8003D940, 0x8003DA18, 0x8006B9C4, 0x8006BBD4]),
}

# dead game code the driver uses as RAM, (start, end): zeroed here (see thps_link.c)
DEAD = [
    (0x8005E754, 0x8005E8E0),           # original main menu: th_mainmenu replaces its only call
    (0x80060854, 0x800609C8),           # hidden debug menu: only called by the one above
    (0x8002F8F0, 0x8002F980),           # rumble for a skater: th_rumble replaces its 10 calls
]

# single-word patches: (address, original, new, why)
WORDS = [
    # crt0 clears .bss 800d21c8..800dc94c: stop at the driver (the rest is zero in the file)
    (0x80091FA4, 0x3C03800E, 0x3C03800D, "crt0 .bss clear end: lui v1,0x800d"),
    (0x80091FA8, 0x2463C94C, 0x246378A0, "crt0 .bss clear end: addiu v1,v1,0x78a0"),
    # the debug line (FntOpen/FntPrint into the driver's memory) never runs
    (0x80026F7C, 0x10400003, 0x10000003, "skip debug font line (beq v0,zero -> b)"),
]


class Exe:
    def __init__(self, path):
        self.raw = bytearray(open(path, "rb").read())
        assert self.raw[:8] == b"PS-X EXE"
        self.base, self.size = struct.unpack_from("<II", self.raw, 0x18)

    def off(self, a):
        o = 0x800 + a - self.base
        assert 0x800 <= o < 0x800 + self.size, hex(a)
        return o

    def word(self, a):
        return struct.unpack_from("<I", self.raw, self.off(a))[0]

    def put(self, a, w):
        struct.pack_into("<I", self.raw, self.off(a), w)


def jal(target):
    return 0x0C000000 | ((target >> 2) & 0x3FFFFFF)


def load_map(path):
    syms = {}
    for line in open(path, encoding="latin-1"):
        m = re.match(r"\s*([0-9A-Fa-f]{8})\s+(\w+)\s*$", line)
        if m:
            syms[m.group(2)] = int(m.group(1), 16)
    return syms


def main():
    import hashlib
    ap = argparse.ArgumentParser()
    ap.add_argument("orig")
    ap.add_argument("out")
    a = ap.parse_args()

    data = open(a.orig, "rb").read()
    if hashlib.sha1(data).hexdigest() != SHA1_ORIG:
        raise SystemExit("not the original SLUS_008.60 (sha1 differs)")
    exe = Exe(a.orig)
    blob = open(os.path.join(HERE, "thps.bin"), "rb").read()
    syms = load_map(os.path.join(HERE, "thps.map"))
    org, bss_org, bss_end = syms["_text_org"], syms["__bss_org"], syms["__bss_orgend"]
    assert org == REGION[0], hex(org)
    assert bss_end <= REGION[1], "driver too big: ends %08x > %08x" % (bss_end, REGION[1])
    assert org + len(blob) <= bss_org

    # 1) the original code must be what we expect
    for name, (orig, sites) in SITES.items():
        for s in sites:
            if exe.word(s) != jal(orig):
                raise SystemExit("site %08x: expected jal %08x, found %08x" % (s, orig, exe.word(s)))
    for addr, old, new, why in WORDS:
        if exe.word(addr) != old:
            raise SystemExit("%08x (%s): expected %08x, found %08x" % (addr, why, old, exe.word(addr)))
    region = exe.raw[exe.off(REGION[0]):exe.off(REGION[1])]
    if any(region):
        raise SystemExit("driver region is not zero in the EXE")

    # 2) code + zeroed bss
    o = exe.off(org)
    exe.raw[o:o + len(blob)] = blob

    for lo, hi in DEAD:
        o = exe.off(lo)
        exe.raw[o:o + hi - lo] = bytes(hi - lo)

    # 3) redirect calls, patch words
    n = 0
    for name, (orig, sites) in SITES.items():
        for s in sites:
            exe.put(s, jal(syms[name]))
            n += 1
    for addr, old, new, why in WORDS:
        exe.put(addr, new)

    assert len(exe.raw) == len(data)
    open(a.out, "wb").write(exe.raw)
    print("patched %d call sites + %d words; code %08x-%08x, bss %08x-%08x (%d bytes free) -> %s" % (
        n, len(WORDS), org, org + len(blob), bss_org, bss_end, REGION[1] - bss_end, a.out))
    for k in sorted(syms):
        if k.startswith("th_"):
            print("  %-18s %08x" % (k, syms[k]))


if __name__ == "__main__":
    main()
