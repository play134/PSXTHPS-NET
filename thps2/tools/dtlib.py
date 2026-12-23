"""Shared helpers for THPS2 frame-log tests (probe.lua 'test' command)."""
import importlib.util
import struct
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(emu)
OUT = Path(__file__).absolute().parents[1] / "analysis" / "determinism"
OUT.mkdir(parents=True, exist_ok=True)

SK = 0x1de0
WATCH = [(0x800d5000, 0x3000), (0x800d8000, 0x1000)]
VT_STORE = 0x8004e7c8   # VSyncCB: sw v0, gp+0x48e0 (vbB)
# timers (expected to differ) and known console-local state, see STATUS.md
IGNORE = {0x800d70c8, 0x800d70cc, 0x800d6480, 0x800d6570,   # vbA, vbB, pacing copy, last vbB
          0x800d56d8, 0x800d56dc, 0x800d71c8,                 # VSync-callback counters
          0x800d784c,                                         # ReadPads idle counter (also CD-step reads)
          0x800d6198,                                         # XA music track position
          0x800d619c, 0x800d61a0, 0x800d61a4,                 # CD status bytes (XA music)
          0x800d71a4, 0x800d71a8, 0x800d71b4, 0x800d71b8,     # sound engine voices
          0x800d71bc, 0x800d71c0}
IGNORE_SK = {0x1938, 0x193c}                                  # skater voice handles
LAYOUT = [("RNG", None, 12), ("RNG2", None, 12), ("SK0", None, SK), ("SK1", None, SK)] + \
         [(f"{a:08x}", a, n) for a, n in WATCH]


def set_patches(plist):
    return emu.cmd("patch " + " ".join(plist))


def run(name, frames, pert, seed, vt=0, tag="t", extra=""):
    w = " ".join(f"{a:08x}:{n}" for a, n in WATCH)
    v = f"vt={vt}" if vt else ""
    print(name, emu.cmd(f"test {frames} {pert} {seed} sk={SK} {v} {extra} {w}"), end=" ", flush=True)
    t0 = time.time()
    while True:
        st = emu.cmd("teststatus")
        if st != "none":
            d, t = map(int, st.split("/"))
            if d >= t:
                break
        if time.time() - t0 > 2400:
            raise SystemExit("timeout " + st)
        time.sleep(0.5)
    blob = emu.cmd("testdump", binary=True, timeout=300)
    ram = emu.cmd("testram", binary=True)
    emu.cmd("teststop")
    recs, o = [], 0
    while o < len(blob):
        n = struct.unpack_from("<I", blob, o)[0]
        recs.append(blob[o + 4:o + 4 + n])
        o += 4 + n
    (OUT / f"{tag}_{name}.ram").write_bytes(ram)
    print(f"{len(recs)} frames, {time.time() - t0:.0f}s")
    return recs, ram


def field(i):
    for nm, base, n in LAYOUT:
        if i < n:
            if base is None:
                return f"{nm}+{i:#x}", None, i
            return f"{base + i:08x}", base + i, i
        i -= n
    return "?", None, i


def diffs(x, y, ignore_known=True):
    out = []
    for i in range(0, min(len(x), len(y)), 4):
        if x[i:i + 4] != y[i:i + 4]:
            nm, addr, off = field(i)
            if ignore_known:
                if addr is not None and addr in IGNORE:
                    continue
                if nm.startswith("SK") and off in IGNORE_SK:
                    continue
            out.append((i, nm))
    return out


def compare(label, a, b, limit=60, ignore_known=True):
    firsts = {}
    for f, (x, y) in enumerate(zip(a, b)):
        for i, nm in diffs(x, y, ignore_known):
            if nm not in firsts:
                firsts[nm] = (f, struct.unpack_from("<I", x, i)[0], struct.unpack_from("<I", y, i)[0])
    rng = [k for k in firsts if k.startswith("RNG")]
    sk = [k for k in firsts if k.startswith("SK")]
    lines = [f"{label}: {len(firsts)} fields ever differ (RNG {len(rng)}, skaters {len(sk)}), "
             f"frames compared {min(len(a), len(b))}"]
    for k, (f, x, y) in sorted(firsts.items(), key=lambda kv: kv[1][0])[:limit]:
        lines.append(f"  frame {f:4d}  {k:14s} {x:08x} -> {y:08x}")
    return "\n".join(lines)
