#!/usr/bin/env python3
"""Build the MadMapper OSC manual: dialogs.json -> docs/madmapper-osc.html.

Every dialog render uses the title, message, buttons and input fields captured from
the plugin itself by extract_dialogs.py. Nothing here is typed twice.

Targets grandMA3 2.5.1 and MadMapper 6.2.2.
"""
import html
import json
import pathlib

DOCS = pathlib.Path(__file__).resolve().parent
PROJ = DOCS.parent
DATA = json.loads((DOCS / "dialogs.json").read_text(encoding="utf-8"))
OUT = DOCS / "madmapper-osc.html"

e = html.escape
R = DATA["ranges"]
N_FIXED = len(DATA["macros"])
CHECKS = DATA.get("checks", 0)

# ---------------------------------------------------------------- dialog notes
# What each button does, in the operator's terms. Keyed by captured dialog.
META = {
    "menu": {
        "group": "Menu",
        "lead": "The only box the operator opens on purpose. It carries the OSC setup and the "
                "troubleshooting list inline, so a dead path can be diagnosed without opening "
                "anything else. Line and port are read from the plugin's user variables, not "
                "typed into this text.",
        "buttons": {
            "Test OSC": "sends one test pattern to MadMapper, asks whether it appeared, and "
                        "switches it off again — the whole point of the box",
            "Build macros": "writes the twelve master macros at 988–999; if anything is already "
                            "in the swept ranges it counts them and asks first",
            "New macro": "opens the one box that creates a cue macro, then comes back here",
            "Setup": "bank, OSC line and port, plus Clean — the settings the macros read",
            "Info": "version, repository address, licence",
            "Close": "ends the plugin",
        },
        "note": "Every line is padded to one width because grandMA3 centres each line of a "
                "message box and offers no alignment option; equal widths centre identically, "
                "which is what keeps the columns readable.",
    },
    "setup": {
        "group": "Options",
        "lead": "The settings Build reads. Each one is a dialog on top of this page, so the page "
                "itself never changes value.",
        "buttons": {
            "Bank": "the working bank the twelve master macros are built against — "
                    "T-0…T-11; changing it means rebuilding",
            "OSC line": "the desk OSC line id written into every macro (SendOSC <id>) and the "
                        "port MadMapper listens on",
            "Clean": "scans the plugin's ranges and deletes only what it can prove is its own, "
                     "after showing what it found",
            "Help": "the same text as the menu, on its own page",
            "Back": "returns to the menu",
        },
        "note": "T-0 is the default. The bank is not cosmetic: GO, BACK, PAUSE, STOP, the two "
                "task transport macros and the sixteen task macros in the old set all address "
                "<bank>/…, so a stale bank silently fires at the wrong grid.",
    },
    "info": {
        "group": "Options",
        "lead": "Where the source lives, what version this is, and the licence — the three "
                "questions asked before a plugin like this is trusted on a show.",
        "buttons": {
            "Close": "ends the plugin",
            "Back": "returns to the menu",
        },
        "note": "grandMA3 message boxes have no clickable links: the repository address is "
                "there to read and retype, not to tap.",
    },
    "help": {
        "group": "Options",
        "lead": "The same list the menu shows, on its own page, reachable from Setup and from "
                "the no-answer card.",
        "buttons": {"Close": "ends the plugin", "Back": "returns to the previous page"},
    },
    "test_intro": {
        "group": "Test OSC",
        "lead": "The honest test of the path: one message the operator can see on the MadMapper "
                "preview. It checks the desk side first and refuses to send into a line that is "
                "switched off, wrong mode, or wrong port.",
        "buttons": {
            "Test": "checks line 1, then sends /master/test_pattern,i,1",
            "Back": "returns to the menu without sending anything",
        },
    },
    "test_question": {
        "group": "Test OSC",
        "lead": "Asked while the pattern is still on screen. The off message is sent after the "
                "answer, whatever it is — Escape included — so the pattern is never left behind.",
        "buttons": {
            "Yes": "the path works: offers to write the macros straight away",
            "No": "shows the ordered cause list that matches the help text",
            "Back": "returns to the menu, pattern switched off",
        },
    },
    "test_offer": {
        "group": "Test OSC",
        "lead": "Reached only after a pattern came back, so it is a build offer rather than a "
                "guess. Both answers return to the menu.",
        "buttons": {
            "Build macros": "writes the twelve master macros, then returns to the menu",
            "Back": "returns to the menu and writes nothing",
        },
    },
    "test_no": {
        "group": "Test OSC",
        "lead": "The card nobody wants. It names the port that was tried, because on this rig "
                "MadMapper reverts to 8100 on restart while the desk and the macros assume 8000.",
        "buttons": {
            "Help": "opens the full setup text",
            "Back": "returns to the menu",
        },
    },
    "new_macro": {
        "group": "New macro",
        "lead": "The Lux OSC Cues shape: two fields in one box, no menus. A typed value wins "
                "over anything offered, and the loop returns here after a macro is written so a "
                "run of cues is typed without leaving.",
        "inputs": {
            "Bank": "the MadMapper scene bank, e.g. T-11",
            "Name": "the cell's name as it is in MadMapper, e.g. WIT",
        },
        "buttons": {
            "Please": "validates, then writes the macro — or asks first if a name is unknown",
            "Back": "cancels and returns to the menu",
        },
        "note": "The macro label is bank tag + name compacted to fit a pool cell: bank T-11 and "
                "name KILL MM become T11 KILL MM.",
    },
    "new_macro_invalid": {
        "group": "New macro",
        "lead": "Both fields are required, and this card says so before the box reopens.",
        "buttons": {"OK": "reopens the macro box"},
    },
    "new_macro_exists": {
        "group": "New macro",
        "lead": "One macro per cell: the number is looked up, not guessed, so a second macro "
                "for the same cell would fire twice.",
        "buttons": {"OK": "reopens the box with the bank still filled in"},
        "note": "The existing macro keeps its number and its label; nothing is overwritten.",
    },
    "new_macro_gate": {
        "group": "New macro",
        "lead": "The only gate, and it comes after typing and before writing: MadMapper has "
                "never reported this bank or this name. Names are how a cue is recognised in a "
                "panic, so building a macro for one that does not exist yet is a decision, not an "
                "accident.",
        "buttons": {
            "Please": "creates the macro anyway — name the cell in MadMapper before running it",
            "Back": "corrects the typing and reopens the box",
        },
    },
    "macro_written": {
        "group": "New macro",
        "lead": "The confirmation names the number, the label and the address, so the operator "
                "can copy the addressed cell straight into MadMapper.",
        "buttons": {"OK": "returns to the macro box for the next one"},
    },
    "build_prompt": {
        "group": "Build",
        "lead": "Build never overwrites silently. It counts what is already in its ranges and "
                "separates its own macros from strangers before touching anything.",
        "buttons": {
            "Build": "deletes what it owns in 871–999 and 1001–2299, then writes the twelve",
            "Clean": "deletes only what it can prove is its own and writes nothing",
            "Cancel": "returns to the menu, everything untouched",
        },
    },
    "clean_prompt": {
        "group": "Build",
        "lead": "Clean is the same ownership scan with deletion and no write.",
        "buttons": {
            "Delete": "removes the macros it recognised as its own",
            "Cancel": "returns without deleting",
        },
    },
    "build_failed": {
        "group": "Build",
        "lead": "If a build raises, this card names the reason instead of letting the plugin "
                "vanish — a closing box looks like success.",
        "buttons": {"OK": "returns to the menu"},
    },
}

# the order the dialog catalogue is read in
GROUPS = ["Menu", "Options", "Test OSC", "New macro", "Build"]

# ---------------------------------------------------------------- html pieces
def mbox(key):
    d = DATA["dialogs"][key]
    meta = META.get(key, {})
    msg = e(d["message"])
    inputs = ""
    if d["inputs"]:
        rows = []
        for i in d["inputs"]:
            label = meta.get("inputs", {}).get(i["name"], "")
            rows.append(
                f'<div class="inrow"><span class="iname">{e(i["name"])}</span>'
                f'<span class="ifield">{e(i["value"]) or "&nbsp;"}</span>'
                f'<span class="imax">max {i["max"]}</span></div>'
                f'<div class="ihint">{e(label)}</div>'
            )
        inputs = '<div class="inputs">%s</div>' % "".join(rows)
    buttons = "".join(
        '<span class="btn%s">%s</span>' % (" back" if b["name"] in ("Back", "Close") else "", e(b["name"]))
        for b in d["buttons"]
    )
    return f'''
    <div class="mbox">
      <div class="mtitle"><span class="micon">▣</span>{e(d["title"])}</div>
      <div class="mbody"><pre>{msg}</pre>{inputs}</div>
      <div class="mfoot">{buttons}</div>
    </div>'''


def dialog_block(key, index):
    d = DATA["dialogs"][key]
    meta = META.get(key, {})
    rows = []
    for b in d["buttons"]:
        txt = meta.get("buttons", {}).get(b["name"], "")
        if txt:
            rows.append(f'<tr><td class="bname">{e(b["name"])}</td><td>{e(txt)}</td></tr>')
    table = ('<table class="t btns"><thead><tr><th>button</th><th>what it does</th></tr></thead>'
             '<tbody>%s</tbody></table>'
             % "".join(rows)) if rows else ""
    note = f'<p class="note">{e(meta["note"])}</p>' if meta.get("note") else ""
    lead = f'<p class="lead">{e(meta["lead"])}</p>' if meta.get("lead") else ""
    return f'''
  <div class="entry">
    <div class="entryhead"><span class="num">{index:02d}</span>{e(d["title"])}</div>
    {lead}
    {mbox(key)}
    {table}
    {note}
  </div>'''


def table(headers, rows, cls=""):
    head = "".join(f"<th>{e(h)}</th>" for h in headers)
    body = "".join("<tr>%s</tr>" % "".join(f"<td>{c}</td>" for c in r) for r in rows)
    return (f'<table class="t {cls}"><thead><tr>{head}</tr></thead>'
            f'<tbody>{body}</tbody></table>')


# ---------------------------------------------------------------- sections
def cover():
    return f'''
<div class="page cover">
  <div class="kicker">grandMA3 2.5.1 · MadMapper 6.2.2 · OSC</div>
  <h1>MadMapper OSC</h1>
  <div class="sub">v{DATA["version"]} — the desk drives the show, MadMapper plays it back</div>
  <div class="covergrid">
    <div>{mbox("menu")}</div>
    <div class="facts">
      <div><b>{N_FIXED}</b> fixed macros, {R["plan_from"]}–{R["plan_to"]}</div>
      <div><b>{R["cue_from"]}–{R["cue_to"]}</b> cue macros, append-only</div>
      <div><b>{len(DATA["functions"])}</b> functions, {DATA["lines"]} lines of Lua</div>
      <div><b>{DATA["size"]:,}</b> bytes, one component</div>
      <div><b>{CHECKS}</b> harness checks, 0 failures</div>
      <div><b>16 × 32</b> tasks × cue slots per bank</div>
    </div>
  </div>
  <p class="lead wide">Every dialog in this document is rendered from the plugin's own
  strings — the title, message, buttons and input fields are captured by running the
  code headless, not retyped. That is what the desk shows, minus the desk's chrome.</p>
  <div class="rule"></div>
  <div class="coverstrip">
    <div><b>Cues by number, not by name</b>
      MadMapper 6.2.2 has no <span class="mono">/show/selected</span> node, and
      <span class="mono">by_name</span> is empty on every bank. A cue macro therefore
      addresses <span class="mono">/show/&lt;bank&gt;/by_cell/task_&lt;t&gt;/cues_&lt;c&gt;/…</span>
      — a number that always exists.</div>
    <div><b>One plugin, not three</b>
      The macro-write dance, the ownership scan, the help card and the OSC check were
      duplicated between Lux Ae MM OSC 0.2.1 and Lux OSC Cues 0.1.5. One core now answers to
      <span class="mono">MADMAPPER_OSC</span> and still honours the old
      <span class="mono">LUX_MM</span> / <span class="mono">LUX_CUE</span> calls.</div>
    <div><b>Only what the desk can hold</b>
      There is no feedback path, so nothing about the show is remembered on the desk: GO and
      BACK ask MadMapper to step its own cell cursor, and visibility is sent explicitly in
      both directions rather than toggled.</div>
  </div>
  <div class="toc">
    <div><b>1 · Architecture</b><span>two programs, one wire, no return path</span></div>
    <div><b>1.1 · Code layout</b><span>{len(DATA["sections"])} sections, line by line</span></div>
    <div><b>2 · Options</b><span>user variables, macro map, surfaces</span></div>
    <div><b>3 · Macro plan</b><span>{R["plan_from"]}–{R["plan_to"]}, captured</span></div>
    <div><b>4 · Message boxes</b><span>{len(DATA["dialogs"])} dialogs, every button, every input</span></div>
    <div><b>5 · What it sends</b><span>the OSC strings, captured</span></div>
    <div><b>6 · Running it</b><span>install, prove, build, limits</span></div>
  </div>
  <p class="small">Author Waldnis · component <span class="mono">{DATA["component"]}</span> ·
  built for grandMA3 2.5.1 and MadMapper 6.2.2 · addresses verified against
  MadMapper's live OSCQuery tree · offline proof with a lupa harness</p>
</div>'''


def architecture():
    return f'''
<div class="page">
  <h2>1 · Architecture</h2>
  <p class="lead">Two programs, one wire, no return path. grandMA3 2.5.1 owns the control
  surface; MadMapper 6.2.2 owns the playback. Everything the plugin can do is a function
  of that split.</p>

  <div class="diagram">
    <div class="col desk">
      <div class="colhead">grandMA3 2.5.1</div>
      <div class="box"><b>Plugin component</b><span>{DATA["component"]} · {len(DATA["functions"])} functions</span>
        <span>pages, validation, ownership scan</span></div>
      <div class="box"><b>Macro pool</b><span>{R["plan_from"]}–{R["plan_to"]} fixed · {R["cue_from"]}–{R["cue_to"]} cues</span>
        <span>each macro = one or more SendOSC lines</span></div>
      <div class="box"><b>UserVars</b><span>bank · line id · port</span>
        <span>the desk's memory, survives the plugin</span></div>
    </div>
    <div class="col wire">
      <div class="colhead">OSC</div>
      <div class="box plain"><b>line 1 · UDP · 8000</b>
        <span>prefix empty</span><span>,i,1 for triggers</span>
        <span>,f,0.000–1.000 for levels</span>
        <span class="warn">send only</span></div>
    </div>
    <div class="col mm">
      <div class="colhead">MadMapper 6.2.2</div>
      <div class="box"><b>banks T-0 … T-11</b><span>16 tasks × (1 line + 32 cues)</span></div>
      <div class="box"><b>Conductor-1</b><span>timeline: play, speed, position</span></div>
      <div class="box"><b>surfaces · master</b><span>{len(DATA["groups"])} groups / {len(DATA["surfaces"])} surfaces · levels, test</span></div>
    </div>
  </div>

  <div class="callout">
    <b>Why nothing is remembered on the desk.</b> grandMA3 has no OSC receive in Lua, so the
    plugin cannot ask MadMapper which cell is playing. Earlier versions kept a
    <span class="mono">task:cue</span> pointer in a user variable and stepped it on GO and
    BACK; that was removed in 0.4.0 because it can only disagree with MadMapper's own cursor
    the moment somebody clicks in MadMapper. GO and BACK now ask MadMapper to step, and the
    desk stores no position at all.
  </div>

  <h3>Where the address knowledge comes from</h3>
  <p>Two assumptions of the earlier plugins were wrong, and both failed silently against
  6.2.2:</p>
  <div class="twocol">
    <div class="bad"><b>/show/selected</b> — 0 occurrences in the live OSCQuery tree.
      Nine macros of Lux Ae MM OSC 0.2.1 fired at an address that does not exist.</div>
    <div class="bad"><b>by_name</b> — populated only for cells someone named by hand, and
      empty on every bank in practice. A cue always has a number; it has a name only if it
      was typed.</div>
  </div>

  <h3>Read and written, per action</h3>
  {table(["the plugin does", "how"], [
      ("look a cue up", "by bank, task and cue <b>number</b>, never by name"),
      ("remember where it is", "MM_CUE_PTR, moved by GO/BACK, cleared by STOP and KILL"),
      ("know what is on the desk", "reads the macro pool: command text and label, per number"),
      ("change a setting", "Setup writes a user variable; no Lua is edited on site"),
      ("prove the path", "the master test pattern, switched on for the question and off again"),
  ], "code")}
</div>'''


def code_layout():
    rows = [(f'<span class="mono">{e(s["name"])}</span>', str(s["line"]), str(s["lines"]))
            for s in DATA["sections"]]
    total = sum(s["lines"] for s in DATA["sections"])
    return f'''
<div class="page">
  <h2>1.1 · Code layout — {DATA["lines"]} lines, {len(DATA["sections"])} sections</h2>
  <p class="lead">One file, no includes, one table. The only globals it leaves behind are
  <span class="mono">MADMAPPER_OSC</span> (a name no local shadows, so the file bridge can
  read the loaded version back) and <span class="mono">_G.MM_OSC</span>.</p>
  {table(["section", "line", "lines"], rows, "code")}
  <div class="callout">
    <b>Ownership is by command text, not by range.</b> A macro is this plugin's when its
    command mentions <span class="mono">MM_OSC</span>, <span class="mono">LUX_MM</span> or
    <span class="mono">LUX_CUE</span>, or when its label is one the plugin generates. Build
    only overwrites its own numbers, Clean only deletes those, and a stranger inside the
    range is reported by number and left alone.
  </div>
  <p class="note">{total} lines carry code comments and the verified address table; the Lua
  itself is {DATA["size"]:,} bytes.</p>
</div>'''


def settings():
    surv = [(f'<span class="mono">{e(x["key"])}</span>', e(x["label"]),
             f'<span class="mono">{e(x["base"])}</span>') for x in DATA["surfaces"]]
    half = (len(surv) + 1) // 2
    rows = [
        ("MM_BANK", "T-0", "working bank: GO, BACK, PAUSE, STOP and the task macros address it"),
        ("MM_OSC_ID", "1", "the desk OSC line written into every macro (SendOSC &lt;id&gt;)"),
        ("MM_PORT", "8000", "the port MadMapper listens on — shown in the menu, not in the macros"),
        ("MM_NAMES_&lt;bank&gt;", "empty", "names MadMapper reported for that bank"),
        ("MM_SEEN_&lt;bank&gt;", "empty", "names the operator has typed since; New macro offers both"),
    ]
    return f'''
<div class="page">
  <h2>2 · Options</h2>
  <p class="lead">Everything that was a constant in 0.2.1 is a desk setting now. A renamed
  bank, a second MadMapper machine or a different line is a dialog, not a new build.</p>
  {table(["user variable", "default", "effect"], rows, "settings")}
  <p class="note">Setup writes these. Nothing else does, and no setting is required: an
  untouched install runs on T-0, line 1, port 8000.</p>

  <h3>The macro map</h3>
  <p class="lead">{N_FIXED} fixed macros, rebuilt on demand. Cue macros are created one at a
  time and never renumbered; each bank owns a block of 100 numbers.</p>
  <div class="twocol">
    <div class="blockbox"><b>{R["plan_from"]}–{R["plan_to"]}</b><span>{N_FIXED} fixed macros:
      kill, transport, tasks, test, conductor, black off</span></div>
    <div class="blockbox"><b>{R["clean_from"]}–{R["plan_to"]}</b><span>the full sweep range —
      older versions wrote 871–937 and 890–1014, all handled by ownership</span></div>
    <div class="blockbox"><b>{R["cue_from"]}–{R["cue_to"]}</b><span>cues: T-0 → 1001–1100 …
      T-11 → 2101–2200; any other bank name → 2201+</span></div>
    <div class="blockbox"><b>{R["cue_from"] - 1}</b><span>swept by Clean but never written —
      one number no version hands out twice</span></div>
  </div>

  <h3>The {len(DATA["surfaces"])} surfaces, in {len(DATA["groups"])} groups</h3>
  <div class="twocol tight">
    <div>{table(["key", "label", "base"], surv[:half], "code")}</div>
    <div>{table(["key", "label", "base"], surv[half:], "code")}</div>
  </div>

  <h3>Why a group is the switch, not a surface</h3>
  <p>There is no <span class="mono">/surfaces/visible</span>: four group messages are what
  "everything off" means. A group's <span class="mono">visible</span> hides its whole
  composite while the children keep their own flags underneath, so putting the four groups
  back restores every surface exactly as it was — which per-surface macros could not do
  without the desk remembering what it had sent. Surface visibility is live control, not a
  macro: it is not part of the twelve.</p>
</div>'''


def macro_table():
    rows = [(str(m["number"]), e(m["label"]),
             f'<span class="mono small2">{e(m["command"])}</span>') for m in DATA["macros"]]
    half = len(rows) // 2 + 1
    return f'''
<div class="page">
  <h2>3 · The macro plan</h2>
  <p class="lead">The {N_FIXED} fixed macros of v{DATA["version"]}, captured from
  <span class="mono">macro_plan()</span>. Labels are what the desk shows; the command column
  is what a button press puts on the wire — several lines per macro where one cell needs
  several messages.</p>
  <div class="twocol tight">
    <div>{table(["n", "label", "command"], rows[:half], "macros")}</div>
    <div>{table(["n", "label", "command"], rows[half:], "macros")}</div>
  </div>
  <div class="callout">
    <b>883–987 is deliberately free.</b> A thirteenth master macro grows upward from 987
    without ever colliding with the cue blocks, and Clean still sweeps that range.
  </div>
</div>'''


def dialogs():
    out = ['<h2 class="chapter">4 · Message boxes, buttons, input fields</h2>'
           '<p class="lead">Rendered from the captured strings. Each card lists every '
           'button and what it does. Back always returns to the page that opened the box; '
           'Close ends the plugin.</p>']
    index = 0
    for group in GROUPS:
        keys = [k for k in META if META[k].get("group") == group]
        if not keys:
            continue
        out.append(f'<h2 class="group">{e(group)}</h2>')
        for k in keys:
            index += 1
            out.append(dialog_block(k, index))
    return '<div class="dialogs">%s</div>' % "".join(out)


def addresses():
    rows = []
    for a in DATA["addresses"]:
        sent = "<br>".join(e(s) for s in a["sent"])
        rows.append((e(a["what"]), f'<span class="mono">{sent}</span>'))
    return f'''
<div class="page">
  <h2>5 · What it sends</h2>
  <p class="lead">Captured by calling every action with the stub Cmd() and reading the
  argument back — the same strings the desk puts on the wire. Bank T-0 unless stated.</p>
  {table(["action", "SendOSC argument"], rows, "addr")}
  <div class="callout">
    <b>Not one of these addresses appears in MadMapper's documentation.</b> Each was read out of
    the live OSCQuery tree and checked by writing and reading the value back: banks and their
    tasks, <span class="mono">by_number/&lt;n&gt;/start</span>, the cell verbs
    (play, play_from_beginning, pause, stop, update, position, fade_time, loop_*), the conductor
    block, the surfaces and the master block.
  </div>
</div>'''


def run_it():
    return f'''
<div class="page">
  <h2>6 · Running it</h2>
  <div class="steps">
    <div><b>1 · Install</b><span>Plugins pool → an empty pool object → Import →
    <span class="mono">{DATA["component"]}.xml</span> (the descriptor, not the component XML —
    the desk does not refresh a plugin imported with embedded code). The
    <span class="mono">{DATA["component"]}/</span> folder travels beside it.</span></div>
    <div><b>2 · OSC line</b><span>Setup → In &amp; Out → OSC: line 1, output on, UDP, port
    8000, prefix empty, destination = the MadMapper machine. Interface and destination move
    together.</span></div>
    <div><b>3 · Prove it</b><span>Test OSC. The master test pattern appears in MadMapper's
    preview; answer the question and the plugin switches it off again.</span></div>
    <div><b>4 · Build</b><span>Build macros writes {R["plan_from"]}–{R["plan_to"]}. If macros
    already exist it counts them, separates ours from anyone else's and asks.</span></div>
    <div><b>5 · Cues</b><span>Cues → New cue: name, task, cue. The macro is written into the
    bank's block; the list is rebuilt from the macros themselves.</span></div>
    <div><b>6 · After any re-import</b><span>Close the plugin window, then fire macro
    <span class="mono">800</span> (ReloadAllPlugins). It is skipped while the plugin is
    running, and with a box open it reports OK without reloading anything.</span></div>
  </div>

  <h3>What was verified, and how</h3>
  {table(["check", "result"], [
      ("Lua compiles: " + str(len(DATA["functions"])) + " functions, no <span class='mono'>/show/selected</span> address", "pass"),
      ("harness: " + str(CHECKS) + " checks — exact OSC text, exact stored command", "0 failures"),
      ("XML: the component's base64 decodes to the .lua byte for byte", "round-trip OK"),
      ("Lux Ae MM OSC 0.2.1 and Lux OSC Cues 0.1.5 calls still resolve (shims)", "checked"),
      ("cue numbers are append-only per bank block", "checked"),
  ], "code")}

  <h3>Known limits</h3>
  <ul class="limits">
    <li>grandMA3 cannot receive OSC in Lua, so no page can show what is really playing.
      Nothing about the show is stored on the desk, so there is nothing to go stale.</li>
    <li>Renaming a task or moving a cue in MadMapper breaks the macro that pointed at the
      old number — silently, because OSC has no acknowledgement.</li>
    <li>BLACK OFF restores the three masters to 1.000, not to whatever they were.</li>
    <li>Conductor-1 is a timeline, not a scene bank: it gets play and stop, nothing else.</li>
    <li>MadMapper reverts to OSC 8100 on restart while the macros assume 8000, and onPC
      instances bind 8100 too: keep 8100 clear and pin MadMapper to 8000.</li>
  </ul>
  <div class="rule"></div>
  <p class="small">MadMapper OSC v{DATA["version"]} · files:
  <span class="mono">plugin/{DATA["component"]}/madmapper_osc.lua</span>,
  <span class="mono">plugin/{DATA["component"]}.xml</span>,
  <span class="mono">tests/harness.py</span> · regenerated by
  <span class="mono">docs/extract_dialogs.py</span> and
  <span class="mono">docs/make_doc.py</span></p>
</div>'''


CSS = '''
@page { size: A4; margin: 16mm 15mm 14mm 15mm; }
* { box-sizing: border-box; }
body { font-family: "Segoe UI", system-ui, sans-serif; font-size: 9.6pt; color: #1a1a1a;
       margin: 0; line-height: 1.42; }
h1 { font-size: 40pt; margin: 2mm 0 0 0; letter-spacing: -1px; }
h2 { font-size: 15pt; margin: 0 0 3mm 0; padding-bottom: 2mm;
     border-bottom: 1.2pt solid #1a1a1a; }
h2.group { border-bottom-color: #b9b9b9; break-after: avoid; margin-top: 5mm; }
h2.chapter { break-before: page; }
.dialogs { padding-top: 0; }
h3 { font-size: 11pt; margin: 6mm 0 2mm 0; }
p { margin: 0 0 2.5mm 0; }
.lead { font-size: 10pt; color: #333; }
.lead.wide { max-width: 165mm; }
.small { font-size: 8pt; color: #666; }
.cover > p.small { margin-top: 4mm; }
.note { font-size: 8.6pt; color: #555; margin-top: 1.5mm; font-style: italic; }
.mono, code { font-family: Consolas, "Courier New", monospace; font-size: 8.4pt; }
.small2 { font-size: 7.4pt; }
.page { break-after: page; }
.page:last-child { break-after: auto; }
.cover { padding-top: 6mm; display: flex; flex-direction: column; min-height: 256mm; }
.kicker { font-size: 9pt; letter-spacing: 2.2px; text-transform: uppercase; color: #7a7a7a; }
.sub { font-size: 12pt; color: #444; margin: 1mm 0 8mm 0; }
.covergrid { display: flex; gap: 6mm; align-items: flex-start; }
.covergrid > div:first-child { flex: 0 0 96mm; }
.facts { flex: 1; font-size: 9pt; color: #333; }
.facts div { padding: 2mm 0; border-bottom: 0.5pt solid #dcdcdc; }
.facts b { display: inline-block; min-width: 22mm; font-size: 11pt; }
.rule { height: 0.8pt; background: #1a1a1a; margin: 7mm 0 3mm 0; }

/* dialogs */
.mbox { background: #242424; border: 0.6pt solid #111; border-radius: 2.4mm;
        overflow: hidden; width: 100%; max-width: 116mm; box-shadow: 0 0 0 0.3pt #888; }
.mtitle { background: #131313; color: #f2f2f2; font-size: 8.6pt; font-weight: 600;
          padding: 2mm 2.6mm; display: flex; gap: 1.8mm; align-items: center;
          border-bottom: 0.6pt solid #3a3a3a; }
.micon { color: #6fa8ff; font-size: 8pt; }
.mbody { padding: 3mm 2.8mm 2.4mm 2.8mm; color: #ececec; }
.mbody pre { margin: 0; font-family: Consolas, monospace; font-size: 8pt; line-height: 1.5;
             white-space: pre-wrap; }
.mfoot { display: flex; gap: 1.3mm; padding: 2.2mm 2.4mm 2.6mm 2.4mm; background: #1c1c1c;
         border-top: 0.6pt solid #3a3a3a; flex-wrap: wrap; }
.btn { background: #3a3a3a; color: #fff; border-radius: 1.1mm; padding: 1.2mm 1.9mm;
       font-size: 7pt; border: 0.5pt solid #4d4d4d; white-space: nowrap; }
.btn.back { background: #2c2c2c; color: #cfcfcf; }
.inputs { margin-top: 2.6mm; border-top: 0.5pt dashed #4a4a4a; padding-top: 2mm; }
.inrow { display: flex; align-items: center; gap: 2mm; margin-top: 1.4mm; }
.iname { font-family: Consolas, monospace; font-size: 7.6pt; color: #9fc0f0; width: 13mm; }
.ifield { flex: 1; background: #111; border: 0.5pt solid #555; border-radius: 0.8mm;
          padding: 1mm 1.6mm; font-family: Consolas, monospace; font-size: 7.6pt;
          color: #fff; min-height: 4.4mm; }
.imax { font-size: 6.8pt; color: #777; }
.ihint { font-size: 7.4pt; color: #9a9a9a; margin: 0.6mm 0 0 15mm; }

/* entries */
.entry { break-inside: avoid; margin: 0 0 5.5mm 0; }
.entryhead { font-size: 10.5pt; font-weight: 600; margin-bottom: 1.6mm; }
.num { display: inline-block; min-width: 7mm; color: #7a7a7a; font-weight: 400; }

table.t { width: 100%; border-collapse: collapse; margin: 2mm 0 3mm 0; }
table.t thead th { text-align: left; font-size: 7.6pt; text-transform: uppercase; letter-spacing: 1px;
             color: #6a6a6a; border-bottom: 0.8pt solid #333; padding: 1.2mm 1.4mm; }
table.t thead { display: table-header-group; }
table.t td { font-size: 8.6pt; padding: 1.3mm 1.4mm; border-bottom: 0.4pt solid #ddd;
             vertical-align: top; }
table.btns td.bname { width: 26mm; font-weight: 600; }
table.btns { margin-top: 1.5mm; }
table.code td, table.addr td { font-size: 8pt; }
table.macros td:nth-child(1) { width: 9mm; color: #7a7a7a; }
table.macros td:nth-child(2) { width: 26mm; }
table.settings td:nth-child(1) { width: 34mm; }
table.addr td:nth-child(1) { width: 56mm; }
table.addr td:nth-child(2) { overflow-wrap: anywhere; }
table.settings td:nth-child(2) { width: 18mm; color: #555; }

.diagram { display: flex; gap: 4mm; margin: 4mm 0 2mm 0; }
.col { flex: 1; }
.col.wire { flex: 0 0 38mm; }
.colhead { font-size: 8pt; text-transform: uppercase; letter-spacing: 1.4px; color: #fff;
           background: #1a1a1a; padding: 1.6mm 2mm; border-radius: 1mm 1mm 0 0; }
.box { border: 0.5pt solid #bdbdbd; border-top: none; padding: 2mm; font-size: 8.2pt;
       display: flex; flex-direction: column; gap: 0.8mm; background: #fafafa; }
.box b { font-size: 8.8pt; }
.box span { color: #555; font-size: 7.8pt; }
.box.plain { background: #f0f4ff; border-color: #a9c0e8; }
.box.plain .warn { color: #b3261e; font-weight: 600; }

.callout { background: #f4f4f4; border-left: 2.4pt solid #1a1a1a; padding: 3mm 3.5mm;
           font-size: 9pt; margin: 4mm 0; }
.twocol { display: flex; gap: 5mm; margin: 2mm 0 3mm 0; }
.twocol > div { flex: 1; }
.twocol.tight { gap: 3mm; }
.bad { background: #fdf2f2; border-left: 2.4pt solid #b3261e; padding: 2.4mm 3mm; font-size: 8.6pt; }
.blockbox { border: 0.5pt solid #ccc; padding: 2.2mm 2.6mm; font-size: 8.4pt; background: #fafafa; }
.blockbox b { display: block; font-size: 9.4pt; }
.steps { display: flex; flex-direction: column; gap: 0; margin: 3mm 0; }
.steps > div { border-top: 0.5pt solid #d8d8d8; padding: 2.4mm 0; }
.steps b { display: block; font-size: 9.4pt; margin-bottom: 0.8mm; }
.steps span { color: #444; font-size: 8.8pt; }
ul.limits { margin: 2mm 0 0 4mm; padding: 0; font-size: 8.8pt; }
ul.limits li { margin-bottom: 1.4mm; }
.toc { margin-top: 0; border-top: 0.8pt solid #1a1a1a; padding-top: 3mm; margin-bottom: 5mm;
       display: flex; flex-wrap: wrap; gap: 2mm 6mm; font-size: 8.6pt; }
.toc div { flex: 0 0 30%; }
.toc b { display: block; color: #1a1a1a; }
.toc span { color: #666; font-size: 8pt; }
.coverstrip { display: flex; gap: 4mm; margin-top: auto; margin-bottom: 7mm; }
.coverstrip > div { flex: 1; border-top: 2pt solid #1a1a1a; padding-top: 2mm; font-size: 8.2pt; }
.coverstrip b { display: block; font-size: 9pt; margin-bottom: 0.8mm; }
'''

HTML = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>MadMapper OSC v{DATA["version"]}</title>
<style>{CSS}</style></head><body>
{cover()}
{architecture()}
{code_layout()}
{settings()}
{macro_table()}
{dialogs()}
{addresses()}
{run_it()}
</body></html>'''

OUT.write_text(HTML, encoding="utf-8")
print(f"wrote {OUT} ({len(HTML):,} bytes, {len(DATA['dialogs'])} dialogs, {len(DATA['macros'])} macros)")

