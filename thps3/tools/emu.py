"""Client for an isolated THPS3 PCSX-Redux instance. File-based IPC, no network.

  emu.py [-i A|B] probe | read ADDR SIZE | pad PORT BUTTON 0/1 | tap PORT BUTTON [ms]
  emu.py [-i A|B] watch Read|Write ADDR WIDTH | watch off | hits | exec ADDR | exec | execcount
  emu.py [-i A|B] shot FILE.png | save | load | reload | raw <command line>
"""
import os, struct, sys, time, zlib
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
INST = "A"


def ipc():
    d = ROOT / "emulator" / INST / "ipc"
    d.mkdir(exist_ok=True)
    return d


def cmd(line, timeout=30.0, binary=False):
    d = ipc()
    for name in ("resp", "out.bin"):
        try:
            (d / name).unlink()
        except FileNotFoundError:
            pass
    tmp = d / "req.tmp"
    tmp.write_text(line)
    os.replace(tmp, d / "req")
    end = time.time() + timeout
    while time.time() < end:
        if (d / "resp").exists():
            try:
                text = (d / "resp").read_text()
            except (FileNotFoundError, PermissionError):
                time.sleep(0.02)  # mid-rename on the Lua side
                continue
            if text.startswith("error"):
                raise RuntimeError(text)
            if binary:
                return (d / "out.bin").read_bytes()
            return text
        time.sleep(0.02)
    raise TimeoutError(f"no answer to {line!r} (emulator paused or not running?)")


def read(addr, n):
    return cmd(f"read {addr:08x} {n}", binary=True)


def ram():
    return cmd("ram", binary=True)


def pad(port, btn, state):
    return cmd(f"pad {port} {btn} {state}")


def tap(port, btn, ms=120):
    pad(port, btn, 1); time.sleep(ms / 1000); pad(port, btn, 0)


def png(path, w, h, rgb_rows):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))
    raw = b"".join(b"\0" + r for r in rgb_rows)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def shot(path):
    blob = cmd("shot", binary=True)
    head, data = blob.split(b"\n", 1)
    w, h, bpp = map(int, head.split())
    rows = []
    for y in range(h):
        if bpp in (0, 16):
            line = bytearray()
            for x in range(w):
                v = struct.unpack_from("<H", data, (y * w + x) * 2)[0]
                line += bytes(((v & 31) << 3, ((v >> 5) & 31) << 3, ((v >> 10) & 31) << 3))
            rows.append(bytes(line))
        else:
            rows.append(data[y * w * 3:(y + 1) * w * 3])
    png(path, w, h, rows)
    return w, h, bpp


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["-i"]:
        INST = a[1]; a = a[2:]
    if INST not in ("A", "B"):
        sys.exit("instance must be A or B")
    c, a = a[0], a[1:]
    if c == "read":
        base = int(a[0], 16); d = read(base, int(a[1], 0))
        for i in range(0, len(d), 16):
            print(f"{base+i:08x}: " + " ".join(f"{b:02x}" for b in d[i:i+16]))
    elif c == "tap":
        tap(a[0], a[1], int(a[2]) if len(a) > 2 else 120); print("ok")
    elif c == "shot":
        print(shot(a[0]))
    elif c == "raw":
        print(cmd(" ".join(a)))
    elif c in ("watch", "exec") and (not a or a[0] == "off"):
        print(cmd(c))
    else:
        print(cmd(" ".join([c] + a)))
