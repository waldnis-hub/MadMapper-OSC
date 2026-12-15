#!/usr/bin/env python3
"""Copy the built Lux MM plugin into the grandMA3 plug-ins pool.

After the first import (MadMapperOSC.xml, the descriptor), this is the whole
deploy: replace the files on disk, then press macro 800 (ReloadAllPlugins) on the
desk. No re-import, because the descriptor loads lux_mm.lua from this folder.

Usage: python tools/deploy.py [--dry-run]
"""
import hashlib
import pathlib
import shutil
import sys

PROJ = pathlib.Path(__file__).resolve().parent.parent
SRC = PROJ / "plugin"
POOL = pathlib.Path(r"C:\ProgramData\MALightingTechnology\gma3_library\datapools\plugins")
FILES = ["MadMapperOSC.xml", "MadMapperOSC/madmapper_osc.lua", "MadMapperOSC/MadMapper OSC.xml"]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    dry = "--dry-run" in sys.argv
    if not POOL.exists():
        print(f"pool folder not found: {POOL}")
        return 1
    changed = 0
    for rel in FILES:
        src, dst = SRC / rel, POOL / rel
        if not src.exists():
            print(f"MISSING in build: {rel}")
            return 1
        if dst.exists() and sha(src) == sha(dst):
            print(f"  unchanged  {rel}")
            continue
        changed += 1
        if dry:
            print(f"  would copy {rel}  ({src.stat().st_size:,} B)")
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            print(f"  copied     {rel}  ({dst.stat().st_size:,} B, sha256 {sha(dst)[:16]})")
    version = "?"
    for line in (SRC / "MadMapperOSC" / "madmapper_osc.lua").read_text(encoding="utf-8").splitlines():
        if "MM_OSC.VERSION" in line:
            version = line.split('"')[1]
            break
    print(f"\n{changed} file(s) {'would change' if dry else 'updated'} · version {version}")
    if changed and not dry:
        print("Next: press macro 800 (Reload Plugins) on the desk, then open MadMapper OSC.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
