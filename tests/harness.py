"""Off-console harness for madmapper_osc.lua (lupa).

Run from the project root:  python tests/harness.py
"""

import pathlib
import sys

from lupa import LuaRuntime

LUA = pathlib.Path(__file__).resolve().parent.parent / "plugin" / "MadMapperOSC" / "madmapper_osc.lua"
SOURCE = LUA.read_text(encoding="utf-8")

lua = LuaRuntime(encoding=None, unpack_returned_tuples=True)
L = lua.execute(SOURCE)
assert L is not None, "chunk returned nil"

lua.execute(r"""
cmds, prints, boxes = {}, {}, {}
RESPONSES = {}
TEXT_RESPONSES = {}
VARS = {}
STORED = {}
MACRO_POOL = {}

CURRENT = nil          -- the macro the destination sits in
function Cmd(s)
  cmds[#cmds+1] = s
  local n, label = s:match('^Store (%d+) "(.*)"$')
  if n then MACRO_POOL[tonumber(n)] = { label = label, lines = {} }; return end
  local d = s:match('^Delete Macro (%d+)$')
  if d then MACRO_POOL[tonumber(d)] = nil; CURRENT = nil; return end
  local dn, li = s:match('^Delete Macro (%d+)%.(%d+)$')
  if dn then
    local rec = MACRO_POOL[tonumber(dn)]
    if rec and rec.lines then table.remove(rec.lines, tonumber(li)) end
    return
  end
  local dest = s:match('^ChangeDestination (%d+)$')
  if dest then CURRENT = tonumber(dest); return end
  if s == "ChangeDestination Macro" or s == "ChangeDestination Root" then CURRENT = nil; return end
  if s == "Insert" and CURRENT ~= nil then
    local rec = MACRO_POOL[CURRENT]
    if rec then rec.lines[#rec.lines+1] = "" end   -- Insert makes an empty line
  end
end

function Printf(fmt, ...)
  local t = {...}
  prints[#prints+1] = string.format(fmt, table.unpack(t))
end

function MessageBox(t)
  boxes[#boxes+1] = t
  local r = RESPONSES[1]
  if r then table.remove(RESPONSES, 1) end
  return r or { success = false }
end

function TextInput(prompt, default)
  local r = TEXT_RESPONSES[1]
  if r ~= nil then table.remove(TEXT_RESPONSES, 1) end
  if r == nil then return default end
  return r
end

function UserVars() return "user" end
function GetVar(h, n) return VARS[n] end
function SetVar(h, n, v) VARS[n] = v; return true end

OSC_LINES = {}
function _mk_osc(t)
  local o = {}
  o.Get = function(self, n) return t[n] end
  return o
end

function DataPool()
  return { OSCData = OSC_LINES, Macros = setmetatable({}, { __index = function(t, k)
    local rec = MACRO_POOL[k]
    if rec == nil then return nil end
    local obj = {}
    local function make_line(i)
      local line = {}
      line.Get = function(self, prop)
        if prop == "Command" then return rec.lines[i] end
      end
      line.Set = function(self, prop, v)
        if prop == "Command" then rec.lines[i] = v; rec.command = v; STORED[k] = v end
      end
      return line
    end
    obj.Get = function(self, prop) if prop == "Name" then return rec.label end end
    obj.Children = function()
      local out = {}
      for i = 1, #(rec.lines or {}) do out[i] = make_line(i) end
      return out
    end
    rawset(t, k, obj)
    return obj
  end }) }
end
""")
g = lua.globals()

fails = []
Q = chr(34)


def check(name, got, want):
    ok = got == want
    if not ok:
        fails.append(f"{name}: got {got!r} want {want!r}")
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"   got={got!r} want={want!r}"))


def reset():
    """Clear the capture buffers, keep the desk's user variables (the pointer is state)."""
    lua.execute("cmds={} ; prints={} ; boxes={} ; RESPONSES={} ; TEXT_RESPONSES={} ; "
                "STORED={} ; MACRO_POOL={}")


def vars_default():
    """Forget every user variable, back to a fresh desk."""
    lua.execute("VARS={}")


def sent():
    return [c.decode() for c in g.cmds.values()]


def printed():
    return [p.decode() for p in g.prints.values()]


def box(title_snip=None):
    items = list(g.boxes.values())
    if title_snip is None:
        return items[-1]
    for b in reversed(items):
        if title_snip.encode() in b[b"title"]:
            return b
    return None


def buttons(b):
    return [c[b"name"].decode() for c in b[b"commands"].values()]


def respond(*specs):
    """specs: an int result, or dict(result=..., inputs={...})."""
    parts = []
    for s in specs:
        if isinstance(s, dict):
            ins = ", ".join('["%s"] = [==[%s]==]' % (k, v) for k, v in s.get("inputs", {}).items())
            sels = ", ".join('["%s"] = %d' % (k, v) for k, v in s.get("selectors", {}).items())
            parts.append("{ success = true, result = %d, inputs = { %s }, selectors = { %s } }"
                         % (s["result"], ins, sels))
        else:
            parts.append("{ success = true, result = %d }" % s)
    lua.execute("RESPONSES = { %s }" % ", ".join(parts))


def texts(*vals):
    lua.execute("TEXT_RESPONSES = { %s }" % ", ".join("[==[%s]==]" % v for v in vals))


def pool(*items):
    """items: (number, label, command) - long brackets, so quotes never escape."""
    src = ["MACRO_POOL = {}"]
    for n, label, cmd in items:
        src.append("MACRO_POOL[%d] = { label = [==[%s]==], lines = { [==[%s]==] }, command = [==[%s]==] }" % (n, label, cmd, cmd))
    lua.execute(" ; ".join(src))


def var(name, value):
    lua.execute('VARS["%s"] = "%s"' % (name, value))


def cmd_of(n):
    rec = g.MACRO_POOL[n]
    if rec is None:
        return None
    return rec[b"command"]


def keys():
    return list(g.MACRO_POOL.keys())


def osc_line(**props):
    """Install a fake desk OSC line 1 with these properties."""
    if not props:
        lua.execute("OSC_LINES = {}")
        return
    items = ", ".join("%s = %s" % (k, ("true" if v else "false") if isinstance(v, bool)
                                    else "[==[%s]==]" % v) for k, v in props.items())
    lua.execute("OSC_LINES = { [1] = _mk_osc{ %s } }" % items)


def cue_addr_text(task, cue):
    return 'SendOSC 1 "/show/T-0/by_cell/task_%d/cues_%d/play_from_beginning,i,1"' % (task, cue)


# ---------------------------------------------------------------- addresses
check("task start address", L.task_addr(b"T-0", 3), b"/show/T-0/tasks/by_number/3/start")
check("task transport", L.tasks_addr(b"T-4", b"go"), b"/show/T-4/tasks/go")
check("cue cell", L.cue_addr(b"T-0", 2, 7, b"play_from_beginning"),
      b"/show/T-0/by_cell/task_2/cues_7/play_from_beginning")
check("current task cell", L.current_addr(b"T-0", b"stop"),
      b"/show/T-0/by_cell/task_current/scenes_1/stop")
check("bank stop", L.bank_stop_addr(b"T-9"), b"/show/T-9/stop_all")
check("global stop", L.stop_all_addr(), b"/show/stop_all")
check("conductor", L.conductor_addr(b"play"), b"/show/Conductor-1/conductor/play")

check("int osc text", L.osc_text(b"/x", b"i", 1.6), b"/x,i,2")
check("float osc text", L.osc_text(b"/x", b"f", 0.5), b"/x,f,0.500")
check("string osc text", L.osc_text(b"/x", b"s", b"T-3"), b"/x,s,T-3")
reset()
L.trigger(b"/show/stop_all")
check("trigger carries ,i,1", sent(), ['SendOSC 1 "/show/stop_all,i,1"'])
reset()
L.send(b"/master/master_level", b"f", 1)
check("float send formats three places", sent(), ['SendOSC 1 "/master/master_level,f,1.000"'])

# regression: the node that made 0.2.1 silently useless
check("no /show/selected address in the source", '"/show/selected' in SOURCE, False)
check("port 8000 never used", '"8000"' in SOURCE, False)

# ---------------------------------------------------------------- transport
reset()
L.go()
check("GO moves MadMapper's cell cursor", sent(),
      ['SendOSC 1 "/show/T-0/by_cell/start_cell_on_next_task,i,1"'])
reset()
L.back()
check("BACK moves it the other way", sent(),
      ['SendOSC 1 "/show/T-0/by_cell/start_cell_on_previous_task,i,1"'])
reset()
L.pause()
check("PAUSE holds the current cell", sent(),
      ['SendOSC 1 "/show/T-0/by_cell/task_current/scenes_1/pause,i,1"'])
reset()
L.stop()
check("STOP is the bank stop", sent(), ['SendOSC 1 "/show/T-0/stop_all,i,1"'])
reset()
L.kill()
check("KILL is one global stop_all", sent(), ['SendOSC 1 "/show/stop_all,i,1"'])

reset()
vars_default()
L.go()
check("GO keeps no state on the desk", "MM_CUE_PTR" in g.VARS, False)
reset()
vars_default()
L.stop()
check("STOP keeps no state either", "MM_CUE_PTR" in g.VARS, False)

reset()
L.task_start(3)
check("task start by number", sent(), ['SendOSC 1 "/show/T-0/tasks/by_number/3/start,i,1"'])
reset()
L.next_task()
check("next task", sent(), ['SendOSC 1 "/show/T-0/tasks/start_next,i,1"'])
reset()
L.prev_task()
check("previous task", sent(), ['SendOSC 1 "/show/T-0/tasks/start_previous,i,1"'])

reset()
L.test_on()
check("test on", sent(), ['SendOSC 1 "/master/test_pattern,i,1"'])
reset()
L.test_off()
check("test off", sent(), ['SendOSC 1 "/master/test_pattern,i,0"'])

reset()
L.conductor_play()
check("conductor play", sent(),
      ['SendOSC 1 "/show/Conductor-1/conductor/play_from_beginning,i,1"'])
reset()
L.conductor_stop()
check("conductor stop", sent(), ['SendOSC 1 "/show/Conductor-1/conductor/stop,i,1"'])

# ---------------------------------------------------------------- surfaces
reset()
vars_default()
check("vis on returns 1", L.vis(b"TX1", True), 1)
check("vis on sends 1", sent(), ['SendOSC 1 "/surfaces/Tracks_-_ALL/TX1/visible,i,1"'])
reset()
check("vis off returns 0", L.vis(b"TX1", False), 0)
check("vis off sends 0", sent(), ['SendOSC 1 "/surfaces/Tracks_-_ALL/TX1/visible,i,0"'])
check("no visibility state kept", "MM_TX1_VIS" in g.VARS, False)
reset()
check("a group is addressable", L.vis(b"SCREENS_ALL", False), 0)
check("group address", sent(), ['SendOSC 1 "/surfaces/Screens_-_ALL/visible,i,0"'])
reset()
check("a screen surface exists", L.vis(b"SC-1", True), 1)
check("SC-1 address", sent(), ['SendOSC 1 "/surfaces/Screens_-_ALL/SC-1/visible,i,1"'])
reset()
L.opacity(b"TT", 1.7)
check("opacity clamps high", sent(), ['SendOSC 1 "/surfaces/VIDEO_-_ALL/TT/opacity,f,1.000"'])
reset()
L.opacity(b"TT", -2)
check("opacity clamps low", sent(), ['SendOSC 1 "/surfaces/VIDEO_-_ALL/TT/opacity,f,0.000"'])
reset()
check("unknown surface returns nil", L.vis(b"NOPE", True), None)
check("twenty-two surfaces", len(list(L.SURFACES.values())), 22)
check("four groups", len(list(L.GROUPS.values())), 4)
check("no surface is a leftover of the old table",
      any(s[b"base"] == b"/surfaces/VIDEO_-_ALL/Screens" for s in L.SURFACES.values()), False)

# ---------------------------------------------------------------- black
reset()
vars_default()
L.black_on()
check("black on: three masters at 0.000", sent(),
      ['SendOSC 1 "/master/master_video_level,f,0.000"',
       'SendOSC 1 "/master/master_dmx_level,f,0.000"',
       'SendOSC 1 "/master/master_audio_level,f,0.000"'])
reset()
L.black_off()
check("black off: three masters at 1.000", sent(),
      ['SendOSC 1 "/master/master_video_level,f,1.000"',
       'SendOSC 1 "/master/master_dmx_level,f,1.000"',
       'SendOSC 1 "/master/master_audio_level,f,1.000"'])
check("no black state kept", "MM_BLACK" in g.VARS, False)

# ---------------------------------------------------------------- bank setting
reset()
vars_default()
L.set_bank(b"T-5")
L.go()
check("GO follows the working bank", sent()[0].startswith('SendOSC 1 "/show/T-5/'), True)
reset()
L.task_start(2)
check("task start follows the working bank", sent(),
      ['SendOSC 1 "/show/T-5/tasks/by_number/2/start,i,1"'])
reset()
L.set_bank(b"T-0")

# ---------------------------------------------------------------- macro plan
plan = list(L.macro_plan().values())
numbers = [m[b"number"] for m in plan]
labels = [m[b"label"] for m in plan]
lines = [list(m[b"lines"].values()) for m in plan]
check("twelve master macros", len(plan), 12)
check("first is KILL ALL", numbers[0], 988)
check("last is BLACK OFF", numbers[-1], 999)
check("contiguous 988-999, no gaps", numbers, list(range(988, 1000)))
check("labels", labels,
      [b"MM KILL ALL", b"MM GO", b"MM BACK", b"MM PAUSE", b"MM STOP",
       b"MM NEXT TASK", b"MM PREV TASK", b"MM TEST ON", b"MM TEST OFF",
       b"MM COND PLAY", b"MM COND STOP", b"MM BLACK OFF"])
check("KILL ALL has four lines", len(lines[0]), 4)
check("KILL ALL: masters first, stop last", lines[0],
      [b'SendOSC 1 "/master/master_video_level,f,0.000"',
       b'SendOSC 1 "/master/master_dmx_level,f,0.000"',
       b'SendOSC 1 "/master/master_audio_level,f,0.000"',
       b'SendOSC 1 "/show/stop_all,i,1"'])
check("BLACK OFF has three lines", len(lines[11]), 3)
check("BLACK OFF restores all three", lines[11],
      [b'SendOSC 1 "/master/master_video_level,f,1.000"',
       b'SendOSC 1 "/master/master_dmx_level,f,1.000"',
       b'SendOSC 1 "/master/master_audio_level,f,1.000"'])
check("the other ten are single-line", [len(x) for x in lines[1:11]], [1] * 10)
check("GO line", lines[1], [b'SendOSC 1 "/show/T-0/by_cell/start_cell_on_next_task,i,1"'])
check("every line is an OSC line", all(l.startswith(b'SendOSC 1 "') for x in lines for l in x), True)
check("no Lua in any line", any(b"Lua " in l for x in lines for l in x), False)
check("exactly two double quotes per line", all(l.count(Q.encode()) == 2 for x in lines for l in x), True)
check("no backslash escapes", any(chr(92).encode() in l for x in lines for l in x), False)
check("plan ends at 999", L.PLAN_TO, 999)
check("clean sweep starts at 871", L.CLEAN_FROM, 871)
check("clean sweep ends at 999", L.CLEAN_TO, 999)
check("plan starts where clean ends", L.PLAN_FROM, 988)
reset()
vars_default()
L.set_bank(b"T-4")
plan4 = list(L.macro_plan().values())
check("plan follows the working bank",
      list(plan4[1][b"lines"].values())[0],
      b'SendOSC 1 "/show/T-4/by_cell/start_cell_on_next_task,i,1"')
L.set_bank(b"T-0")
vars_default()

# ---------------------------------------------------------------- cue numbers
check("T-0 block starts at 1001", L.bank_block(b"T-0"), 1001)
check("T-3 block", L.bank_block(b"T-3"), 1301)
check("T-11 block", L.bank_block(b"T-11"), 2101)
check("Conductor-1 never lands on a T block", L.bank_block(b"Conductor-1"), 2201)
check("T-12 falls in the named block", L.bank_block(b"T-12"), 2201)
check("cue label", L.label_for(b"T-4", b"Acte 1"), b"T4 Acte 1")
check("1000 is never handed out", L.next_cue_number(b"T-0") != 1000, True)

# ---------------------------------------------------------------- ownership and clean
reset()
pool((898, "KILL MM", "Lua " + Q + "LUX_MM.all_off()" + Q),
     (900, "Clear All", "Clear"),
     (1000, "T0 Acte1", 'SendOSC 1 "/show/T-0/by_cell/task_1/cues_1/play_from_beginning,i,1"'),
     (1005, "T0 old", "Lua " + Q + "LUX_CUE.fire('T-0','ALL_ON')" + Q),
     (1510, "My pattern", 'SendOSC 1 "/master/test_pattern,i,1"'),
     (1512, "Stranger", "Go Sequence 4"))
check("scan finds ours: Lua, OSC cue line and legacy LUX_CUE",
      list(L.scan()[0].values()), [898, 1000, 1005])
check("scan leaves a foreign OSC macro alone", list(L.scan()[1].values()), [900, 1510, 1512])

reset()
pool((898, "KILL MM", "Lua " + Q + "LUX_MM.all_off()" + Q),
     (900, "Clear All", "Clear"))
respond(1)
check("clean deletes one", L.clean_macros(), 1)
check("ours gone", 898 in keys(), False)
check("foreign kept", 900 in keys(), True)

reset()
pool((898, "KILL MM", "Lua " + Q + "LUX_MM.all_off()" + Q))
respond(0)
check("clean cancelled", L.clean_macros(), -1)
check("nothing deleted on cancel", 898 in keys(), True)

reset()
pool((898, "KILL MM", "Lua " + Q + "LUX_MM.all_off()" + Q))
L.build_checked()
check("build asks before overwriting", keys(), [898])
check("build prompt names the ranges", b"871-999" in box("macros exist")[b"message"], True)

reset()
respond(1)
check("build writes every master macro", L.build_checked(), 12)
check("988 stored", 988 in keys(), True)
check("999 stored", 999 in keys(), True)
check("stored command is the OSC line", g.STORED[989],
      b'SendOSC 1 "/show/T-0/by_cell/start_cell_on_next_task,i,1"')

reset()
respond(1)
check("limit writes only the first n", L.write_macros(3), (3, 0))
check("only three macros", len(keys()), 3)

# a 0.2.1 macro outside the new plan (949) is still recognised as ours
reset()
pool((949, "MM TEST ON", "Lua " + Q + "LUX_MM.test_pattern_on()" + Q))
check("scan reaches past the new plan", list(L.scan()[0].values()), [949])

# ---------------------------------------------------------------- help and pages
lines = [l.decode() for l in L.help_lines().values()]
check("help fits 56 columns", max(len(l) for l in lines) <= 56, True)
check("help names the port", any("8000" in l for l in lines), True)
check("help ends on the firewall", any("firewall" in l for l in lines), True)
check("help names both ends", ("DESK" in lines[0]) and any("MADMAPPER" in l for l in lines), True)
check("help has the fault order", any("WHY NOTHING ARRIVES" in l for l in lines), True)
check("help fits the box: eleven lines at most", len(lines) <= 11, True)
check("no help line is wider than 46 characters", max(len(l.rstrip()) for l in lines) <= 46, True)
padded = list(lua.execute("local p = MADMAPPER_OSC.pad_lines({'abc', 'abcdef', ''}) return p").values())
check("pad_lines pads every line to one width", {len(x) for x in padded}, {6})
check("help leaves 4/5/6 out until written",
      not any("HOW A CUE IS ADDRESSED" in l or "THE MACROS ARE OSC LINES" in l
              or "NUMBERS" in l for l in lines), True)
reset()
respond(2)
L.help_page()
check("help page buttons", buttons(box("help")), ["Close", "Back"])
check("help shows the version", ("V" + L.VERSION.decode()) in box("help")[b"message"].decode(), True)

# ---------------------------------------------------------------- info page
reset()
vars_default()
respond({"result": 1})                       # Close on the info page
check("info page returns false on Close", L.info_page(), False)
check("info box is titled info", "info" in box("info")[b"title"].decode(), True)
check("info shows the version", ("V" + L.VERSION.decode()) in box("info")[b"message"].decode(), True)
check("info shows the repo", b"https://github.com/waldnis-hub/MadMapper-OSC" in box("info")[b"message"], True)
check("info shows the licence and author", b"MIT" in box("info")[b"message"] and b"Waldnis" in box("info")[b"message"], True)
check("info has Close and Back", buttons(box("info")), ["Close", "Back"])
reset()
respond({"result": 2})                       # Back
check("info page returns true on Back", L.info_page(), True)

reset()
vars_default()
osc_line()
respond(5, 2, 0)                             # menu -> Info -> Back -> Close
L.main()
titles = [b[b"title"].decode() for b in g.boxes.values()]
check("menu -> info -> menu -> end", len(titles), 3)
check("second box is info", "info" in titles[1], True)
check("menu came back from info", ("MadMapper OSC V" + L.VERSION.decode()) in titles[2], True)

# ---------------------------------------------------------------- menu flow
reset()
vars_default()
osc_line()
respond(0)                    # Close on the menu
L.main()
titles = [b[b"title"].decode() for b in g.boxes.values()]
check("one box, then the plugin ends", len(titles), 1)
check("first box is the menu", ("MadMapper OSC V" + L.VERSION.decode()) in titles[0], True)
check("menu buttons: six, no Help", buttons(g.boxes[1]),
      ["Test OSC", "Build macros", "New macro", "Setup", "Info", "Close"])
check("the menu carries the help text",
      b"DESK" in g.boxes[1][b"message"] and b"firewall" in g.boxes[1][b"message"], True)
check("every menu line is padded to the same width",
      len({len(l) for l in g.boxes[1][b"message"].decode().split(chr(10))}), 1)
check("the menu still says what the macros are",
      b"every macro is an OSC line" in g.boxes[1][b"message"], True)
check("menu no longer shows the bank", b"Bank T-0" in g.boxes[1][b"message"], False)
check("menu says the macros are OSC lines",
      b"every macro is an OSC line" in g.boxes[1][b"message"], True)
check("menu shows the OSC line", b"OSC line 1 \xc2\xb7 port 8000" in g.boxes[1][b"message"], True)
check("menu says UDP", b"UDP" in g.boxes[1][b"message"], True)
check("menu no longer lists the macro range", b"988-999" in g.boxes[1][b"message"], False)
check("menu buttons", buttons(g.boxes[1]),
      ["Test OSC", "Build macros", "New macro", "Setup", "Info", "Close"])
check("six buttons on the menu", len(buttons(g.boxes[1])), 6)

reset()
respond(0)
L.main()
check("close ends without writing", len(list(g.cmds.values())), 0)

# ---- Test OSC: 0.2.0 flow
reset()
vars_default()
osc_line()
respond(1, 0)                 # Test OSC -> Back on the intro
L.main()
check("test intro sends nothing", len(list(g.cmds.values())), 0)
check("test intro buttons", buttons(box("test OSC")), ["Test", "Back"])

reset()
osc_line(Port=8000, Mode="UDP", DestinationIP="127.0.0.1", Send=True)
respond(1, 1, 2, 0, 0)        # menu Test OSC -> Test -> No -> Back -> Close
L.main()
check("test sends the pattern then switches it off",
      sent(), ['SendOSC 1 "/master/test_pattern,i,1"',
               'SendOSC 1 "/master/test_pattern,i,0"'])
check("no-answer card names the port", b"OSC input port 8000" in box("no answer")[b"message"], True)
check("no-answer card ends with the fifth line", b"5  Dans le doute, reboot!" in box("no answer")[b"message"], True)
check("desk side reported readable",
      any(b"Desk side: OK" in b[b"message"] for b in g.boxes.values()), True)

reset()
osc_line(Port=8000, Mode="UDP", DestinationIP="127.0.0.1", Send=True)
respond(1, 1, 1, 1, 0)        # Test passed -> Build macros -> (build) -> Close
L.main()
check("a passing test offers the build straight away",
      b"Ca roule!" in box("test OSC")[b"message"], True)
check("build from the test card returns to the menu, not out",
      [b[b"title"].decode() for b in list(g.boxes.values())[-1:]], [("MadMapper OSC V" + L.VERSION.decode())])
check("and Build writes every master macro", len(list(g.MACRO_POOL.keys())), 12)

# ---- a build that raises must not close the plugin
reset()
vars_default()
lua.execute("REAL_BUILD = MADMAPPER_OSC.build_checked")
lua.execute("MADMAPPER_OSC.build_checked = function() error('disk on fire') end")
respond(2, 1, 0)                 # menu -> Build macros -> OK on the card -> Close
L.main()
check("a failing build shows its error", box("build failed") is not None, True)
check("with the message", b"disk on fire" in box("build failed")[b"message"], True)
check("and the menu comes back after it",
      [b[b"title"].decode() for b in list(g.boxes.values())[-2:]][0], "MadMapper OSC - build failed")
lua.execute("MADMAPPER_OSC.build_checked = REAL_BUILD")

# ---- the desk-side check (ported from 0.2.x)
reset()
osc_line(Port=8100, Mode="UDP", DestinationIP="127.0.0.1")
check("wrong port is caught before sending", "port 8100" in (L.line_problem() or b"").decode(), True)
osc_line(Port=8000, Mode="UDP", DestinationIP="Enter IP")
check("empty destination is caught", "no destination" in (L.line_problem() or b"").decode(), True)
osc_line(Port=8000, Mode="TCP", DestinationIP="127.0.0.1")
check("TCP is caught", "must be UDP" in (L.line_problem() or b"").decode(), True)
osc_line(Port=8000, Mode="UDP", DestinationIP="127.0.0.1", Send=False)
check("output off is caught", "output is off" in (L.line_problem() or b"").decode(), True)
osc_line(Port=8000, Mode="UDP", DestinationIP="127.0.0.1", Send=True)
check("a good line has no problem", L.line_problem(), None)

reset()
osc_line(Port=8100, Mode="UDP", DestinationIP="127.0.0.1")
respond(1, 1, 0)              # menu Test OSC -> Test -> Back on the problem card
L.main()
check("a bad line sends nothing at all", len(list(g.cmds.values())), 0)
check("the problem card says nothing was sent",
      b"Nothing sent" in box("test OSC")[b"message"], True)
osc_line()

# ---- the setup page stands on its own (menu button 4)
reset()
vars_default()
respond(0)
L.setup_page()
check("setup page shows bank, line and port",
      b"Bank T-0" in box("setup")[b"message"] and b"port 8000" in box("setup")[b"message"], True)
check("setup page buttons", buttons(box("setup")), ["Bank", "OSC line", "Clean", "Help", "Back"])

# ---------------------------------------------------------------- cue names and New macro
def names_of(bank):
    res = L.names_for(bank)
    if isinstance(res, tuple):
        return list(res[0].values()), res[1]
    return list(res.values()), None


reset()
vars_default()
lst, src = names_of(b"T-11")
check("baked names for T-11", [n[b"display"] for n in lst],
      [b"pattern-1", b"KILL MM", b"WIT"])
check("baked source label", src, b"baked")
check("no baked names for T-0", len(names_of(b"T-0")[0]), 0)

check("a space becomes an underscore", L.name_key(b"KILL MM"), b"KILL_MM")
check("trim then key", L.name_key(b"  WIT  "), b"WIT")
check("empty name is refused", L.name_key(b"   "), None)
check("T-11 is a known bank", L.bank_known(b"T-11"), True)
check("T-99 is not", L.bank_known(b"T-99"), False)
check("WIT is known to T-11", L.name_known(b"T-11", b"WIT"), True)
check("WIT is unknown to T-0", L.name_known(b"T-0", b"WIT"), False)

var("MM_NAMES_T11", "A|Alpha;WIT|WIT")
lst2, src2 = names_of(b"T-11")
check("the helper's list wins", [n[b"display"] for n in lst2], [b"Alpha", b"WIT"])
check("and says so", src2, b"helper")
reset()
vars_default()

# a typed name is remembered, so the selector grows next time
reset()
vars_default()
L.seen_add(b"T-0", b"Acte 1")
lst3, src3 = names_of(b"T-0")
check("a typed name is cached", [n[b"key"] for n in lst3], [b"Acte_1"])
check("and marked as typed", src3, b"baked+typed")
check("it is known from then on", L.name_known(b"T-0", b"Acte_1"), True)
L.seen_add(b"T-0", b"Acte 1")
check("no duplicates in the cache", len(names_of(b"T-0")[0]), 1)
reset()
vars_default()

# request_names
reset()
check("no helper line, nothing sent", L.request_names(), False)
check("and no OSC went out", len(list(g.cmds.values())), 0)
var("MM_HELPER_LINE", "2")
reset()
check("with a helper line, a refresh is asked", L.request_names(), True)
check("refresh text", sent(), ['SendOSC 2 "/luxmm/refresh,i,1"'])
reset()
vars_default()

# ---- one box, two fields, like Lux OSC Cues 0.1.5
reset()
vars_default()
respond({"result": 1, "inputs": {"Bank": "T-11", "Name": "WIT"}})
e = L.new_macro_box()
check("the box returns bank and name", (e[b"bank"], e[b"name"], e[b"key"]),
      (b"T-11", b"WIT", b"WIT"))
reset()
respond({"result": 1, "inputs": {"Bank": "T-11", "Name": "KILL MM"}})
e = L.new_macro_box()
check("a name with a space is keyed", e[b"key"], b"KILL_MM")
reset()
respond(0)
check("Back returns nil", L.new_macro_box(), None)
reset()
respond({"result": 1, "inputs": {"Bank": "T-11", "Name": ""}})
check("an empty name is refused", L.new_macro_box(), False)
check("and the box says what it needs", b"Need both" in box("try again")[b"message"], True)

# ---- creating, then straight back to the box
reset()
vars_default()
respond({"result": 1, "inputs": {"Bank": "T-11", "Name": "KILL MM"}},
        1,                                   # OK on "macro written"
        0)                                   # Back on the box
check("new_macro wrote a macro", L.new_macro(), True)
check("into T-11's block", 2101 in keys(), True)
check("label is bank + name", g.MACRO_POOL[2101][b"label"], b"T11 KILL MM")
check("the line is OSC, by_name, encoded", cmd_of(2101),
      b'SendOSC 1 "/show/T-11/by_name/KILL_MM/play_from_beginning,i,1"')
check("the name was remembered", L.name_known(b"T-11", b"KILL_MM"), True)
check("the box reopens after writing",
      [b[b"title"].decode() for b in list(g.boxes.values())[-2:]],
      ["MadMapper OSC - macro written", "MadMapper OSC - new macro"])

reset()
vars_default()
respond({"result": 1, "inputs": {"Bank": "T-11", "Name": "KILL MM"}}, 1,
        {"result": 1, "inputs": {"Bank": "T-11", "Name": "WIT"}}, 1,
        0)
check("two macros in one visit", L.new_macro(), True)
check("both numbers used", sorted(k for k in keys()), [2101, 2102])
check("with their own labels", (g.MACRO_POOL[2101][b"label"], g.MACRO_POOL[2102][b"label"]),
      (b"T11 KILL MM", b"T11 WIT"))

# a name already taken: box says so, then reopens
reset()
pool((2101, "T11 WIT", 'SendOSC 1 "/show/T-11/by_name/WIT/play_from_beginning,i,1"'))
respond({"result": 1, "inputs": {"Bank": "T-11", "Name": "WIT"}},
        1,                                            # OK on "already has macro"
        {"result": 1, "inputs": {"Bank": "T-11", "Name": "pattern-1"}},
        1,                                            # OK on "macro written"
        0)
check("a taken name is refused then retried", L.new_macro(), True)
check("the second name landed", g.MACRO_POOL[2102][b"label"], b"T11 pattern-1")

# ---- the gate: after typing, before writing
reset()
vars_default()
respond({"result": 1, "inputs": {"Bank": "T-11", "Name": "NOWHERE"}},
        0,                                   # Back on the gate: correct the typing
        0)                                   # Back on the box
check("unknown name: Back means no macro", L.new_macro(), False)
check("nothing was written", len(keys()), 0)
check("the gate names the cue", any(b"NOWHERE" in b[b"message"] for b in g.boxes.values()), True)

reset()
vars_default()
respond({"result": 1, "inputs": {"Bank": "T-11", "Name": "NOWHERE"}},
        1,                                   # Please = create anyway
        1,                                   # OK on "macro written"
        0)
check("unknown name: Please creates it", L.new_macro(), True)
check("and it is written", g.MACRO_POOL[2101][b"label"], b"T11 NOWHERE")

reset()
vars_default()
respond({"result": 1, "inputs": {"Bank": "T-99", "Name": "WIT"}}, 0, 0)
check("unknown bank: Back stops it", L.new_macro(), False)
reset()
vars_default()
respond({"result": 1, "inputs": {"Bank": "T-99", "Name": "WIT"}}, 1, 1, 0)
check("unknown bank: Please writes to it", L.new_macro(), True)
check("into the shared 2201 block", 2201 in keys(), True)
check("the gate can name both", any(b"bank 'T-99'" in b[b"message"] for b in g.boxes.values()), True)

# by_name macros are read and owned like the others
reset()
pool((2101, "T11 other", 'SendOSC 1 "/show/T-11/by_name/pattern-1/play_from_beginning,i,1"'))
cues = list(L.read_cues()[0].values())
check("read_cues sees a by_name macro", [(c[b"bank"], c[b"name"]) for c in cues],
      [(b"T-11", b"pattern-1")])
check("and calls it ours", list(L.scan()[0].values()), [2101])

print()
if fails:
    print(f"{len(fails)} failure(s)")
    for f in fails:
        print("  " + f)
    sys.exit(1)
print("0 failure(s)")
