# MadMapper OSC — grandMA3 plugin

A grandMA3 plugin that drives **MadMapper 6.2.2** over OSC from the desk. Every macro it
writes is a plain `SendOSC` line — several lines per macro where a cue needs several
messages — so nothing depends on Lua running in the macro itself.

**Version 1.6** · component `MadMapperOSC` · plugin name on the desk: `MadMapper OSC`

## What it does

- Builds a fixed set of 12 control macros (kill, transport, tasks, test, conductor,
  black off) plus an append-only block of **cue macros**, one per MadMapper cell.
- Creates a cue macro from a **bank and a cell name** — `/show/<bank>/by_name/<name>/…` —
  one per named cell, numbered from 1001. `/show/selected` does not exist in MadMapper
  6.2.2, so nothing addresses it; the address space is the one read from the live
  OSCQuery tree.
- Keeps **no position of its own**: GO / BACK move MadMapper's own cell cursor, so the
  desk and the operator's mouse can never disagree about where the show is.
- Clean/Build is idempotent and sweeps its own historical ranges only.

## Requirements

| | |
|---|---|
| Desk | grandMA3 onPC **2.5.1** or a grandMA3 console on 2.5.1 |
| Visual software | **MadMapper 6.2.2**, OSC **input port 8000**, OSCQuery left at its default |
| Network | desk and Mac/PC running MadMapper on the same subnet |

MadMapper reverts to OSC **8100** on restart; the plugin and its macros assume **8000**,
and onPC instances bind 8100 too — keep 8100 clear and pin MadMapper to 8000.

## Install

1. Copy `plugin/MadMapperOSC.xml` (the descriptor) and the
   `plugin/MadMapperOSC/` folder into
   `gma3_library/datapools/plugins/` on the desk (or on the USB stick:
   `K:\grandMA3\gma3_library\datapools\plugins\`).
2. Import the **descriptor** `MadMapperOSC.xml` into an empty plugin pool slot —
   not the component XML. grandMA3 does not refresh a plugin that was imported with
   embedded code.
3. Run the plugin and press **Build** to create/refresh the macros.
4. After any re-import, close the plugin window and fire macro **800**
   (`ReloadAllPlugins`). It is skipped while the plugin is running, and with a
   message box open it reports OK but reloads nothing.
5. Importing into an occupied slot opens an Overwrite/Merge/Cancel dialog that also
   blocks the command line — `Delete Plugin <n>` first.

## Macro map

The fixed set is twelve macros, rebuilt on every Build; cue macros are created on demand
and never renumbered.

| Number | Macro |
|---|---|
| 988 | MM KILL ALL — video/dmx/audio masters to 0, then `/show/stop_all` |
| 989 / 990 | MM GO / MM BACK — next / previous cell in the working bank |
| 991 / 992 | MM PAUSE / MM STOP |
| 993 / 994 | MM NEXT TASK / MM PREV TASK |
| 995 / 996 | MM TEST ON / MM TEST OFF (`/master/test_pattern`) |
| 997 / 998 | MM COND PLAY / MM COND STOP (Conductor-1, a timeline) |
| 999 | MM BLACK OFF — the three masters back to 1.000 |
| 1001+ | cue macros — bank `T-n` owns `1001 + 100n … +99`; other banks share `2201+` |

Clean/Build sweep `871–999` and `1001–2299`. `1000` is swept but never written, and
`883–987` is left empty so a thirteenth master macro can grow upward from 987. Nothing
that is not demonstrably this plugin's is ever overwritten or deleted.

## Repo layout

```
plugin/MadMapperOSC/madmapper_osc.lua   the plugin source
plugin/MadMapperOSC.xml                 pool descriptor (import this one)
docs/MadMapper-OSC-v1.6-manual.pdf      the manual (15 pages, captured dialogs)
docs/madmapper-osc.html                 the same manual as HTML
tests/harness.py                        lupa harness: 194 checks against the real source
tools/build_xml.py                      regenerates the two XMLs, round-trip checked
tools/deploy.py                         copies the plugin into the onPC pool, sha256 compared
DESIGN.md                               how it is built and why
INSTALL.txt                             operator-facing install + macro notes
```

The manual's dialog screenshots and HTML are generated: `docs/extract_dialogs.py` drives
the real plugin under lupa and records every message box, `docs/make_doc.py` renders it.

## Credits

Plugin and design: **Waldnis**. Built through iteration against a live MadMapper 6.2.2
OSCQuery tree and a grandMA3 onPC 2.5.1 install.

Its menu carries the OSC setup and the troubleshooting list inline, so the desk can be
diagnosed without opening anything else; an **Info** page holds the version, this repo's
address and the licence.

## Licence

**MIT** — see [LICENSE](LICENSE). Use it in your own rig, including on paid shows and in
closed-source forks; keep the copyright notice. The name and logo are not covered by the
licence, so a fork should not present itself as *MadMapper OSC* by Waldnis.

MadMapper is a product of Mad Mapper SARL and grandMA3 of MA Lighting International GmbH;
this plugin is unaffiliated with both and ships none of their code.
