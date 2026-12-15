"""Capture every MessageBox of MadMapper OSC verbatim, without a console.

Runs the plugin under lupa with the same stubs the test harness uses, scripts each
page once, and writes dialogs.json: title, message, buttons (value + label) and
input fields (name, default, max length) exactly as the desk will show them.

Rewritten for the V1.6 plugin: component MadMapperOSC, global MADMAPPER_OSC.
Paths are relative to this file, so the project can move.
"""
import json
import re
import sys

from lupa import LuaRuntime

DOCS = __import__("pathlib").Path(__file__).resolve().parent
PROJ = DOCS.parent
LUA = PROJ / "plugin" / "MadMapperOSC" / "madmapper_osc.lua"
OUT = DOCS / "dialogs.json"

SOURCE = LUA.read_text(encoding="utf-8")

lua = LuaRuntime(encoding=None, unpack_returned_tuples=True)

lua.execute(r"""
cmds, boxes = {}, {}
RESPONSES, TEXT_RESPONSES, VARS, MACRO_POOL = {}, {}, {}, {}
function Cmd(s) cmds[#cmds+1] = s
  local n, l = s:match('^Store (%d+) "(.*)"$'); if n then MACRO_POOL[tonumber(n)] = { label = l } end
  local d = s:match('^Delete Macro (%d+)$'); if d then MACRO_POOL[tonumber(d)] = nil end
end
function Printf() end
function MessageBox(t)
  boxes[#boxes+1] = t
  local r = RESPONSES[1]; if r then table.remove(RESPONSES, 1) end
  return r or { success = false }
end
function TextInput(p, d)
  local r = TEXT_RESPONSES[1]; if r ~= nil then table.remove(TEXT_RESPONSES, 1) end
  return r == nil and d or r
end
function UserVars() return "u" end
function GetVar(h, n) return VARS[n] end
function SetVar(h, n, v) VARS[n] = v; return true end
function DataPool()
  return { Macros = setmetatable({}, { __index = function(t, k)
    local rec = MACRO_POOL[k]; if rec == nil then return nil end
    local line = {}
    line.Get = function(self, p) if p == "Command" then return rec.command end end
    line.Set = function(self, p, v) if p == "Command" then rec.command = v end end
    local obj = {}
    obj.Get = function(self, p) if p == "Name" then return rec.label end end
    obj.Children = function() return { line } end
    rawset(t, k, obj); return obj
  end }) }
end
""")

lua.execute(SOURCE)
g = lua.globals()
L = g.MADMAPPER_OSC


def reset(pool=None):
    lua.execute("cmds={} ; boxes={} ; RESPONSES={} ; TEXT_RESPONSES={} ; VARS={} ; MACRO_POOL={}")
    for n, label, cmd in (pool or []):
        lua.execute("MACRO_POOL[%d] = { label = [==[%s]==], command = [==[%s]==] }" % (n, label, cmd))


def respond(*specs):
    parts = []
    for s in specs:
        if isinstance(s, dict):
            ins = ", ".join("%s = [==[%s]==]" % (k, v) for k, v in s.get("inputs", {}).items())
            parts.append("{ success = true, result = %d, inputs = { %s } }" % (s["result"], ins))
        else:
            parts.append("{ success = true, result = %d }" % s)
    lua.execute("RESPONSES = { %s }" % ", ".join(parts))


def texts(*vals):
    lua.execute("TEXT_RESPONSES = { %s }" % ", ".join("[==[%s]==]" % v for v in vals))


def dump():
    out = []
    for b in g.boxes.values():
        bcmds = []
        if b[b"commands"] is not None:
            for c in b[b"commands"].values():
                bcmds.append({"value": int(c[b"value"]), "name": c[b"name"].decode()})
        inputs = []
        if b[b"inputs"] is not None:
            for i in b[b"inputs"].values():
                inputs.append({"name": i[b"name"].decode(),
                               "value": (i[b"value"] or "").decode() if i[b"value"] else "",
                               "max": int(i[b"maxTextLength"] or 0) if i[b"maxTextLength"] else 0})
        out.append({"title": b[b"title"].decode(),
                    "message": b[b"message"].decode(),
                    "icon": (b[b"icon"] or b"").decode() if b[b"icon"] else "",
                    "buttons": bcmds,
                    "inputs": inputs})
    return out


# --- every OSC text the plugin emits, captured by calling each action
def one(fn, *args, setup=None):
    reset()
    if setup:
        lua.execute(setup)
    fn(*args)
    return [c.decode() for c in g.cmds.values()]


addresses = []
cases = [
    ("kill", L.kill, (), None, "KILL ALL (988): three masters to 0, then /show/stop_all"),
    ("go_first", L.go, (), None, "GO (989): MadMapper's next cell in the working bank"),
    ("go_bank", L.go, (), 'VARS["MM_BANK"] = "T-5"', "the same GO after the bank is set to T-5"),
    ("back", L.back, (), None, "BACK (990): the previous cell"),
    ("pause", L.pause, (), 'VARS["MM_CUE_PTR"] = "3:5"', "PAUSE (991): what is playing, paused"),
    ("pause_none", L.pause, (), None, "PAUSE with nothing started - task_current"),
    ("stop", L.stop, (), None, "STOP (992): the working bank stops"),
    ("next_task", L.next_task, (), None, "NEXT TASK (993)"),
    ("prev_task", L.prev_task, (), None, "PREV TASK (994)"),
    ("task_7", L.task_start, (7,), None, "task 7 started by number"),
    ("test_on", L.test_on, (), None, "TEST ON (995)"),
    ("test_off", L.test_off, (), None, "TEST OFF (996)"),
    ("cond_play", L.conductor_play, (), None, "COND PLAY (997)"),
    ("cond_stop", L.conductor_stop, (), None, "COND STOP (998)"),
    ("black_off", L.black_off, (), None, "BLACK OFF (999): the three masters back to 1.000"),
    ("black_on", L.black_on, (), None, "BLACK ON (not a macro): the same three masters to 0"),
    ("tx1_vis", L.vis, (b"TX1", True), None, "TX1 visible on, live"),
    ("opacity", L.opacity, (b"TX1", 0.5), None, "TX1 opacity 0.5, live"),
    ("level", L.master, (b"master_level", 0.5), None, "master_level 0.5, live"),
    ("cue", L.fire_cue, (b"T-0", 3, 7), None, "a cue macro written by New cue"),
]
for key, fn, args, setup, what in cases:
    addresses.append({"key": key, "what": what, "sent": one(fn, *args, setup=setup)})

# KILL ALL is a macro of four lines, not a single call - take it from the plan
reset()
_kill = list(g.MADMAPPER_OSC.macro_plan().values())[0]
addresses[0] = {"key": "kill",
                "what": "KILL ALL (988): three masters to 0, then /show/stop_all",
                "sent": [l.decode() if isinstance(l, bytes) else l
                         for l in _kill[b"lines"].values()]}
reset()
_blackoff = list(g.MADMAPPER_OSC.macro_plan().values())[-1]
for a in addresses:
    if a["key"] == "black_off":
        a["sent"] = [l.decode() if isinstance(l, bytes) else l
                     for l in _blackoff[b"lines"].values()]

captured = {}


def grab_last(key):
    captured[key] = dump()[-1]
    lua.execute("boxes = {}")


# --- one box per page: only what the menu actually reaches
reset(); respond(0); L.main_menu(); grab_last("menu")
reset(); respond(0); L.setup_page(); grab_last("setup")
reset(); respond(0); L.help_page(); grab_last("help")
reset(); respond(0); L.info_page(); grab_last("info")
reset(); respond(0); L.test_page(); grab_last("test_intro")
reset(); respond(0); L.new_macro(); grab_last("new_macro")

# new macro: empty field, a name already taken, the unknown-name gate, the written card
reset(); respond({"result": 1, "inputs": {"Bank": "T-11", "Name": ""}}, 0)
L.new_macro()
captured["new_macro_invalid"] = [b for b in dump() if b["title"].endswith("- try again")][0]
lua.execute("boxes = {}")

reset(pool=[(2101, "T11 WIT", 'SendOSC 1 "/show/T-11/by_name/WIT/play_from_beginning,i,1"')])
respond({"result": 1, "inputs": {"Bank": "T-11", "Name": "WIT"}}, 1, 0)
L.new_macro()
captured["new_macro_exists"] = [b for b in dump() if b["title"].endswith("- exists")][0]
lua.execute("boxes = {}")

reset(); respond({"result": 1, "inputs": {"Bank": "T-99", "Name": "WIT"}}, 0, 0)
L.new_macro()
captured["new_macro_gate"] = [b for b in dump() if "reported" in b["message"]][0]
lua.execute("boxes = {}")

reset(); respond({"result": 1, "inputs": {"Bank": "T-11", "Name": "KILL MM"}}, 1, 0)
L.new_macro()
captured["macro_written"] = [b for b in dump() if "macro written" in b["title"]][0]
lua.execute("boxes = {}")

# test OSC: the question, the build offer, the no-answer card
reset(); respond(1, 1, 0); L.test_page()
allb = dump()
captured["test_question"] = [b for b in allb if "showing" in b["message"]][0]
captured["test_offer"] = [b for b in allb if "macros now" in b["message"]][0]
lua.execute("boxes = {}")
reset(); respond(1, 2, 0); L.test_page()
captured["test_no"] = [b for b in dump() if "No pattern came back" in b["message"]][0]
lua.execute("boxes = {}")

# build prompt with macros already on the desk, clean prompt with a stranger too,
# and the card a failed build shows
reset(pool=[(871, "MM KILL ALL", 'SendOSC 1 "/master/master_video_level,f,0"'),
            (900, "Clear All", "Clear")])
respond(0); L.build_checked(0); grab_last("build_prompt")
reset(pool=[(871, "MM KILL ALL", 'SendOSC 1 "/master/master_video_level,f,0"'),
            (900, "Clear All", "Clear")])
respond(0); L.clean_macros(True); grab_last("clean_prompt")
reset(); respond(0); lua.execute("MADMAPPER_OSC.error_card('the pool refused the store')")
grab_last("build_failed")

# --- architecture facts, straight out of the source
sections = []
for m in re.finditer(r"^-- ---- (.+?) -+$", SOURCE, re.M):
    line = SOURCE[:m.start()].count("\n") + 1
    sections.append({"name": m.group(1).strip(), "line": line})
total = SOURCE.count("\n") + 1
for i, s in enumerate(sections):
    s["end"] = (sections[i + 1]["line"] - 1) if i + 1 < len(sections) else total
    s["lines"] = s["end"] - s["line"] + 1

funcs = sorted(set(re.findall(r"^function MM_OSC\.([A-Za-z0-9_]+)", SOURCE, re.M)))
macro_rows = []
for m in L.macro_plan().values():
    lines = [x.decode() for x in m[b"lines"].values()] if m[b"lines"] is not None else []
    macro_rows.append({"number": int(m[b"number"]),
                       "label": m[b"label"].decode(),
                       "command": "\n".join(lines),
                       "lines": lines})

import subprocess

harness = subprocess.run([sys.executable, str(PROJ / "tests" / "harness.py")],
                         cwd=str(PROJ), capture_output=True, text=True)
checks = sum(1 for ln in harness.stdout.splitlines() if ln.startswith("PASS"))
failures = sum(1 for ln in harness.stdout.splitlines() if ln.startswith("FAIL"))
print(f"harness: {checks} checks, {failures} failures")

doc = {
    "version": L.VERSION.decode(),
    "title": L.PLUGIN_NAME.decode(),
    "component": "MadMapperOSC",
    "checks": checks,
    "harness_failures": failures,
    "size": len(SOURCE.encode()),
    "lines": total,
    "functions": funcs,
    "sections": sections,
    "macros": macro_rows,
    "ranges": {"plan_from": int(L.PLAN_FROM), "plan_to": int(L.PLAN_TO),
               "clean_from": int(L.CLEAN_FROM), "clean_to": int(L.CLEAN_TO),
               "cue_from": int(L.CUE_FROM), "cue_to": int(L.CUE_TO)},
    "surfaces": [{"key": s[b"key"].decode(), "label": s[b"label"].decode(),
                  "group": s[b"group"].decode(), "base": s[b"base"].decode()}
                 for s in L.SURFACES.values()],
    "groups": [{"key": s[b"key"].decode(), "label": s[b"label"].decode(),
                "base": s[b"base"].decode()} for s in L.GROUPS.values()],
    "banks": [b.decode() for b in L.BANKS.values()],
    "dialogs": captured,
    "addresses": addresses,
}

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")

print("captured", len(captured), "dialogs ->", OUT)
for k, v in captured.items():
    print(f"  {k:15s} {v['title']!r:44s} buttons={[b['name'] for b in v['buttons']]}"
          f" inputs={[i['name'] for i in v['inputs']]}")
print("macros:", [(m["number"], m["label"]) for m in macro_rows])
print("addresses:", len(addresses), "| functions:", len(funcs), "| lines:", total)
for a in addresses[:2]:
    print(" ", a["key"], "->", a["sent"][:2])
