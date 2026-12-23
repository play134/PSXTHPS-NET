#!/usr/bin/env python3
"""
sync_from_work.py - copia das pastas de trabalho (Z:\\Claude\\THPS*-NET) para este repositorio
o que e publicado: codigo do patch, ferramentas e STATUS.md. Rode antes de cada commit.

  python sync_from_work.py            (as pastas de trabalho ficam ao lado deste repositorio)

Nunca copia arquivos do jogo, imagens de CD, executaveis, build, backups (.bak*, .new) nem logs.
"""
import fnmatch
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.dirname(HERE)
GAMES = {"thps1": "THPS-NET", "thps2": "THPS2-NET", "thps3": "THPS3-NET", "thps4": "THPS4-NET"}
PATCH_KEEP = ["*_link.c", "*.lnk", "build_patch.py"]
TOOLS_KEEP = ["*.py", "*.ps1", "*.sh", "*.lua"]
SKIP = ["*.bak*", "*.new", "*_pre_*", "*.pyc"]


def copy(src_dir, dst_dir, keep):
    if not os.path.isdir(src_dir):
        return 0
    os.makedirs(dst_dir, exist_ok=True)
    n = 0
    for name in sorted(os.listdir(src_dir)):
        p = os.path.join(src_dir, name)
        if not os.path.isfile(p):
            continue
        if any(fnmatch.fnmatch(name, s) for s in SKIP) or not any(fnmatch.fnmatch(name, k) for k in keep):
            continue
        dst = os.path.join(dst_dir, name)
        if not os.path.exists(dst) or open(p, "rb").read() != open(dst, "rb").read():
            shutil.copyfile(p, dst)
            print("  atualizado:", os.path.relpath(dst, HERE))
        n += 1
    return n


for short, folder in GAMES.items():
    src = os.path.join(WORK, folder)
    if not os.path.isdir(src):
        print("ausente:", folder)
        continue
    print(folder, "->", short)
    a = copy(os.path.join(src, "patch"), os.path.join(HERE, short, "patch"), PATCH_KEEP)
    b = copy(os.path.join(src, "tools"), os.path.join(HERE, short, "tools"), TOOLS_KEEP)
    copy(src, os.path.join(HERE, short), ["STATUS.md"])
    print("  %d arquivos do patch, %d ferramentas" % (a, b))
