#!/usr/bin/env python3
"""
make_release.py - gera o patcher do release a partir dos EXEs compilados nas pastas de trabalho.

  python release/make_release.py VERSAO

Para cada jogo le o executavel original (analysis/extracted/SLUS_*) e o com patch (build/*_net.exe)
de Z:\\Claude\\THPS*-NET e grava release/dist/PSXTHPS-NET-patcher.py, que contem so as diferencas
(nenhum dado do jogo).
"""
import base64
import hashlib
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(os.path.dirname(HERE))
GAMES = [
    ("thps1", "Tony Hawk's Pro Skater (USA, SLUS-00860)", "THPS-NET", "SLUS_008.60", "thps_net.exe"),
    ("thps2", "Tony Hawk's Pro Skater 2 (USA, SLUS-01066)", "THPS2-NET", "SLUS_010.66", "thps2_net.exe"),
    ("thps3", "Tony Hawk's Pro Skater 3 (USA, SLUS-01419)", "THPS3-NET", "SLUS_014.19", "thps3_net.exe"),
    ("thps4", "Tony Hawk's Pro Skater 4 (USA, SLUS-01485)", "THPS4-NET", "SLUS_014.85", "thps4_net.exe"),
]


def diff(orig, new):
    if len(orig) != len(new):
        raise SystemExit("tamanhos diferentes")
    out, i = bytearray(), 0
    while i < len(orig):
        if orig[i] == new[i]:
            i += 1
            continue
        j = i
        while j < len(orig) and (orig[j] != new[j] or new[j + 1:j + 9] != orig[j + 1:j + 9]):
            j += 1
        out += struct.pack("<II", i, j - i) + new[i:j]
        i = j
    return base64.b64encode(zlib.compress(bytes(out), 9)).decode()


def main():
    version = sys.argv[1] if len(sys.argv) > 1 else "dev"
    lines = ["{"]
    for key, name, folder, slus, exe in GAMES:
        orig = open(os.path.join(WORK, folder, "analysis", "extracted", slus), "rb").read()
        new = open(os.path.join(WORK, folder, "build", exe), "rb").read()
        p = diff(orig, new)
        print("%-6s %-14s diff %6d bytes" % (key, exe, len(p)))
        chunks = "\n".join('        "%s"' % p[i:i + 76] for i in range(0, len(p), 76))
        lines.append('    "%s": ("%s", "%s", "%s", %d, "%s",\n%s),' % (
            key, name, slus, hashlib.sha256(orig).hexdigest(), len(orig), hashlib.sha256(new).hexdigest(), chunks))
    lines.append("}")
    src = open(os.path.join(HERE, "patcher_template.py"), encoding="utf-8").read()
    src = src.replace("@@VERSION@@", version).replace("@@GAMES@@", "\n".join(lines))
    os.makedirs(os.path.join(HERE, "dist"), exist_ok=True)
    out = os.path.join(HERE, "dist", "PSXTHPS-NET-patcher.py")
    open(out, "w", encoding="utf-8", newline="\n").write(src)
    print("gerado:", out)


if __name__ == "__main__":
    main()
