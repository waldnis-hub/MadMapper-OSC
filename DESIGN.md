# MadMapper OSC — how it is built and why

Traced against a live **MadMapper 6.2.2** OSCQuery tree (OSC + OSCQuery on **8000**) and a
**grandMA3 onPC 2.5.1** install. Every address below was read from that tree, not inferred
from documentation.

## The shape of the problem

The desk has to trigger cells in MadMapper's task grid and control its masters with no
runtime dependency beyond the grandMA3 command line. That rules out anything needing a
process on the desk side, and it rules out Lua inside macros: a macro has to be readable
and editable by the operator at 03:00, in the pool.

So: **one plugin that writes macros, and macros that are nothing but OSC lines.**

```
grandMA3 plugin (Lua)  --writes-->  macros  --SendOSC-->  MadMapper
                   reads the pool and the OSC line to know what to write
```

There is no return path. The plugin cannot see what MadMapper is playing; it only knows
what it wrote. That single constraint shapes everything below.

## Verified address space (the contract)

```
GRID (per scene bank: T-0 … T-11)
  /show/<bank>/tasks/start_next | start_previous        N
  /show/<bank>/tasks/by_number/<n>/start               N     n = 1..16
  /show/<bank>/by_cell/task_<n>/scenes_1/…                   the task's scene line
  /show/<bank>/by_cell/task_<n>/cues_<1..32>/…               the task's cue slots
       verbs: play, play_from_beginning, pause, stop, update,
              position (f), fade_time (f), loop_enabled (i)
  /show/<bank>/by_cell/start_cell_on_next_task | _previous_task
  /show/<bank>/by_cell/task_current/scenes_1/pause     N     "pause what is playing"
  /show/<bank>/stop_all                                N
  /show/stop_all                                       N     every bank

CONDUCTOR (Conductor-1 is a timeline, not a scene bank)
  /show/Conductor-1/conductor/{play,play_from_beginning,pause,stop,speed,position,…}

SURFACES (four groups, twenty-two surfaces)
  /surfaces/<group>/visible  i     Tracks_-_ALL · Totems_-_ALL · Screens_-_ALL · VIDEO_-_ALL
  /surfaces/<group>/<name>/visible | opacity | color
       Tracks: TX1…TX6 · Totems: T1, T2 · Video: TX, TT
       Screens: SC-1…SC-6, ST-1…ST-6
  There is no /surfaces/visible: four group messages switch everything off.

MASTER (all writable, typed)
  /master/master_level f · master_video_level f · master_dmx_level f · master_audio_level f
  /master/test_pattern i · engine_speed f · Global_BPM f · freeze_* i
```

`by_name` exists (`/show/<bank>/by_name/<name>/…`) but is **empty on every scene bank** —
the cells were never named. Scene addressing is therefore by number.

## What a macro contains

One line per OSC message, `SendOSC <line> "<address>,<tag>,<value>"`:

```
988  MM KILL ALL
     SendOSC 1 "/master/master_video_level,f,0.000"
     SendOSC 1 "/master/master_dmx_level,f,0.000"
     SendOSC 1 "/master/master_audio_level,f,0.000"
     SendOSC 1 "/show/stop_all,i,1"
```

Multi-line was not the first design; it became necessary when KILL grew from "stop
everything" to "stop everything *and* pull three masters to zero". `macro_plan()` returns
`{number, label, lines}` and the writer inserts one line per entry, then sets each
`Command`. Lines run in order, but with no wait between them the four datagrams leave
within the same millisecond — the order is what the operator reads, not a real sequence.

Tags matter: `visible` and `test_pattern` are **integers** (`,i,1`); the masters are
**floats** (`,f,0.000`). A float where MadMapper wants an int is received and silently
ignored.

## Address space the plugin owns

| Block | Range | Written by |
|---|---|---|
| Master macros | **988–999** | Build, always, twelve of them |
| free | 883–987 | reserved: a thirteenth master macro grows upward from 987 |
| separator | 1000 | swept only — 0.1.5's block started there |
| Cue macros | **1001–2299** | New macro, one per MadMapper cell |
| — bank `T-n` | `1001 + 100n … +99` | T-0: 1001–1100, T-11: 2101–2200 |
| — unnamed banks | `2201+` | anything with no number in its name |

Cue macros start at 1001 so the master block (ending 999) and the cue block never touch;
a Build would otherwise overwrite cue entries.

## Position is MadMapper's to keep

0.3.x kept a `task:cue` pointer on the desk and stepped it on GO/BACK. That was removed.
MadMapper has its own cell cursor (`start_cell_on_next_task` / `…_previous_task`), and a
desk-side pointer can only ever disagree with it: the operator clicks in MadMapper, the
desk thinks it is somewhere else, and the next GO jumps. GO/BACK now ask MadMapper to step
and nothing is stored. The consequence is honest — the desk cannot *display* where the show
is, because that information never reaches it.

## Ownership

Build and Clean touch only what they can prove is theirs:

- a command that calls this plugin's global (`MM_OSC`, or the legacy `LUX_MM` / `LUX_CUE`
  of the plugins it replaces),
- a single line that is a `SendOSC` to a `/show/…` cell address inside the plugin's ranges,
- a label the plugin generated.

Anything else inside the swept ranges is counted and reported, never overwritten. Build
asks first when it finds macros at all; Clean removes only "ours".

## New macro

One box, two fields — bank and name — as in Lux OSC Cues 0.1.5:

```
Bank  T-11                 Name  WIT
```

The macro it writes is `/show/<bank>/by_name/<name>/play_from_beginning`, labelled
`T11 WIT` (bank tag + name, compacted to fit a pool cell). The bank list is baked from the
live tree; the name list is baked plus whatever the operator has typed since. Before
writing, one gate asks about anything MadMapper did not report — a bank or a name that does
not exist yet — and "Please" creates it anyway, because naming a cue in MadMapper after
building the macro is a legitimate order of work.

## Surfaces

A group's `visible` blacks its whole composite while the children keep their own flags, so
"all surfaces off" is four messages, one per group, and restoring the groups returns each
surface to exactly what it was. Verified on a live show.

## Loading model

The pool object must be imported from the **descriptor** (`plugin/MadMapperOSC.xml`), whose
`ComponentLua` names a file and carries no code. Then `ReloadAllPlugins` (macro 800) re-reads
`madmapper_osc.lua` from the library folder — which is why the whole edit loop is "copy the
file, close the plugin, press 800". Two traps: the reload is skipped while an instance is
running, and an object imported from the embedded component XML can never be refreshed.

The plugin exposes itself as the global `MADMAPPER_OSC`; `_G` writes from plugin code do not
reach command-line Lua, which is how the desk is inspected during development.

## What the plugin deliberately does not do

- **No OSCQuery client.** grandMA3 Lua has no sockets and no HTTP, so the bank list is baked
  and names are baked plus typed.
- **No feedback.** No position, no blackout flag, no remembered look — an OSC line cannot
  hold state, so the desk does not pretend to.
- **No timers, sleeps or callbacks.** A message box returns when it returns.
- **No dead buttons.** Anything that would only work on "the bank MadMapper happens to have
  open" is not written — the 26 per-bank ON/OFF macros of the old design were exactly that.
