#!/usr/bin/env python3
"""Build the grandMA3 XML files for MadMapper OSC from the .lua source.

grandMA3 stores a plugin's Lua inside the XML as base64 blocks, so the .lua alone
is not importable. This rebuilds:

    plugin/MadMapperOSC/MadMapper OSC.xml   the pool object (FileContent embedded)
    plugin/MadMapperOSC.xml                 the library descriptor that imports it

Run after every edit to the .lua, then re-import the descriptor on the desk.
"""
import base64
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
PROJ = HERE.parent
LUA = PROJ / "plugin" / "MadMapperOSC" / "madmapper_osc.lua"
INNER = PROJ / "plugin" / "MadMapperOSC" / "MadMapper OSC.xml"
OUTER = PROJ / "plugin" / "MadMapperOSC.xml"

NAME = "MadMapper OSC"
COMPONENT = "MadMapperOSC"
FILENAME = "madmapper_osc.lua"
PATH = "/MadMapperOSC"
DATAVERSION = "2.5.1.1"
BLOCK = 1000  # bytes per base64 block; grandMA3 uses ~1000


def version_from_lua(text):
    for line in text.splitlines():
        if line.startswith("MM_OSC.VERSION"):
            return line.split('"')[1]
    raise SystemExit("no MM_OSC.VERSION line in the Lua")


def main():
    raw = LUA.read_bytes()
    version = version_from_lua(raw.decode("utf-8"))
    blocks = [raw[i:i + BLOCK] for i in range(0, len(raw), BLOCK)]

    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<GMA3 DataVersion="%s">' % DATAVERSION,
             '    <UserPlugin Name="%s" Version="%s.0" Path="%s">' % (NAME, version, PATH),
             '        <ComponentLua Name="%s" FileName="%s">' % (COMPONENT, FILENAME),
             '            <FileContent Size="%d">' % len(blocks)]
    for b in blocks:
        lines.append('                <Block Base64="%s"/>' % base64.b64encode(b).decode("ascii"))
    lines += ['            </FileContent>',
              '        </ComponentLua>',
              '    </UserPlugin>',
              '</GMA3>']
    INNER.write_text("\ufeff" + "\r\n".join(lines) + "\r\n", encoding="utf-8", newline="")

    OUTER.write_text(
        '<GMA3 DataVersion="0.1.62.0">\r\n'
        '    <UserPlugin Name="%s" Version="%s.0" Path="%s">\r\n'
        '        <ComponentLua Name="%s" FileName="%s" />\r\n'
        '    </UserPlugin>\r\n'
        '</GMA3>\r\n' % (NAME, version, PATH, COMPONENT, FILENAME),
        encoding="utf-8", newline="")

    print("%s v%s" % (NAME, version))
    print("  lua   : %s (%d bytes)" % (LUA.name, len(raw)))
    print("  inner : %s (%d blocks)" % (INNER.name, len(blocks)))
    print("  outer : %s" % OUTER.name)
    return blocks, raw


def roundtrip(blocks, raw):
    """Decode what was written and compare it with the .lua bytes, byte for byte."""
    import re
    text = INNER.read_text(encoding="utf-8-sig")
    found = re.findall(r'<Block Base64="([^"]*)"/>', text)
    joined = b"".join(base64.b64decode(b) for b in found)
    ok = joined == raw
    print("  round-trip: %s (%d bytes decoded)" % ("OK" if ok else "MISMATCH", len(joined)))
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    blocks, raw = main()
    roundtrip(blocks, raw)
    sys.exit(0)
