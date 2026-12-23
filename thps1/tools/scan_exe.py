"""Find PsyQ BIOS stubs, LCG RNG constants and string refs in a PS-X EXE.

Usage: python -I scan_exe.py EXE
"""
import importlib.util
import sys

spec = importlib.util.spec_from_file_location("mipsdis", r"Z:\Claude\DUKE-NET\tools\mipsdis.py")
md = importlib.util.module_from_spec(spec)
spec.loader.exec_module(md)

exe = md.Exe(sys.argv[1])
A0 = {0x2f: "rand", 0x30: "srand", 0x3f: "printf", 0x72: "CdRemove", 0x78: "CdAsyncSeekL", 0x7c: "CdAsyncGetStatus", 0xa2: "EnqueueCdIntr"}
B0 = {0x08: "OpenEvent", 0x09: "CloseEvent", 0x0a: "WaitEvent", 0x0b: "TestEvent", 0x0c: "EnableEvent",
      0x12: "InitPAD", 0x13: "StartPAD", 0x14: "StopPAD", 0x15: "PAD_init", 0x16: "PAD_dr",
      0x17: "ReturnFromException", 0x18: "ResetEntryInt", 0x19: "HookEntryInt", 0x4a: "InitCARD",
      0x4b: "StartCARD", 0x5b: "ChangeClearPad"}
C0 = {0x02: "SysEnqIntRP", 0x03: "SysDeqIntRP", 0x0a: "ChangeClearRCnt"}

words = dict(exe.words())
for a, w in words.items():
    # addiu t2,zero,0xA0/B0/C0 ; jr t2 ; addiu t1,zero,N
    if (w & 0xFFFFFF00) == 0x240A0000 and (w & 0xFF) in (0xA0, 0xB0, 0xC0):
        if words.get(a + 4) == 0x01400008 and (words.get(a + 8, 0) & 0xFFFF0000) == 0x24090000:
            fn = words[a + 8] & 0xFFFF
            tbl = {0xA0: A0, 0xB0: B0, 0xC0: C0}[w & 0xFF]
            name = tbl.get(fn, "?")
            callers = [c for c, cw in words.items() if cw == 0x0C000000 | ((a >> 2) & 0x3FFFFFF)]
            print(f"stub {a:08x} {w & 0xFF:02X}:{fn:02x} {name:18s} callers={len(callers)} {' '.join(f'{c:08x}' for c in callers[:6])}")

print("\nLCG constants (lui 0x41c6 / ori 0x4e6d):")
for a, w in words.items():
    if (w & 0xFC1FFFFF) == 0x3C0041C6:
        print(f"  {a:08x} lui 0x41c6")

print("\nGPUSTAT / timer / pad port references (lui 0x1f80 + off):")
for a, w in words.items():
    if (w & 0xFFE00000) == 0x3C000000 and (w & 0xFFFF) == 0x1F80:
        pass

print("\nLCG (fixed mask):")
for a, w in words.items():
    if (w & 0xFFE0FFFF) == 0x3C0041C6 or (w & 0xFFE0FFFF) == 0x3C000019 and (words.get(a+4,0)&0xFFFF)==0x660D:
        print(f"  {a:08x} {md.dis(a, w)}")

print("\nHW regs via lui 0x1f80:")
regs = {}
for a, w in words.items():
    if (w & 0xFFE0FFFF) == 0x3C001F80:
        rt = (w >> 16) & 31
        for k in range(1, 12):
            b = a + 4 * k
            x = words.get(b)
            if x is None: break
            op = x >> 26
            if op in (0x20, 0x21, 0x23, 0x24, 0x25, 0x28, 0x29, 0x2B, 0x09) and ((x >> 21) & 31) == rt:
                off = x & 0xFFFF
                regs.setdefault(off, []).append(b)
            if ((x >> 16) & 31) == rt and op in (0x0F, 0x09, 0x0D, 0x23):
                if op != 0x09 or True:
                    pass
for off in sorted(regs):
    if 0x1000 <= off < 0x2000:
        print(f"  1f80{off:04x}: {len(regs[off])} refs  " + " ".join(f"{x:08x}" for x in regs[off][:8]))
