"""One-off: retarget the link-test tools copied from THPS3-NET (and emulator/probe.lua) to THPS 4.

Usage: python -I port_tools.py
Hex addresses are translated by whole 8-digit token (any case, with or without 0x); names/paths
by plain text. Run once on fresh copies (it refuses files already ported).
"""
import re
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
FILES = ["emulator/probe.lua"] + ["tools/" + n for n in (
    "prepare_emulator.py", "start_emulator.ps1", "stop_emulator.ps1", "emu.py", "cable.py", "sio1pb.py",
    "flow.py", "drv.py", "linkstat.py", "lt.py", "to_main.py", "keep_link.py", "live.ps1", "relaunch.sh",
    "nav.py", "viewport_test.py", "det2.py", "det_check.py", "det_par.py")]
ADDR = {  # THPS 3 -> THPS 4 (STATUS.md)
    0x800d2cd0: 0x800d51b4, 0x800d730c: 0x800d8d08, 0x800d7310: 0x800d8d0c,
    0x800d88e0: 0x800da32c, 0x800d8a7c: 0x800da4c8, 0x800c1194: 0x800c3668, 0x800c11b4: 0x800c3688,
    0x8003c82c: 0x8003f39c, 0x8006d3f0: 0x80070928, 0x800a57c0: 0x800a7fe4, 0x800d65d0: 0x800d8954,
    0x800d635c: 0x800d86f0, 0x800d6360: 0x800d86f4, 0x800d6364: 0x800d86f8, 0x800d6410: 0x800d87a4,
    0x800d647c: 0x800d8814, 0x800d6570: 0x800d88f4, 0x800d56a8: 0x800d7a08, 0x800d642c: 0x800d87c0,
    0x800d8560: 0x800d9f78, 0x800c2e48: 0x800c5344, 0x800c2e54: 0x800c5350,
    0x8003b3c8: 0x8003db7c, 0x8003b458: 0x8003dc0c, 0x8004f40c: 0x80052620,
    0x8f8337ac: 0x8f833660, 0xaf824640: 0xaf823b58,
}
TEXT = [("THPS3-NET", "THPS4-NET"), ("Pro Skater 3", "Pro Skater 4"), ("SLUS_014.19", "SLUS_014.85"),
        ("THPS3_INST", "THPS4_INST"), ("thps3_net", "thps4_net"), ("thps3.map", "thps4.map"),
        ("thps3_link", "thps4_link"), ('"thps3"', '"thps4"'), ("thps3.r", "thps4.r"), ("THPS3", "THPS4"),
        ("THPS 3", "THPS 4"), ("tag 12", "tag 13")]
pat = re.compile(r"(?<![0-9A-Fa-f])(0x)?(80[0-9A-Fa-f]{6}|8[fF]8337[aA][cC]|[aA][fF]824640)(?![0-9A-Fa-f])")
for f in FILES:
    p = ROOT / f
    t = p.read_text(encoding="utf-8")
    if "THPS4" in t or "thps4" in t:
        raise SystemExit("already ported: " + f)
    def sub(m):
        v = int(m.group(2), 16)
        if v not in ADDR:
            return m.group(0)
        s = "%08x" % ADDR[v]
        if m.group(2).isupper() or any(c in "ABCDEF" for c in m.group(2)):
            s = s.upper()
        return (m.group(1) or "") + s
    t = pat.sub(sub, t)
    for a, b in TEXT:
        t = t.replace(a, b)
    p.write_text(t, encoding="utf-8")
    left = sorted(set(m.group(2).lower() for m in pat.finditer(t) if int(m.group(2), 16) not in ADDR.values()))
    print("%-28s %s" % (f, " ".join(left)))
