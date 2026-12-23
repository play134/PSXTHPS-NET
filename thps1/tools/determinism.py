"""Determinism test on one emulator instance, from an in-memory save state.

Runs the same frame-indexed input script several times from the same state:
  run0: no perturbation, run1: no perturbation (baseline must match run0),
  run2: random extra vblanks injected (game frames take longer, like a stalled link).
Compares per-frame RNG state and the RAM snapshot at the last frame.
Usage: python -I determinism.py FRAMES PERTURB_MAX [--save]
"""
import importlib.util, sys, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("emu", Path(__file__).with_name("emu.py"))
emu = importlib.util.module_from_spec(spec); spec.loader.exec_module(emu)
OUT = Path(__file__).absolute().parents[1] / "analysis" / "determinism"
OUT.mkdir(parents=True, exist_ok=True)

frames, perturb = int(sys.argv[1]), int(sys.argv[2])
if "--save" in sys.argv:
    print(emu.cmd("save"))
# --patch ADDR=WORD,... : RAM code patches applied after every state load
extra = next((a[2:] for a in sys.argv if a.startswith("--vt=")), "")  # --vt=K virtual time
extra = f"vt={extra}" if extra else ""
patches = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--patch=")), "")
print(emu.cmd("patch " + " ".join(patches.split(",")) if patches else "patch"))


def run(name, pert, seed):
    print(name)
    print(" ", emu.cmd(f"test {frames} {pert} {seed} {extra}".strip()))
    t0 = time.time()
    while True:
        st = emu.cmd("teststatus")
        if st == "none":  # state load still pending
            time.sleep(0.1); continue
        done, total = map(int, st.split("/"))
        if done >= total:
            break
        if time.time() - t0 > 600:
            raise SystemExit("timeout: " + st)
        time.sleep(0.5)
    log = emu.cmd("testdump", binary=True).decode().splitlines()
    ram = emu.cmd("testram", binary=True)
    emu.cmd("teststop")
    (OUT / f"{name}.log").write_text("\n".join(log))
    (OUT / f"{name}.ram").write_bytes(ram)
    print(f"  {len(log)} frames in {time.time() - t0:.1f}s")
    return log, ram


def ranges(diff):
    out, start, prev = [], None, None
    for i in diff:
        if start is None:
            start = prev = i
        elif i - prev > 16:
            out.append((start, prev)); start = i
        prev = i
    if start is not None:
        out.append((start, prev))
    return out


r0 = run("run0", 0, 1)
r1 = run("run1", 0, 1)
r2 = run("run2", perturb, 12345)
for name, (log, ram) in (("run1", r1), ("run2", r2)):
    first = next((i for i, (a, b) in enumerate(zip(r0[0], log)) if a != b), None)
    print(f"{name} vs run0: per-frame RNG log {'IDENTICAL' if first is None else f'diverges at frame {first}'}")
    diff = [i for i in range(len(ram)) if ram[i] != r0[1][i]]
    print(f"  RAM bytes differing at last frame: {len(diff)}")
    for a, b in ranges(diff)[:40]:
        print(f"    {0x80000000 + a:08x}..{0x80000000 + b:08x} ({b - a + 1} bytes)")
