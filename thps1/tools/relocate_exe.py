"""Put a (possibly larger) SLUS_008.60 at the end of a copy of the disc image.

  python -I relocate_exe.py ORIG.cue OUT_DIR NEW_EXE [--name SLUS_008.60]

The disc's files are packed back to back, so a grown EXE cannot stay in place. This copies the
image, appends the new EXE as Mode 2 Form 1 sectors after the last sector (subheaders copied
from the original file, EDC/ECC recomputed), points the root-directory record (LBA and size,
both byte orders) at it and updates the PVD volume space size. The original sectors stay on
the disc, unreferenced. The BIOS finds the EXE by name (SYSTEM.CNF), so nothing else changes.
EDC/ECC: Z:\\Claude\\DUKE-NET\\tools\\inject_exe.py (self-tested on the original sectors first).
"""
import argparse, importlib.util, os, shutil, struct

spec = importlib.util.spec_from_file_location("inj", r"Z:\Claude\DUKE-NET\tools\inject_exe.py")
inj = importlib.util.module_from_spec(spec); spec.loader.exec_module(inj)
RAW = 2352


def bcd(x): return ((x // 10) << 4) | (x % 10)


def header(lba):
    a = lba + 150
    return bytes([bcd(a // 4500), bcd((a // 75) % 60), bcd(a % 75), 2])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cue"); ap.add_argument("out_dir"); ap.add_argument("exe")
    ap.add_argument("--name", default="SLUS_008.60")
    a = ap.parse_args()
    new = open(a.exe, "rb").read()
    assert new[:8] == b"PS-X EXE"
    tracks = inj.parse_cue(a.cue)
    assert len(tracks) == 1, "single data track expected"
    src = tracks[0]

    with open(src, "rb") as f:
        def sector(lba):
            f.seek(lba * RAW); return bytearray(f.read(RAW))
        pvd = sector(16)
        assert pvd[24 + 1:24 + 6] == b"CD001"
        root_lba, root_size = struct.unpack_from("<I", pvd, 24 + 156 + 2)[0], struct.unpack_from("<I", pvd, 24 + 156 + 10)[0]
        rec_at = None
        for i in range((root_size + 2047) // 2048):
            s = sector(root_lba + i); d = s[24:24 + 2048]; pos = 0
            while pos < 2048 and d[pos]:
                ln = d[pos]; nl = d[pos + 32]
                if d[pos + 33:pos + 33 + nl].decode("latin-1").split(";")[0].upper() == a.name.upper():
                    rec_at = (root_lba + i, pos)
                pos += ln
        assert rec_at, a.name + " not in root directory"
        s = sector(rec_at[0]); rec = s[24 + rec_at[1]:]
        old_lba, old_size = struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0]
        nold = (old_size + 2047) // 2048
        sub_first, sub_last = bytes(sector(old_lba)[16:24]), bytes(sector(old_lba + nold - 1)[16:24])
        bad = sum(1 for i in range(nold) if bytes(inj.fix_mode2_form1(sector(old_lba + i))) != bytes(sector(old_lba + i)))
        if bad:
            raise SystemExit(f"EDC/ECC self-test failed on {bad} sectors")
        total = os.path.getsize(src) // RAW
    print(f"{a.name}: LBA {old_lba}, {old_size} bytes; image {total} sectors; new EXE {len(new)} bytes")

    os.makedirs(a.out_dir, exist_ok=True)
    dst = os.path.join(a.out_dir, os.path.basename(src))
    shutil.copyfile(src, dst)
    cue_text = open(a.cue, encoding="latin-1").read()
    open(os.path.join(a.out_dir, os.path.basename(a.cue)), "w", encoding="latin-1").write(cue_text)

    n = (len(new) + 2047) // 2048
    new_lba = total
    with open(dst, "r+b") as f:
        f.seek(total * RAW)
        for i in range(n):
            sec = bytearray(RAW)
            sec[0:12] = b"\x00" + b"\xff" * 10 + b"\x00"
            sec[12:16] = header(new_lba + i)
            sec[16:24] = sub_last if i == n - 1 else sub_first
            chunk = new[i * 2048:(i + 1) * 2048]
            sec[24:24 + len(chunk)] = chunk
            f.write(inj.fix_mode2_form1(sec))

        def rewrite(lba, edit):
            f.seek(lba * RAW); sec = bytearray(f.read(RAW)); edit(sec)
            inj.fix_mode2_form1(sec); f.seek(lba * RAW); f.write(sec)

        def edit_rec(sec):
            o = 24 + rec_at[1]
            struct.pack_into("<I", sec, o + 2, new_lba); struct.pack_into(">I", sec, o + 6, new_lba)
            struct.pack_into("<I", sec, o + 10, len(new)); struct.pack_into(">I", sec, o + 14, len(new))
        rewrite(rec_at[0], edit_rec)

        def edit_pvd(sec):
            struct.pack_into("<I", sec, 24 + 80, total + n); struct.pack_into(">I", sec, 24 + 84, total + n)
        rewrite(16, edit_pvd)

    with open(dst, "rb") as f:
        lba, size = inj.find_file(f, a.name)
        back = b"".join((f.seek((lba + i) * RAW + 24), f.read(2048))[1] for i in range(n))[:size]
    print(f"relocated to LBA {lba} ({n} sectors); read-back matches: {back == new}; image now {total + n} sectors")


if __name__ == "__main__":
    main()
