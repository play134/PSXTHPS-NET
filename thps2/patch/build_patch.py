#!/usr/bin/env python3
"""
build_patch.py - build the link driver (thps2_link.c) and put it into Tony Hawk's Pro Skater 2
(SLUS_010.66).

  python -I build_patch.py ORIG_EXE OUT_EXE

Compiles with Psy-Q (C:\\psyq):
  ccpsx -O2 -G0 -c -o thps2_link.obj thps2_link.c
  psylink /p /m /c /q @thps2.lnk,thps2.bin,thps2.sym,thps2.map

The driver lives in libgpu's FntOpen text pool (800dd1e8..800e15e8, inside .bss but present as
zeros in the EXE image). The output EXE has the same size as the original, so it can replace the
file on the disc in place (Z:\\Claude\\DUKE-NET\\tools\\inject_exe.py).
"""
import argparse, hashlib, os, re, struct, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
PSYQ = r"C:\psyq"
REGION = (0x800DD1E8, 0x800E15E8)
SHA1_ORIG = "804c901fc9c27e780c6acd0ac797e692b25d8244"

# call sites: replacement symbol -> (original target, [jal sites])
SITES = {
    "th_padcopy":       (0x8006B6D8, [0x8006BA1C]),   # ReadPads: raw buffers -> pad table
    "th_gate":          (0x8006B978, [0x8003BD60]),   # FrameInput's ReadPads
    "th_cdpads":        (0x8006B978, [0x800543DC]),   # CD streaming step's ReadPads
    "th_vsynccallback": (0x800A18C8, [0x8006CAA0]),   # boot: VSyncCallback(8004e770)
    "th_startgame":     (0x80083780, [0x800831AC]),   # front end: StartGame(level, mode)
    "th_match":         (0x8003CD84, [0x8003D71C]),   # PlayLevel: the match (RETRY loops here)
    "th_multirun":      (0x80023418, [0x800832A8]),   # front-end state 9: ScreenRun(multisel)
    "th_rumble":        (0x80011460, [0x80010FA4, 0x80015934, 0x80016FE4, 0x8001BE78, 0x80021B30,
                                      0x80044338, 0x800443F4, 0x80061F44, 0x80062304]),  # rumble for a skater
}

# single-word patches: (address, original, new, why)
WORDS = [
    # crt0 clears .bss 800d8674..800e2674: stop at the driver (the rest is zero in the file)
    (0x800A291C, 0x24632674, 0x2463D1E8, "crt0 .bss clear end: addiu v1,v1,-0x2e18 (800dd1e8)"),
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


def compile_driver(defs=()):
    env = dict(os.environ)
    env["PATH"] = os.path.join(PSYQ, "bin") + os.pathsep + env.get("PATH", "")
    env.update(PSYQ_PATH=os.path.join(PSYQ, "bin"), COMPILER_PATH=os.path.join(PSYQ, "bin"),
               LIBRARY_PATH=os.path.join(PSYQ, "lib"), C_INCLUDE_PATH=os.path.join(PSYQ, "include"))
    run = lambda cmd: subprocess.run(cmd, cwd=HERE, env=env, check=True)
    run([os.path.join(PSYQ, "bin", "ccpsx.exe"), "-O2", "-G0", *["-D" + d for d in defs], "-c", "-o", "thps2_link.obj", "thps2_link.c"])
    run([os.path.join(PSYQ, "bin", "psylink.exe"), "/p", "/m", "/c", "/q",
         "@thps2.lnk,thps2.bin,thps2.sym,thps2.map"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("orig")
    ap.add_argument("out")
    ap.add_argument("--no-compile", action="store_true")
    ap.add_argument("-D", dest="defs", action="append", default=[], help="debug defines, e.g. FREEZE_AT=16")
    a = ap.parse_args()

    data = open(a.orig, "rb").read()
    if hashlib.sha1(data).hexdigest() != SHA1_ORIG:
        raise SystemExit("not the original SLUS_010.66 (sha1 differs)")
    if not a.no_compile:
        compile_driver(a.defs)
    exe = Exe(a.orig)
    blob = open(os.path.join(HERE, "thps2.bin"), "rb").read()
    syms = load_map(os.path.join(HERE, "thps2.map"))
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

    # 2) code (the bss after it stays zero)
    o = exe.off(org)
    exe.raw[o:o + len(blob)] = blob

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
