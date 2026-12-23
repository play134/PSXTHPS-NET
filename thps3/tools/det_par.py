"""Long determinism runs split across instances (base on one, delayed on the other).

  det_par.py run INST STATE FRAMES PERTURB SEED NAME   -> analysis/determinism/NAME.recs
  det_par.py cmp NAME_A NAME_B                          -> filtered comparison
"""
import pickle, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import dtlib
if sys.argv[1] == "run":
    inst, state, frames, pert, seed, name = sys.argv[2:8]
    dtlib.emu.INST = inst
    print(dtlib.emu.cmd("stateget " + state))
    dtlib.set_patches([f"{dtlib.VT_STORE:08x}=00000000"])
    recs, _ = dtlib.run(name, int(frames), int(pert), int(seed), 2, state)
    (dtlib.OUT / f"{name}.recs").write_bytes(pickle.dumps(recs))
else:
    a = pickle.loads((dtlib.OUT / f"{sys.argv[2]}.recs").read_bytes())
    b = pickle.loads((dtlib.OUT / f"{sys.argv[3]}.recs").read_bytes())
    print(dtlib.compare(f"{sys.argv[3]} vs {sys.argv[2]}", a, b))
