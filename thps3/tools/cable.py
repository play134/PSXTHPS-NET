"""Emulated link cable between instances A and B, everything on 127.0.0.1:

  PCSX-Redux A (SIO1 client) -> sio1pb :6921 -> netbridge --tcp-listen :6901 <-UDP 6911/6912->
  netbridge :6902 <- sio1pb :6922 <- PCSX-Redux B

Start the emulators with start_emulator.ps1 -Sio1Port 6921 / 6922. Runs until killed; logs go to
emulator/cable_*.log.

  python -I cable.py [sio1pb options, e.g. --chunk 1 --pace 0.5]

Through a match server instead of the fixed UDP pair (each netbridge queues for "thps3" by itself):

  python -I cable.py --server HOST:PORT [--only A]     (--only A: just instance A, e.g. on the
                                                        master server waiting for a remote player)
"""
import subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]
NB = Path(r"Z:\Claude\NETBRIDGE\netbridge.py")
import os
SB = Path(os.environ.get("SIO1PB", str(ROOT / "tools" / "sio1pb.py")))
PY = sys.executable
procs = []


def start(name, args):
    log = open(ROOT / "emulator" / f"cable_{name}.log", "w")
    procs.append(subprocess.Popen([PY, "-I", *map(str, args)], stdout=log, stderr=subprocess.STDOUT))


args = sys.argv[1:]
server = only = None
if "--server" in args:
    i = args.index("--server"); server = args[i + 1]; del args[i:i + 2]
sbdump = "--sbdump" in args       # each sio1pb logs what it gives its emulator: emulator/sbdump_X.txt
if sbdump:
    args.remove("--sbdump")
nbx = []
if "--nb" in args:          # extra netbridge options, one string: --nb "--no-local-arq"
    i = args.index("--nb"); nbx = args[i + 1].split(); del args[i:i + 2]
if "--only" in args:
    i = args.index("--only"); only = args[i + 1].upper(); del args[i:i + 2]
insts = [only] if only else ["A", "B"]
for inst in insts:
    n = "AB".index(inst)
    if server:      # outgoing only; the udp socket gets any free port
        net = ["--server", server]
    else:
        net = ["--udp-bind", "127.0.0.1:%d" % (6911 + n), "--peer", "127.0.0.1:%d" % (6912 - n)]
    start("nb" + inst, [NB, "--tcp-listen", "127.0.0.1:%d" % (6901 + n), *net, "--hdlc", "--stats", "10", *nbx])
time.sleep(1.5)
for inst in insts:
    n = "AB".index(inst)
    dump = ["--dump", str(ROOT / "emulator" / ("sbdump_%s.txt" % inst))] if sbdump else []
    start("sb" + inst, [SB, "--listen", str(6921 + n), "--bridge", str(6901 + n), *dump, *args])
print("cable up:", [p.pid for p in procs], flush=True)
try:
    while all(p.poll() is None for p in procs):
        time.sleep(1)
finally:
    for p in procs:
        if p.poll() is None:
            p.terminate()
    print("cable down:", [p.returncode for p in procs])
