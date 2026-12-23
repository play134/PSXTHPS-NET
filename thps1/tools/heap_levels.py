"""Free heap per level, in 2-player link sessions (both instances, host forces the level).

Start: both instances on the 2P post-match menu with LEVEL SELECT highlighted.
For each level: LEVEL SELECT -> (netlevel N on the host) -> handshake -> session; RAM dumps
at a few frame counts, walking the game's arena [*800be0a4, *800be0a8): blocks of
8-byte header {serial, size<<4 | flags} + payload, flags bit 0 = in use.
Then pause -> END RUN -> CONTINUE back to the post-match menu.

Usage: python -I heap_levels.py [--reserve BYTES] [LEVEL ...]
"""
import functools, importlib.util, struct, sys, time
print = functools.partial(print, flush=True)
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
ROOT = Path(__file__).absolute().parents[1]
LINK = ROOT / "emulator" / "link"
NAMES = ["Warehouse", "School", "Mall", "Chicago", "Downtown", "Downhill Jam", "Burnside", "Streets SF", "Roswell"]
args = sys.argv[1:]
reserve = 0
if "--reserve" in args:
    k = args.index("--reserve"); reserve = int(args[k + 1]); del args[k:k + 2]
levels = [int(x) for x in args] or list(range(9))


def call(inst, line, **kw):
    emu.INST = inst
    return emu.cmd(line, **kw)


def tap(btn, after=0.8):
    emu.INST = "A"; emu.tap(1, btn, 150); time.sleep(after)


def frames(inst="A"):
    s = call(inst, "netstatus")
    try:
        return s, int(s.split("| ")[1].split("/")[0])
    except (IndexError, ValueError):
        return s, -1


def heap(inst="A"):
    emu.INST = inst
    r = emu.ram()
    w = lambda a: struct.unpack_from("<I", r, a & 0x1FFFFF)[0]
    a, end = w(0x800be0a4), w(0x800be0a8)
    free = used = largest = n = 0
    while a < end and n < 200000:
        hdr = w(a + 4); size = hdr >> 4
        if size == 0:
            return None
        if hdr & 1: used += size + 8
        else: free += size + 8; largest = max(largest, size)
        a += 8 + size; n += 1
    return free, largest, used, n


def end_run():
    tap("START", 1.2)
    for _ in range(3): tap("DOWN", 0.5)
    tap("CROSS", 3.0)       # END RUN -> GAME OVER
    tap("CROSS", 3.0)       # CONTINUE -> post-match menu (RETRY highlighted)


for inst in "AB":
    call(inst, "netoff"); call(inst, "reload")
if reserve:
    for inst in "AB":
        print(inst, call(inst, f"reserve {reserve}"))
for f in LINK.glob("*"):
    f.write_bytes(b"")
call("A", "netarm host 100000 2 0 1111 vt=a live chk=16")   # live: END RUN taps reach the game
call("B", "netarm guest 100000 2 0 2222 vt=a live chk=16")

results = []
for S, lvl in enumerate(levels, 1):
    if S > 1: tap("DOWN", 0.8)                        # RETRY -> LEVEL SELECT
    tap("CROSS", 6.0)                                 # LEVEL SELECT -> course screen
    call("A", f"netlevel {lvl}")
    tap("CROSS", 1.0)                                 # accept (host forces lvl)
    t0, samples = time.time(), []
    marks = [30, 300, 900]
    while time.time() - t0 < 240 and marks:
        st, n = frames()
        if st.startswith(f"sess={S}") and n >= marks[0]:
            samples.append((n, heap()))
            marks.pop(0)
            continue
        if not st.startswith(f"sess={S}") and time.time() - t0 > 15:
            tap("CROSS", 0.3)                         # PRESS X TO START
        time.sleep(1.5)
    stB = call("B", "netstatus")
    if f"level={lvl} " not in call("A", "netstatus"):
        print(f"level {lvl}: session did not load it, stopping"); break
    print(f"level {lvl} {NAMES[lvl]}: {call('A', 'netstatus').split(' |')[0]}  B: {stB.split(' |')[0]}")
    for inst in "AB":
        pc = call(inst, "probe").split()[0]
        print(f"   {inst}: {pc}{'  <-- OUT OF MEMORY HANG' if pc == 'pc=8004ce4c' else ''}  {call(inst, 'reservechk') if reserve else ''}")
    for n, h in samples:
        if h:
            print(f"   frame {n:5d}: free {h[0]:7d}  largest {h[1]:7d}  used {h[2]:7d}  blocks {h[3]}")
    results.append((lvl, min((h[0] for _, h in samples if h), default=None)))
    end_run()

print("minimum free per level:", results)
