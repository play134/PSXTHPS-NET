"""Read-only inventory + extraction of boot files from the THPS2 disc.

Usage: python -I extract_disc.py <bin> <outdir>
Reuses the ISO9660 reader from V8-NET. Never writes to the source image.
"""
import hashlib
import importlib.util
import json
import re
import struct
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "iso_reader", r"Z:\Claude\V8-NET\tools\inspect_disc.py")
iso = importlib.util.module_from_spec(spec)
spec.loader.exec_module(iso)

src, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
disc = iso.Disc(src)
pvd = disc.read(16, 2048)
if pvd[1:6] != b"CD001":
    raise SystemExit("no ISO9660 PVD")
files = iso.inventory(disc, iso.both32(pvd, 158), iso.both32(pvd, 166))
(out / "inventory.json").write_text(json.dumps(files, indent=1))
for f in files:
    print(f"{f['lba']:7d} {f['size']:10d} {f['path']}")

cnf = next(f for f in files if f["path"].upper() == "SYSTEM.CNF")
cnf_data = disc.read(cnf["lba"], cnf["size"])
(out / "SYSTEM.CNF").write_bytes(cnf_data)
print("\nSYSTEM.CNF:\n" + cnf_data.decode("ascii", "replace"))
boot = re.search(rb"BOOT\s*=\s*cdrom:\\?([^;\r\n]+)", cnf_data).group(1).decode()
want = {boot.upper().replace("\\", "/")}
for f in files:
    p = f["path"].upper()
    if p in want or p.endswith(".EXE") or re.match(r"^S[CL]US_\d{3}\.\d{2}$", p.split("/")[-1]):
        try:
            data = disc.read(f["lba"], f["size"])
        except ValueError as e:
            print("skip", f["path"], e)
            continue
        name = f["path"].replace("/", "_")
        (out / name).write_bytes(data)
        info = ""
        if data[:8] == b"PS-X EXE":
            pc, gp, t_addr, t_size = struct.unpack_from("<IIII", data, 0x10)[0], 0, *struct.unpack_from("<II", data, 0x18)
            sp = struct.unpack_from("<I", data, 0x30)[0]
            info = f" PS-X EXE pc={pc:08x} text={t_addr:08x}+{t_size:x} sp={sp:08x}"
        print(f"extracted {name} sha1={hashlib.sha1(data).hexdigest()}{info}")
