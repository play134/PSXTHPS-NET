"""After a debug-build desync (-D DEBUG_DESYNC): the far console's frozen state, taken from the
sio1pb dump of the near emulator (cable.py --sbdump, or the live), against the near emulator's
own RAM.

The debug driver, frozen 3 frames after the first bad sum, sends 'U' RNG(12), 'V' skater 1,
'W' skater 2 (the host first; the guest 45 s later). This rebuilds the far console's message
stream from the 'D' frames (HDLC, in sequence order, repeats dropped), finds those messages and
compares them with the near emulator's RAM.

  python -I desync_cap.py [-i A] [--dump emulator/sbdump_A.txt] [--save DIR]
"""
import argparse, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emu

ROOT = Path(__file__).absolute().parents[1]
SKSIZE = 0x1DE0
RNG = 0x800D8734


def crc16(b):
    c = 0xFFFF
    for x in b:
        c ^= x << 8
        for _ in range(8):
            c = ((c << 1) ^ 0x1021) & 0xFFFF if c & 0x8000 else (c << 1) & 0xFFFF
    return c


def frames(raw):
    out, cur, esc, inf = [], bytearray(), False, False
    for b in raw:
        if b == 0x7E:
            if inf and len(cur) >= 3 and crc16(cur[:-2]) == (cur[-2] << 8 | cur[-1]):
                out.append(bytes(cur[:-2]))
            cur, esc, inf = bytearray(), False, True
        elif not inf:
            continue
        elif b == 0x7D:
            esc = True
        else:
            cur.append(b ^ 0x20 if esc else b)
            esc = False
    return out


def stream(fr):
    """In-order payload of the 'D' frames; a far link reset (seq back to 0) starts a new part."""
    parts, cur, exp = [], bytearray(), None
    for f in fr:
        if f[0] != ord("D") or len(f) < 2:
            continue
        seq = f[1]
        if exp is None or seq == exp:
            cur += f[2:]
            exp = (seq + 1) & 0xFF
        elif seq == 0 and exp not in (0, 1):
            parts.append(bytes(cur))
            cur, exp = bytearray(f[2:]), 1
    parts.append(bytes(cur))
    return parts


def find(s, typ, n):
    key = bytes([ord(typ), n & 0xFF, n >> 8])
    i = s.rfind(key)
    return None if i < 0 or i + 3 + n > len(s) else s[i + 3:i + 3 + n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-i", dest="inst", default="A")
    ap.add_argument("--dump")
    ap.add_argument("--save", help="also write far/near rng and skaters as .bin files here")
    a = ap.parse_args()
    dump = Path(a.dump) if a.dump else ROOT / "emulator" / ("sbdump_%s.txt" % a.inst)
    raw = bytearray()
    for line in open(dump):
        if line.startswith("B> "):
            raw += bytes.fromhex(line[3:].strip())
    s = stream(frames(raw))[-1]
    rng = find(s, "U", 12)
    sk = [find(s, "V", SKSIZE), find(s, "W", SKSIZE)]
    if not all(x is not None for x in [rng] + sk):
        raise SystemExit("far state not complete in %s (%d stream bytes): rng %s sk %s"
                         % (dump, len(s), rng is not None, [x is not None for x in sk]))
    emu.INST = a.inst
    near_rng = emu.read(RNG, 12)
    print("RNG far %s near %s %s" % (rng.hex(), near_rng.hex(), "SAME" if rng == near_rng else "DIFF"))
    near = []
    for k in range(2):
        ptr = struct.unpack("<I", emu.read(0x800D64EC + 4 * k, 4))[0]
        near.append(emu.read(ptr, SKSIZE))
        diffs = [o for o in range(0, SKSIZE, 4) if near[k][o:o + 4] != sk[k][o:o + 4]]
        print("skater %d @%08x: %d words differ" % (k + 1, ptr, len(diffs)))
        for o in diffs[:80]:
            fv, nv = struct.unpack_from("<I", sk[k], o)[0], struct.unpack_from("<I", near[k], o)[0]
            print("  +%04x far %08x near %08x" % (o, fv, nv))
    if a.save:
        d = Path(a.save)
        d.mkdir(parents=True, exist_ok=True)
        (d / "rng_far.bin").write_bytes(rng)
        (d / "rng_near.bin").write_bytes(near_rng)
        for k in range(2):
            (d / ("sk%d_far.bin" % (k + 1))).write_bytes(sk[k])
            (d / ("sk%d_near.bin" % (k + 1))).write_bytes(near[k])


if __name__ == "__main__":
    main()
