-- MadMapper OSC V1.6 - a grandMA3 2.5.1 plugin that writes MadMapper 6.2.2 macros
--
-- One job: turn the desk's cue list into OSC lines that MadMapper understands.
-- Every macro it writes is a plain `SendOSC <line> "<address>,<tag>,<value>"` line,
-- never Lua, so a macro can be read and corrected in the pool at 03:00.
--
-- The address space was read out of MadMapper's live OSCQuery tree, not from
-- documentation. Two findings drive the design:
--   * /show/selected does not exist in this build - nothing may target it
--   * by_name lists only the cells that were NAMED in MadMapper; a cue macro is
--     addressed by bank + name (New macro) or by task + cue number, which always
--     exists
--
-- Nothing about the show is kept on the desk: GO and BACK ask MadMapper to step its
-- own cell cursor, and surface visibility is sent in both directions rather than
-- toggled. An OSC line cannot hold state, so the plugin does not pretend to.
--
-- What the plugin owns in the pool:
--   988-999    the twelve master macros, rewritten by Build
--   1001-2299  cue macros written by New macro (T-n -> 1001 + 100n)
--   871-999    swept by Build and Clean; 883-987 stays free for a thirteenth master
--
-- The global is exposed twice: MM_OSC for the plugin's own code, MADMAPPER_OSC so the
-- desk's command line can inspect it (_G writes from plugin code do not reach
-- command-line Lua).
--
-- Author: Waldnis

local MM_OSC = {}

MM_OSC.PLUGIN_NAME = "MadMapper OSC"
-- Two-part on purpose: V1.6, V1.7, ... - never V1.6.0 on the desk.
MM_OSC.VERSION = "1.6"

-- ---- OSC -------------------------------------------------------------------
-- OSC line id in grandMA3 (Setup > In & Out > OSC), overridable in Setup.
MM_OSC.OSC_ID_DEFAULT = 1
-- MadMapper's OSC input. Its OSCQuery tree answers on the same number, so 8000 is
-- both: there is no separate "web server port" to avoid.
MM_OSC.OSC_PORT_DEFAULT = 8000

-- ---- fixed macro numbers ---------------------------------------------------
MM_OSC.N = {
  KILL = 988, GO = 989, BACK = 990, PAUSE = 991, STOP = 992,
  NEXT_TASK = 993, PREV_TASK = 994, TEST_ON = 995, TEST_OFF = 996,
  COND_PLAY = 997, COND_STOP = 998, BLACK_OFF = 999,
}
-- The twelve master macros sit immediately below the cue block and end on 999.
-- 883-987 is deliberately free: a thirteenth master macro grows upward from 987.
MM_OSC.PLAN_FROM = MM_OSC.N.KILL
MM_OSC.PLAN_TO   = MM_OSC.N.BLACK_OFF
-- Clean sweeps further than the plan: earlier releases wrote 871-937 and 890-1014.
-- The sweep stops at 999 because the cue block owns 1001 and up.
MM_OSC.CLEAN_FROM = 871
MM_OSC.CLEAN_TO   = 999
-- Cue macros: the first one is 1001, so master and cue never touch.
MM_OSC.LEGACY_CUE_FROM = 1000  -- swept, never written
MM_OSC.CUE_FROM = 1001
MM_OSC.CUE_TO = 2299
-- A bank whose name carries a number n owns 1001 + n*100 .. +99 (T-0 1001, T-11 2101).
-- A name without a number (Conductor-1 has none after the dash) falls in the
-- shared 2200 block.
MM_OSC.CUE_BANK_STEP = 100
MM_OSC.CUE_NAMED_BASE = 2201

-- ---- the show's shape (verified) -------------------------------------------
MM_OSC.TASK_COUNT = 16
MM_OSC.CUES_PER_TASK = 32
MM_OSC.CONDUCTOR = "Conductor-1"
-- Scene banks. Conductor-1 is not one of them: it is a timeline, handled apart.
MM_OSC.BANKS = { "T-0", "T-1", "T-2", "T-3", "T-4", "T-5",
              "T-6", "T-7", "T-8", "T-9", "T-10", "T-11" }

-- key   : stable identifier, used in the user-variable name
-- label : what the desk shows
-- base  : OSC address of the surface (verified against OSCQuery)
-- Four groups, twenty-two surfaces. A group's `visible` hides its whole
-- composite and the children keep their own flags, so four messages switch
-- everything off and four switch it back exactly as it was.
MM_OSC.GROUPS = {
  { key = "TRACKS_ALL",  label = "TRACKS ALL",  base = "/surfaces/Tracks_-_ALL" },
  { key = "TOTEMS_ALL",  label = "TOTEMS ALL",  base = "/surfaces/Totems_-_ALL" },
  { key = "SCREENS_ALL", label = "SCREENS ALL", base = "/surfaces/Screens_-_ALL" },
  { key = "VIDEO_ALL",   label = "VIDEO ALL",   base = "/surfaces/VIDEO_-_ALL" },
}

MM_OSC.SURFACES = {
  { key = "TX1",  label = "TX1", group = "TRACKS_ALL",  base = "/surfaces/Tracks_-_ALL/TX1" },
  { key = "TX2",  label = "TX2", group = "TRACKS_ALL",  base = "/surfaces/Tracks_-_ALL/TX2" },
  { key = "TX3",  label = "TX3", group = "TRACKS_ALL",  base = "/surfaces/Tracks_-_ALL/TX3" },
  { key = "TX4",  label = "TX4", group = "TRACKS_ALL",  base = "/surfaces/Tracks_-_ALL/TX4" },
  { key = "TX5",  label = "TX5", group = "TRACKS_ALL",  base = "/surfaces/Tracks_-_ALL/TX5" },
  { key = "TX6",  label = "TX6", group = "TRACKS_ALL",  base = "/surfaces/Tracks_-_ALL/TX6" },
  { key = "T1",   label = "T1",  group = "TOTEMS_ALL",  base = "/surfaces/Totems_-_ALL/T1" },
  { key = "T2",   label = "T2",  group = "TOTEMS_ALL",  base = "/surfaces/Totems_-_ALL/T2" },
  { key = "SC-1", label = "SC-1", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/SC-1" },
  { key = "SC-2", label = "SC-2", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/SC-2" },
  { key = "SC-3", label = "SC-3", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/SC-3" },
  { key = "SC-4", label = "SC-4", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/SC-4" },
  { key = "SC-5", label = "SC-5", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/SC-5" },
  { key = "SC-6", label = "SC-6", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/SC-6" },
  { key = "ST-1", label = "ST-1", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/ST-1" },
  { key = "ST-2", label = "ST-2", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/ST-2" },
  { key = "ST-3", label = "ST-3", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/ST-3" },
  { key = "ST-4", label = "ST-4", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/ST-4" },
  { key = "ST-5", label = "ST-5", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/ST-5" },
  { key = "ST-6", label = "ST-6", group = "SCREENS_ALL", base = "/surfaces/Screens_-_ALL/ST-6" },
  { key = "TX",   label = "TX (video)", group = "VIDEO_ALL", base = "/surfaces/VIDEO_-_ALL/TX" },
  { key = "TT",   label = "TT (video)", group = "VIDEO_ALL", base = "/surfaces/VIDEO_-_ALL/TT" },
}

local Q = string.char(34)

-- ---- settings (user variables, so the desk can change them) -----------------

local function uv() return UserVars() end

function MM_OSC.get_str(name, default)
  local v = GetVar(uv(), name)
  if v == nil then return default end
  v = tostring(v)
  if v == "" then return default end
  return v
end

function MM_OSC.set_str(name, v) SetVar(uv(), name, tostring(v)) end

function MM_OSC.get_num(name, default)
  local v = GetVar(uv(), name)
  if v == nil then return default end
  local n = tonumber(v)
  if n == nil then return default end
  return n
end

function MM_OSC.set_num(name, v) SetVar(uv(), name, v) end

function MM_OSC.bank() return MM_OSC.get_str("MM_BANK", "T-0") end
function MM_OSC.set_bank(name) MM_OSC.set_str("MM_BANK", tostring(name)) end
function MM_OSC.osc_id() return math.floor(MM_OSC.get_num("MM_OSC_ID", MM_OSC.OSC_ID_DEFAULT)) end
function MM_OSC.port() return math.floor(MM_OSC.get_num("MM_PORT", MM_OSC.OSC_PORT_DEFAULT)) end

local function prop(obj, name)
  if obj == nil then return nil end
  local ok, v = pcall(function() return obj:Get(name) end)
  if ok then return v end
  return nil
end

-- The desk's own OSC line, read back before a test: MadMapper cannot report a
-- missing line, and "nothing arrives" is usually a desk-side setting.
function MM_OSC.osc_line()
  local ok, pool = pcall(function() return DataPool().OSCData end)
  if not ok or pool == nil then return nil end
  local ok2, line = pcall(function() return pool[MM_OSC.osc_id()] end)
  if ok2 then return line end
  return nil
end

function MM_OSC.line_problem()
  local line = MM_OSC.osc_line()
  if line == nil then return nil end          -- not readable: no verdict to give

  local dest = prop(line, "DestinationIP")
  if type(dest) == "string" then
    local d = dest:gsub("%s+$", "")
    if d == "" or d:find("Enter", 1, true) then
      return "OSC line " .. tostring(MM_OSC.osc_id()) .. ": no destination IP"
    end
  end

  local port = tonumber(prop(line, "Port"))
  if port ~= nil and port ~= MM_OSC.port() then
    return "OSC line " .. tostring(MM_OSC.osc_id()) .. ": port " .. tostring(port)
      .. ", expected " .. tostring(MM_OSC.port())
  end

  local mode = prop(line, "Mode")
  if type(mode) == "string" and mode:upper():find("TCP", 1, true) then
    return "OSC line " .. tostring(MM_OSC.osc_id()) .. ": mode TCP, must be UDP"
  end

  for _, nm in ipairs({ "Send", "SendCommand", "EnableOutput", "Output" }) do
    local v = prop(line, nm)
    if v == false or v == 0 then
      return "OSC line " .. tostring(MM_OSC.osc_id()) .. ": output is off"
    end
  end
  return nil
end

-- Looks are (task:cue) pairs the operator points at, never hardcoded task numbers.
-- looks retired in 1.0.0: the ALL ON and WIT macros are gone.

-- ---- addresses (pure, so the harness can assert them) ----------------------

function MM_OSC.task_addr(bank, n)
  return "/show/" .. tostring(bank) .. "/tasks/by_number/" .. tostring(n) .. "/start"
end

function MM_OSC.tasks_addr(bank, action)
  return "/show/" .. tostring(bank) .. "/tasks/" .. tostring(action)
end

function MM_OSC.cue_addr(bank, task, cue, action)
  return "/show/" .. tostring(bank) .. "/by_cell/task_" .. tostring(task)
    .. "/cues_" .. tostring(cue) .. "/" .. tostring(action)
end


-- Whatever the grid is on right now. Readable through the same tree as any task.
function MM_OSC.current_addr(bank, action)
  return "/show/" .. tostring(bank) .. "/by_cell/task_current/scenes_1/" .. tostring(action)
end

function MM_OSC.bank_stop_addr(bank) return "/show/" .. tostring(bank) .. "/stop_all" end
function MM_OSC.stop_all_addr() return "/show/stop_all" end
function MM_OSC.conductor_addr(action)
  return "/show/" .. MM_OSC.CONDUCTOR .. "/conductor/" .. tostring(action)
end

-- ---- OSC text --------------------------------------------------------------

function MM_OSC.osc_text(addr, tag, value)
  if tag == "i" then
    return addr .. ",i," .. tostring(math.floor((tonumber(value) or 0) + 0.5))
  elseif tag == "f" then
    return addr .. ",f," .. string.format("%.3f", tonumber(value) or 0)
  elseif tag == "s" then
    return addr .. ",s," .. tostring(value)
  end
  return addr .. "," .. tostring(tag)
end

function MM_OSC.send(addr, tag, value)
  local text = MM_OSC.osc_text(addr, tag, value)
  Cmd('SendOSC ' .. tostring(MM_OSC.osc_id()) .. ' "' .. text .. '"')
  return text
end

-- Triggers are stateless in MadMapper: they take a message and ignore the payload,
-- but a bare address is refused, so every one of them carries ,i,1.
function MM_OSC.trigger(addr)
  return MM_OSC.send(addr, "i", 1)
end

-- A macro line is the OSC text itself: the pool shows the address, so the operator
-- can edit a task or a cue number there. The line id is baked in at Build time.
function MM_OSC.macro_line(text)
  return "SendOSC " .. tostring(MM_OSC.osc_id()) .. " " .. Q .. tostring(text) .. Q
end

-- MadMapper's own cell cursor: GO/BACK move it, so no pointer is kept on the desk.
function MM_OSC.grid_addr(bank, action)
  return "/show/" .. tostring(bank) .. "/by_cell/" .. tostring(action)
end

-- ---- looks and transport ---------------------------------------------------

-- KILL is the only true stop: the bank's own stop_all plus the global one, so a
-- parallel bank cannot keep playing.
function MM_OSC.kill()
  local addr = MM_OSC.stop_all_addr()
  MM_OSC.trigger(addr)
  Printf("KILL: global stop_all (macro is one OSC line)")
  return addr
end

-- Black is not a toggle: an OSC line cannot hold state, so the desk must not
-- either. Two macros, 988 and 999, say which way it goes.
function MM_OSC.black(on)
  local v = on and 0 or 1
  for _, name in ipairs({ "master_video_level", "master_dmx_level", "master_audio_level" }) do
    MM_OSC.send("/master/" .. name, "f", v)
  end
  Printf("BLACK %s (video, dmx, audio)", on and "on" or "off")
  return v
end

function MM_OSC.black_on() return MM_OSC.black(true) end
function MM_OSC.black_off() return MM_OSC.black(false) end

-- GO and BACK move MadMapper's cell cursor, which is why they can be a single OSC
-- line with no state on the desk. Which cell comes next is decided by MadMapper.
function MM_OSC.go()
  local addr = MM_OSC.grid_addr(MM_OSC.bank(), "start_cell_on_next_task")
  MM_OSC.trigger(addr)
  Printf("GO: next cell of %s", MM_OSC.bank())
  return addr
end

function MM_OSC.back()
  local addr = MM_OSC.grid_addr(MM_OSC.bank(), "start_cell_on_previous_task")
  MM_OSC.trigger(addr)
  Printf("BACK: previous cell of %s", MM_OSC.bank())
  return addr
end


-- PAUSE holds whatever cell the grid has selected, through task_current.
function MM_OSC.pause()
  local addr = MM_OSC.current_addr(MM_OSC.bank(), "pause")
  MM_OSC.trigger(addr)
  Printf("PAUSE: current cell of %s", MM_OSC.bank())
  return addr
end

function MM_OSC.stop()
  local addr = MM_OSC.bank_stop_addr(MM_OSC.bank())
  MM_OSC.trigger(addr)
  Printf("STOP: %s", MM_OSC.bank())
  return addr
end

function MM_OSC.next_task()
  local addr = MM_OSC.tasks_addr(MM_OSC.bank(), "start_next")
  MM_OSC.trigger(addr)
  Printf("NEXT TASK")
  return addr
end

function MM_OSC.prev_task()
  local addr = MM_OSC.tasks_addr(MM_OSC.bank(), "start_previous")
  MM_OSC.trigger(addr)
  Printf("PREV TASK")
  return addr
end

function MM_OSC.task_start(n)
  n = tonumber(n) or 1
  local addr = MM_OSC.task_addr(MM_OSC.bank(), n)
  MM_OSC.trigger(addr)
  Printf("TASK %d", n)
  return addr
end

function MM_OSC.test_on()
  local text = MM_OSC.send("/master/test_pattern", "i", 1)
  Printf("TEST ON")
  return text
end

function MM_OSC.test_off()
  local text = MM_OSC.send("/master/test_pattern", "i", 0)
  Printf("TEST OFF")
  return text
end

function MM_OSC.conductor_play()
  local addr = MM_OSC.conductor_addr("play_from_beginning")
  MM_OSC.trigger(addr)
  Printf("CONDUCTOR PLAY")
  return addr
end

function MM_OSC.conductor_stop()
  local addr = MM_OSC.conductor_addr("stop")
  MM_OSC.trigger(addr)
  Printf("CONDUCTOR STOP")
  return addr
end

-- ---- surfaces --------------------------------------------------------------

-- Groups are surfaces too: a group's visible hides its whole composite, which is
-- how four messages switch every surface off.
function MM_OSC.surface(key)
  for i, s in ipairs(MM_OSC.SURFACES) do
    if s.key == key then return s, i end
  end
  for i, g in ipairs(MM_OSC.GROUPS) do
    if g.key == key then return g, i end
  end
  return nil
end

-- Explicit, not a toggle: one macro for visible 1, one for visible 0, so the pool
-- says which way it goes and no state has to be remembered.
function MM_OSC.vis(key, on)
  local s = MM_OSC.surface(key)
  if s == nil then
    Printf("unknown surface: %s", tostring(key))
    return nil
  end
  MM_OSC.send(s.base .. "/visible", "i", on and 1 or 0)
  Printf("%s %s", s.label, on and "visible" or "hidden")
  return on and 1 or 0
end

function MM_OSC.opacity(key, value)
  local s = MM_OSC.surface(key)
  if s == nil then return nil end
  local v = tonumber(value) or 1
  if v < 0 then v = 0 end
  if v > 1 then v = 1 end
  MM_OSC.set_num("MM_" .. s.key .. "_OPACITY", v)
  MM_OSC.send(s.base .. "/opacity", "f", v)
  Printf("%s opacity %.3f", s.label, v)
  return v
end

-- ---- master ----------------------------------------------------------------

function MM_OSC.master(param, value, tag)
  local text = MM_OSC.send("/master/" .. tostring(param), tag or "f", value)
  Printf("/master/%s = %s", tostring(param), tostring(value))
  return text
end

-- ---- cue names -------------------------------------------------------------
-- Baked from MadMapper's OSCQuery tree when this plugin was built. Only cues that
-- were NAMED in MadMapper appear in that tree: T-11 has three, the other banks
-- none. A helper can rewrite the user variable MM_NAMES_<tag> at run time and that
-- wins (format "KEY|Display;KEY|Display"); the baked list is the fallback, so the
-- dialog never goes empty because the helper is not running.
MM_OSC.BAKED_NAMES = {
  ["T-11"] = { { key = "pattern-1", display = "pattern-1" },
               { key = "KILL_MM",   display = "KILL MM" },
               { key = "WIT",       display = "WIT" } },
}

function MM_OSC.names_var(bank) return "MM_NAMES_" .. MM_OSC.bank_tag(bank) end

function MM_OSC.seen_var(bank) return "MM_SEEN_" .. MM_OSC.bank_tag(bank) end

-- Remember a name the operator typed, so the selector grows instead of staying
-- empty until a helper exists. Cleared by nothing; harmless if it goes stale.
function MM_OSC.seen_add(bank, display)
  local key = MM_OSC.name_key(display)
  if key == nil then return end
  local raw = MM_OSC.get_str(MM_OSC.seen_var(bank), "")
  for k in raw:gmatch("[^;]+") do if k == key then return end end
  MM_OSC.set_str(MM_OSC.seen_var(bank), raw == "" and key or (raw .. ";" .. key))
end

function MM_OSC.names_for(bank)
  local out, source = {}, "baked"
  local raw = MM_OSC.get_str(MM_OSC.names_var(bank), "")
  if raw ~= "" then
    for key, disp in raw:gmatch("([^|;]+)|([^;]+)") do
      out[#out + 1] = { key = key, display = disp }
    end
    source = "helper"
  else
    for _, it in ipairs(MM_OSC.BAKED_NAMES[bank] or {}) do
      out[#out + 1] = { key = it.key, display = it.display }
    end
  end
  local seen = MM_OSC.get_str(MM_OSC.seen_var(bank), "")
  if seen ~= "" then
    local have = {}
    for _, n in ipairs(out) do have[n.key] = true end
    local added = 0
    for key in seen:gmatch("[^;]+") do
      if not have[key] then
        out[#out + 1] = { key = key, display = (key:gsub("_", " ")) }
        have[key] = true
        added = added + 1
      end
    end
    if added > 0 then source = source .. "+typed" end
  end
  return out, source
end

function MM_OSC.name_known(bank, key)
  local names = MM_OSC.names_for(bank)
  for _, n in ipairs(names) do if n.key == key then return true end end
  return false
end

function MM_OSC.bank_known(bank)
  for _, b in ipairs(MM_OSC.BANKS) do if b == tostring(bank) then return true end end
  return false
end

-- MadMapper keys a name by replacing spaces with underscores: "KILL MM" is
-- addressed as KILL_MM, while its DESCRIPTION keeps the space.
function MM_OSC.name_key(text)
  local t = tostring(text or ""):gsub("^%s+", ""):gsub("%s+$", "")
  t = t:gsub("%s", "_")
  if t == "" then return nil end
  return t
end

function MM_OSC.name_used(bank, key)
  local cues = MM_OSC.read_cues()
  for _, it in ipairs(cues) do
    if it.bank == bank and it.name == key then return it.number end
  end
  return nil
end

-- Ask the helper to re-push the name list. Needs an OSC line pointed at it
-- (MM_HELPER_LINE); with no line set nothing is sent and the dialog still works.
function MM_OSC.request_names()
  local line = MM_OSC.get_str("MM_HELPER_LINE", "")
  if line == "" then return false end
  local n = math.floor(tonumber(line) or 0)
  if n < 1 then return false end
  Cmd('SendOSC ' .. tostring(n) .. ' "/luxmm/refresh,i,1"')
  return true
end

-- ---- cues on the desk ------------------------------------------------------
-- A cue macro is one cell addressed either by position (task + cue number) or by
-- the cue's own name in MadMapper.
-- Numbers are append-only per bank block; nothing is ever renumbered.

function MM_OSC.bank_number(bank)
  return tonumber((tostring(bank):gsub("%D", ""))) or nil
end

function MM_OSC.bank_block(bank)
  -- Only a scene bank T-n owns a numbered block. Anything else (Conductor-1, a
  -- renamed bank) shares the 2200 block, so "Conductor-1" cannot land on T-1's 1100.
  local n = tostring(bank):match("^[Tt]%-?(%d%d?)$")
  if n == nil then return MM_OSC.CUE_NAMED_BASE end
  n = tonumber(n)
  -- Only the twelve scene banks T-0..T-11 own a numbered block; T-12 would collide
  -- with the shared named block, so it falls there instead.
  if n > 11 then return MM_OSC.CUE_NAMED_BASE end
  return MM_OSC.CUE_FROM + n * MM_OSC.CUE_BANK_STEP
end

function MM_OSC.bank_tag(bank)
  local n = MM_OSC.bank_number(bank)
  if n == nil then return (tostring(bank):gsub("[^%w]", "")) end
  return "T" .. tostring(n)
end

function MM_OSC.label_for(bank, name)
  return MM_OSC.bank_tag(bank) .. " " .. tostring(name)
end

function MM_OSC.cue_command(bank, task, cue)
  return MM_OSC.macro_line(
    MM_OSC.osc_text(MM_OSC.cue_addr(bank, task, cue, "play_from_beginning"), "i", 1))
end

function MM_OSC.fire_cue(bank, task, cue)
  local addr = MM_OSC.cue_addr(bank, task, cue, "play_from_beginning")
  MM_OSC.trigger(addr)
  Printf("CUE %s %d:%02d", tostring(bank), tonumber(task), tonumber(cue))
  return addr
end

function MM_OSC.grid(action)
  local addr = "/show/" .. MM_OSC.bank() .. "/by_cell/" .. tostring(action)
  MM_OSC.trigger(addr)
  return addr
end

-- ---- macro pool reading ----------------------------------------------------

local function macro_obj(n)
  local ok, obj = pcall(function() return DataPool().Macros[n] end)
  if ok then return obj end
  return nil
end

local function first_command(obj)
  if obj == nil then return nil end
  local ok, cmd = pcall(function()
    local kids = obj:Children()
    if kids and kids[1] then return kids[1]:Get("Command") end
  end)
  if ok and type(cmd) == "string" then return cmd end
  return nil
end

local function macro_name(obj)
  if obj == nil then return nil end
  local ok, name = pcall(function() return obj:Get("Name") end)
  if ok then return name end
  return nil
end

-- Ours: any command calling MM_OSC (every version wrote it) or the sibling command
-- MM_OSC that 0.1.5 wrote, or a label this plugin generates.
MM_OSC.LEGACY_LABELS = {
  "MM ALL VIS ON", "MM ALL VIS OFF", "MM STOP ALL", "MM ALL OFF", "MM MM_OSC ON",
}

local function label_is_ours(name)
  if type(name) ~= "string" then return false end
  for _, m in ipairs(MM_OSC.macro_plan()) do
    if name == m.label then return true end
  end
  for _, l in ipairs(MM_OSC.LEGACY_LABELS) do
    if name == l then return true end
  end
  return false
end

function MM_OSC.macro_is_ours(n, why)
  local obj = macro_obj(n)
  if obj == nil then return false end
  local cmd = first_command(obj)
  if cmd ~= nil then
    -- Ours: MM_OSC (1.0.0 and up), plus the two globals the plugins this one
    -- replaces used to write, so their macros are still recognised and cleaned.
    if cmd:find("MM_OSC", 1, true) or cmd:find("LUX_MM", 1, true)
       or cmd:find("LUX_CUE", 1, true) then
      if why then why[1] = "command calls MM_OSC" end
      return true
    end
    -- A 0.4.0 cue macro is an OSC line to one cell; nothing else writes that shape.
    if cmd:find("SendOSC", 1, true)
       and (cmd:match('"/show/[^/"]+/by_cell/task_%d+/cues_%d+/')
            or cmd:match('"/show/[^/"]+/by_name/[^/"]+/')) then
      if why then why[1] = "OSC cue line" end
      return true
    end
  end
  if label_is_ours(macro_name(obj)) then
    if why then why[1] = "label" end
    return true
  end
  return false
end

-- Every number this plugin or its predecessors ever wrote.
function MM_OSC.scan()
  local ours, foreign = {}, {}
  local function sweep(from, to)
    for n = from, to do
      if macro_obj(n) ~= nil then
        if MM_OSC.macro_is_ours(n) then
          ours[#ours + 1] = n
        else
          foreign[#foreign + 1] = n
        end
      end
    end
  end
  sweep(MM_OSC.CLEAN_FROM, MM_OSC.CLEAN_TO)
  -- 1000 is the orphan: 0.1.5 started its cue block there, 1.0.0 starts at
  -- 1001, so that one number is swept on its own and never handed out again.
  sweep(MM_OSC.LEGACY_CUE_FROM, MM_OSC.LEGACY_CUE_FROM)
  sweep(MM_OSC.CUE_FROM, MM_OSC.CUE_TO)
  return ours, foreign
end

-- The cue macros on the desk, rebuilt from their own command text.
function MM_OSC.read_cues()
  local cues, others = {}, {}
  for n = MM_OSC.CUE_FROM, MM_OSC.CUE_TO do
    local obj = macro_obj(n)
    if obj ~= nil then
      local cmd = first_command(obj) or ""
      -- 0.4.0 writes SendOSC <id> "/show/T-0/by_cell/task_3/cues_7/play_from_beginning,i,1"
      local bank, task, cue = cmd:match('"/show/([^/"]+)/by_cell/task_(%d+)/cues_(%d+)/')
      local name = nil
      if bank == nil then
        bank, name = cmd:match('"/show/([^/"]+)/by_name/([^/"]+)/')
      end
      if bank == nil then
        -- an earlier release wrote Lua (LUX_MM.fire_cue ...); keep reading those too.
        bank, task, cue = cmd:match("%a+_%a+%.fire_cue%('([^']*)',(%d+),(%d+)%)")
      end
      if bank == nil then
        bank, task, cue = cmd:match('%a+_%a+%.fire_cue%("([^"]*)",(%d+),(%d+)%)')
      end
      if bank ~= nil then
        cues[#cues + 1] = { number = n, bank = bank, task = tonumber(task),
                            cue = tonumber(cue), name = name,
                            label = macro_name(obj) or "" }
      else
        others[#others + 1] = n
      end
    end
  end
  return cues, others
end

function MM_OSC.next_cue_number(bank)
  local cues, others = MM_OSC.read_cues()
  local used = {}
  for _, it in ipairs(cues) do used[it.number] = true end
  -- A number occupied by a macro this plugin did not write is never overwritten.
  for _, n in ipairs(others) do used[n] = true end
  local base = MM_OSC.bank_block(bank)
  for offset = 0, MM_OSC.CUE_BANK_STEP - 1 do
    local n = base + offset
    if n <= MM_OSC.CUE_TO and not used[n] then return n end
  end
  return nil
end

-- ---- the fixed macro plan --------------------------------------------------

local function children_of(obj)
  local out = {}
  if not obj then return out end
  local ok, kids = pcall(function() return obj:Children() end)
  if not ok or kids == nil then return out end
  for i = 1, 64 do
    local ok2, child = pcall(function() return kids[i] end)
    if not ok2 or child == nil then break end
    out[i] = child
  end
  return out
end


function MM_OSC.macro_plan()
  local plan = {}
  local b = MM_OSC.bank()
  local function add(number, label, lines)
    local wrapped = {}
    for i, ln in ipairs(lines) do wrapped[i] = MM_OSC.macro_line(ln) end
    plan[#plan + 1] = { number = number, label = label, lines = wrapped }
  end
  local function trig(addr) return MM_OSC.osc_text(addr, "i", 1) end
  local function lvl(name, v) return MM_OSC.osc_text("/master/" .. name, "f", v) end

  -- Masters first, then the stop: the four datagrams leave in the same millisecond,
  -- so this order is what the operator reads in the pool, not a real sequence.
  add(MM_OSC.N.KILL, "MM KILL ALL", {
    lvl("master_video_level", 0), lvl("master_dmx_level", 0),
    lvl("master_audio_level", 0), trig(MM_OSC.stop_all_addr()) })

  add(MM_OSC.N.GO,        "MM GO",        { trig(MM_OSC.grid_addr(b, "start_cell_on_next_task")) })
  add(MM_OSC.N.BACK,      "MM BACK",      { trig(MM_OSC.grid_addr(b, "start_cell_on_previous_task")) })
  add(MM_OSC.N.PAUSE,     "MM PAUSE",     { trig(MM_OSC.current_addr(b, "pause")) })
  add(MM_OSC.N.STOP,      "MM STOP",      { trig(MM_OSC.bank_stop_addr(b)) })
  add(MM_OSC.N.NEXT_TASK, "MM NEXT TASK", { trig(MM_OSC.tasks_addr(b, "start_next")) })
  add(MM_OSC.N.PREV_TASK, "MM PREV TASK", { trig(MM_OSC.tasks_addr(b, "start_previous")) })
  add(MM_OSC.N.TEST_ON,   "MM TEST ON",   { MM_OSC.osc_text("/master/test_pattern", "i", 1) })
  add(MM_OSC.N.TEST_OFF,  "MM TEST OFF",  { MM_OSC.osc_text("/master/test_pattern", "i", 0) })
  add(MM_OSC.N.COND_PLAY, "MM COND PLAY", { trig(MM_OSC.conductor_addr("play_from_beginning")) })
  add(MM_OSC.N.COND_STOP, "MM COND STOP", { trig(MM_OSC.conductor_addr("stop")) })

  add(MM_OSC.N.BLACK_OFF, "MM BLACK OFF", {
    lvl("master_video_level", 1), lvl("master_dmx_level", 1), lvl("master_audio_level", 1) })

  return plan
end

local function write_one(number, label, lines)
  Cmd('Delete Macro ' .. number)
  Cmd('ChangeDestination Macro')
  Cmd('Store ' .. number .. ' "' .. label .. '"')
  Cmd('ChangeDestination ' .. number)
  for _ = 1, #lines do Cmd('Insert') end
  Cmd('ChangeDestination Root')
  local obj = macro_obj(number)
  local kids = children_of(obj)
  if kids[1] == nil then return false end
  for i = #kids, #lines + 1, -1 do Cmd('Delete Macro ' .. number .. '.' .. i) end
  kids = children_of(obj)
  local wrote = 0
  for i = 1, #lines do
    if kids[i] ~= nil then
      kids[i]:Set("Command", lines[i])
      wrote = wrote + 1
    end
  end
  return wrote == #lines
end

function MM_OSC.write_macros(limit)
  local done, failed = 0, {}
  for _, m in ipairs(MM_OSC.macro_plan()) do
    if limit == nil or done < limit then
      if write_one(m.number, m.label, m.lines) then
        done = done + 1
      else
        failed[#failed + 1] = m.number
      end
    end
  end
  Printf("%d macro(s) written", done)
  if #failed > 0 then
    Printf("%d macro(s) had no line: %s", #failed, table.concat(failed, ", "))
  end
  return done, #failed
end

function MM_OSC.clean_macros(ask_box)
  local ours, foreign = MM_OSC.scan()
  local note = ""
  if #foreign > 0 then
    local shown = {}
    for i, n in ipairs(foreign) do
      if i <= 10 then shown[#shown + 1] = tostring(n) end
    end
    note = "\n\nLeft alone (not this plugin's): " .. table.concat(shown, ", ")
    if #foreign > 10 then note = note .. " ..." end
  end
  if #ours == 0 then
    Printf("clean: nothing of ours to delete")
    return 0
  end
  if ask_box ~= false then
    local res = MessageBox({ title = MM_OSC.PLUGIN_NAME .. " - clean",
          message = "Delete " .. #ours .. " macro(s) written by this plugin or its\n"
            .. "predecessors, in " .. MM_OSC.CLEAN_FROM .. "-" .. MM_OSC.CLEAN_TO
            .. " and " .. MM_OSC.CUE_FROM .. "-" .. MM_OSC.CUE_TO .. "?" .. note
            .. "\n\nThis does not touch MadMapper.",
          icon = "object_delete", backColor = "Window.Plugins",
          commands = { { value = 1, name = "Delete" }, { value = 0, name = "Cancel" } } })
    if type(res) ~= "table" or not res.success or res.result ~= 1 then
      Printf("clean: cancelled")
      return -1
    end
  end
  for _, n in ipairs(ours) do Cmd('Delete Macro ' .. n) end
  Printf("clean: %d macro(s) deleted", #ours)
  return #ours
end

function MM_OSC.error_card(err)
  -- MessageBox directly: the local box() helper is declared further down, and a
  -- local that is not yet in scope here would be nil at call time.
  MessageBox({ title = MM_OSC.PLUGIN_NAME .. " - build failed",
        message = "Build stopped before it finished.\n\n" .. tostring(err),
        icon = "object_warning", backColor = "Window.Plugins",
        commands = { { value = 1, name = "OK" } } })
  Printf("build failed: %s", tostring(err))
end

function MM_OSC.build_checked(limit)
  local ours, foreign = MM_OSC.scan()
  if #ours + #foreign > 0 then
    local res = MessageBox({ title = MM_OSC.PLUGIN_NAME .. " - macros exist",
          message = #ours .. " of ours, " .. #foreign .. " not ours, in\n"
            .. MM_OSC.CLEAN_FROM .. "-" .. MM_OSC.CLEAN_TO .. " and "
            .. MM_OSC.CUE_FROM .. "-" .. MM_OSC.CUE_TO .. ".\n\n"
            .. "Build overwrites them. Clean deletes only ours.",
          icon = "object_warning", backColor = "Window.Plugins",
          commands = { { value = 1, name = "Build" },
                       { value = 2, name = "Clean" },
                       { value = 0, name = "Cancel" } } })
    if type(res) ~= "table" or not res.success then return -1 end
    if res.result == 2 then return MM_OSC.clean_macros(false) end
    if res.result ~= 1 then
      Printf("build: cancelled")
      return -1
    end
  end
  local done = MM_OSC.write_macros(limit)
  return done
end

-- ---- dialogs ---------------------------------------------------------------

local function box(t)
  local res = MessageBox(t)
  if type(res) ~= "table" or not res.success then return nil end
  return res
end

local function page(t)
  t.commands = { { value = 1, name = "Close" }, { value = 2, name = "Back" } }
  local res = box(t)
  if not res then return false end
  return res.result == 2
end

local function ask(t)
  local res = box(t)
  if not res then return nil end
  return res.result
end

-- ---- pages -----------------------------------------------------------------

-- Compact on purpose: the first box shows this whole list, and the message area
-- fits about fourteen lines. Line and port are read, never typed in here.
function MM_OSC.help_lines()
  local id, port = tostring(MM_OSC.osc_id()), tostring(MM_OSC.port())
  return {
    "DESK · Setup > In & Out > OSC",
    "  Output ON · Line " .. id .. " · UDP · port " .. port,
    "  Prefix empty · Dest IP = the MM PC",
    "  Interface and destination, same net",
    "",
    "MADMAPPER · Preferences > OSC / MIDI",
    "  OSC in " .. port .. " · UDP · OSCQuery too",
    "",
    "WHY NOTHING ARRIVES, in order",
    "  cables · MM running · OSC in " .. port,
    "  desk line right · port free · firewall",
  }
end

-- grandMA3 centres every line of a message box and offers no alignment option, so
-- each line is padded to the same width: equal widths centre identically, which
-- makes the block read as one left-aligned column. Width is counted in characters,
-- not bytes, because "·" is two bytes of UTF-8.
local function text_width(s)
  local ok, n = pcall(function() return utf8.len(s) end)
  if ok and type(n) == "number" then return n end
  return #s
end

function MM_OSC.pad_lines(lines)
  local w = 0
  for _, l in ipairs(lines) do
    local n = text_width(l)
    if n > w then w = n end
  end
  local out = {}
  for i, l in ipairs(lines) do
    out[i] = l .. string.rep(" ", w - text_width(l))
  end
  return out
end

-- Info: version, where the source lives, licence. grandMA3 message boxes carry no
-- clickable links, so the URL is there to read and retype, nothing more.
function MM_OSC.info_page()
  local lines = {
    "",
    MM_OSC.PLUGIN_NAME .. " V" .. MM_OSC.VERSION,
    "grandMA3 OSC for MadMapper 6",
    "",
    "Source, issues, updates:",
    "https://github.com/waldnis-hub/MadMapper-OSC",
    "",
    "MIT · Waldnis",
    "",
  }
  return page({ title = MM_OSC.PLUGIN_NAME .. " - info",
        message = table.concat(lines, "\n"),
        icon = "object_help", backColor = "Window.Plugins" })
end

function MM_OSC.help_page()
  local lines = { "HELP · " .. MM_OSC.PLUGIN_NAME .. " V" .. MM_OSC.VERSION, "" }
  for _, l in ipairs(MM_OSC.help_lines()) do lines[#lines + 1] = l end
  lines = MM_OSC.pad_lines(lines)
  return page({ title = MM_OSC.PLUGIN_NAME .. " - help",
        message = table.concat(lines, "\n"),
        icon = "object_help", backColor = "Window.Plugins" })
end


-- New macro, Lux OSC Cues style: pick a bank, pick a cue NAME that exists in
-- MadMapper, one OSC line out. The name menu drops any name a macro in that bank
-- already holds. Bank first, deliberately: that click is the time the helper needs
-- to push a fresh name list.
-- New macro, the Lux OSC Cues 0.1.5 shape: one box, two fields, Please.
-- Everything clever sits behind it - the known-name check, the duplicate check
-- and the loop that reopens this box, so a run of cues is typed without menus.
function MM_OSC.new_macro_box()
  local res = box({ title = MM_OSC.PLUGIN_NAME .. " - new macro",
        message = "Bank\n"
          .. "  the MadMapper scene bank, e.g. T-11\n\n"
          .. "Name\n"
          .. "  the cue's name as it is in MadMapper,\n"
          .. "  e.g. WIT or KILL MM",
        icon = "object_led", backColor = "Window.Plugins",
        inputs = {
          { name = "Bank", value = MM_OSC.bank(), maxTextLength = 16 },
          { name = "Name", value = "", maxTextLength = 40 },
        },
        autoCloseOnInput = false,
        commands = { { value = 1, name = "Please" }, { value = 0, name = "Back" } } })
  if res == nil or res.result == 0 then return nil end

  local ins = res.inputs or {}
  local bank = tostring(ins["Bank"] or ""):gsub("%s", "")
  local name = tostring(ins["Name"] or ""):gsub("^%s+", ""):gsub("%s+$", "")
  if bank == "" or name == "" then
    box({ title = MM_OSC.PLUGIN_NAME .. " - try again",
          message = "Need both:\n"
            .. "  Bank like T-11\n"
            .. "  Name like WIT",
          icon = "object_warning", backColor = "Window.Plugins",
          commands = { { value = 1, name = "OK" } } })
    return false
  end
  local key = MM_OSC.name_key(name)
  if key == nil then return false end
  return { bank = bank, name = name, key = key }
end

function MM_OSC.new_macro()
  MM_OSC.request_names()               -- no helper wired: nothing is sent
  local created = false

  while true do
    local entry = MM_OSC.new_macro_box()
    if entry == nil then return created end          -- Back
    if entry ~= false then
      local bank, display, key = entry.bank, entry.name, entry.key

      local used = MM_OSC.name_used(bank, key)
      if used ~= nil then
        box({ title = MM_OSC.PLUGIN_NAME .. " - exists",
              message = "Bank " .. bank .. " · " .. display .. "\n"
                .. "already has macro " .. tostring(used)
                .. "\n\nDelete that macro first.",
              icon = "object_warning", backColor = "Window.Plugins",
              commands = { { value = 1, name = "OK" } } })
      else
        -- The one gate, right before writing: does MadMapper know these names?
        local unknown = {}
        if not MM_OSC.bank_known(bank) then
          unknown[#unknown + 1] = "bank '" .. bank .. "'"
        end
        if not MM_OSC.name_known(bank, key) then
          unknown[#unknown + 1] = "cue '" .. display .. "'"
        end

        local go = true
        if #unknown > 0 then
          local r = ask({ title = MM_OSC.PLUGIN_NAME .. " - new macro",
                message = table.concat(unknown, " and ") .. " "
                  .. ((#unknown > 1) and "are" or "is") .. " not\n"
                  .. "a name MadMapper reported.\n\n"
                  .. "Please = create the macro anyway - fix the\n"
                  .. "         name in MadMapper before running it.\n"
                  .. "Back   = correct the typing.",
                icon = "object_warning", backColor = "Window.Plugins",
                commands = { { value = 1, name = "Please" }, { value = 0, name = "Back" } } })
          go = (r == 1)
        end

        if go then
          local number = MM_OSC.next_cue_number(bank)
          if number == nil then
            box({ title = MM_OSC.PLUGIN_NAME .. " - full",
                  message = "No free macro number left in " .. bank .. "'s block.",
                  icon = "object_warning", backColor = "Window.Plugins",
                  commands = { { value = 1, name = "OK" } } })
            return created
          end
          local label = MM_OSC.label_for(bank, display)
          if #label > 28 then label = label:sub(1, 28) end
          local addr = "/show/" .. bank .. "/by_name/" .. key .. "/play_from_beginning"
          local wrote = write_one(number, label, { MM_OSC.macro_line(MM_OSC.osc_text(addr, "i", 1)) })
          MM_OSC.seen_add(bank, display)
          created = true
          box({ title = MM_OSC.PLUGIN_NAME .. " - macro written",
                message = string.format("%d  %s\n\n%s", number, label, addr)
                  .. (wrote and "" or "\n\nwarning: the macro has no line"),
                icon = "object_led", backColor = "Window.Plugins",
                commands = { { value = 1, name = "OK" } } })
          -- and straight back to the box for the next macro
        end
      end
    end
  end
end

function MM_OSC.setup_page()
  while true do
    local r = ask({ title = MM_OSC.PLUGIN_NAME .. " - setup",
          message = "Bank " .. MM_OSC.bank() .. " · OSC line " .. MM_OSC.osc_id()
            .. " · port " .. MM_OSC.port(),
          icon = "object_settings", backColor = "Window.Plugins",
          commands = {
            { value = 1, name = "Bank" },
            { value = 2, name = "OSC line" },
            { value = 3, name = "Clean" },
            { value = 4, name = "Help" },
            { value = 0, name = "Back" },
          } })
    if r == nil or r == 0 then return true end
    if r == 1 then
      local v = TextInput("Working bank (" .. table.concat(MM_OSC.BANKS, ", ") .. ")", MM_OSC.bank())
      local bank = tostring(v or ""):gsub("%s", "")
      if bank ~= "" then
        MM_OSC.set_bank(bank)
        Printf("bank -> %s (rebuild to move the macros to it)", bank)
      end
    elseif r == 2 then
      local v = TextInput("OSC line id", tostring(MM_OSC.osc_id()))
      local id = tonumber((tostring(v or ""):gsub("%s", "")))
      if id ~= nil then MM_OSC.set_num("MM_OSC_ID", id) end
      local p = TextInput("Port (MadMapper OSC input)", tostring(MM_OSC.port()))
      local port = tonumber((tostring(p or ""):gsub("%s", "")))
      if port ~= nil then MM_OSC.set_num("MM_PORT", port) end
    elseif r == 3 then
      MM_OSC.clean_macros(true)
    elseif r == 4 then
      if MM_OSC.help_page() == false then return false end
    end
  end
end

-- Test OSC, as in Lux Ae MM OSC 0.2.x: check the desk's own line first, then send
-- one message and ask the one thing the desk cannot see. The pattern is switched
-- off on every exit path, so leaving early never leaves the screen dirty.
function MM_OSC.test_page()
  local r = ask({ title = MM_OSC.PLUGIN_NAME .. " - test OSC",
        message = "Sends /master/test_pattern,i,1 to\n"
          .. "line " .. tostring(MM_OSC.osc_id()) .. " · port " .. tostring(MM_OSC.port()) .. "\n\n"
          .. "MadMapper must be running. The pattern\n"
          .. "appears in its preview window.",
        icon = "object_led", backColor = "Window.Plugins",
        commands = { { value = 1, name = "Test" }, { value = 0, name = "Back" } } })
  if r ~= 1 then return true end

  local problem = MM_OSC.line_problem()
  if problem ~= nil then
    local r2 = ask({ title = MM_OSC.PLUGIN_NAME .. " - test OSC",
          message = "Nothing sent.\n\nProblem on the desk side:\n" .. problem
            .. "\n\nOpen Help for the full setup?",
          icon = "object_warning", backColor = "Window.Plugins",
          commands = { { value = 1, name = "Help" }, { value = 0, name = "Back" } } })
    if r2 == 1 then
      if MM_OSC.help_page() == false then return false end
    end
    return true
  end

  MM_OSC.test_on()
  local desk = MM_OSC.osc_line() ~= nil
      and ("Desk side: OK (line " .. tostring(MM_OSC.osc_id()) .. ", port "
           .. tostring(MM_OSC.port()) .. ").")
      or "Desk side: line not readable, nothing checked."
  local a = ask({ title = MM_OSC.PLUGIN_NAME .. " - test OSC",
        message = desk .. "\n\nIs the test pattern showing\nin MadMapper?",
        icon = "object_led", backColor = "Window.Plugins",
        commands = { { value = 1, name = "Yes" },
                     { value = 2, name = "No" },
                     { value = 0, name = "Back" } } })
  MM_OSC.test_off()

  if a == 1 then
    local b = ask({ title = MM_OSC.PLUGIN_NAME .. " - test OSC",
          message = "Ca roule!\n\nWrite the " .. #MM_OSC.macro_plan() .. " macros now?",
          icon = "object_led", backColor = "Window.Plugins",
          commands = { { value = 1, name = "Build macros" }, { value = 0, name = "Back" } } })
    if b == 1 then
      -- Same rule as the menu button: build, then straight back to the menu.
      local ok, err = pcall(MM_OSC.build_checked)
      if not ok then MM_OSC.error_card(err) end
      return true
    end
    return true
  elseif a == 2 then
    local c = ask({ title = MM_OSC.PLUGIN_NAME .. " - no answer",
          message = "No pattern came back from MadMapper.\n\n"
            .. " 1  MadMapper running?\n"
            .. " 2  its OSC input port " .. tostring(MM_OSC.port()) .. "\n"
            .. " 3  firewall (Help 3)\n"
            .. " 4  another program holding " .. tostring(MM_OSC.port()) .. "\n"
            .. " 5  Dans le doute, reboot!",
          icon = "object_warning", backColor = "Window.Plugins",
          commands = { { value = 1, name = "Help" }, { value = 0, name = "Back" } } })
    if c == 1 then
      if MM_OSC.help_page() == false then return false end
    end
    return true
  end
  return true
end


-- The first box carries the whole help text: one place to look, and no Help
-- button to hide it behind.
function MM_OSC.main_menu()
  local lines = {
    "OSC line " .. MM_OSC.osc_id() .. " · port " .. MM_OSC.port()
      .. " · UDP · IP range",
    "",
    "every macro is an OSC line",
    "",
  }
  for _, l in ipairs(MM_OSC.help_lines()) do lines[#lines + 1] = l end
  lines = MM_OSC.pad_lines(lines)

  return ask({
    title = MM_OSC.PLUGIN_NAME .. " V" .. MM_OSC.VERSION,
    message = table.concat(lines, "\n"),
    icon = "object_settings", backColor = "Window.Plugins",
    commands = {
      { value = 1, name = "Test OSC" },
      { value = 2, name = "Build macros" },
      { value = 3, name = "New macro" },
      { value = 4, name = "Setup" },
      { value = 5, name = "Info" },
      { value = 0, name = "Close" },
    },
  })
end

local function main()
  while true do
    local r = MM_OSC.main_menu()
    if r == nil or r == 0 then return end
    local back = true
    -- Build never ends the plugin: whatever happens inside, the menu comes back.
    -- An error used to unwind through main() and close the box, which reads as
    -- "the plugin closed itself"; now it is caught and shown.
    if r == 1 then back = MM_OSC.test_page()
    elseif r == 2 then
      local ok, err = pcall(MM_OSC.build_checked)
      if not ok then MM_OSC.error_card(err) end
      back = true
    elseif r == 3 then back = not MM_OSC.new_macro()
    elseif r == 4 then back = MM_OSC.setup_page()
    elseif r == 5 then back = MM_OSC.info_page() end
    if back == false then return end
  end
end

-- One global, for two reasons: the file bridge can read the loaded version back
-- ("_G.MM_OSC.VERSION"), and a macro left over from an older plugin that still
-- calls a global name finds something rather than nil.
-- A name no local shadows, so the file bridge can read the loaded code back
-- ("MADMAPPER_OSC.VERSION") without guessing at sandbox globals.
MADMAPPER_OSC = MM_OSC
if type(_G) == "table" then _G.MM_OSC = MM_OSC end

MM_OSC.main = main
if type(MessageBox) == "function" or type(Cmd) == "function" then
  return main
end
return MM_OSC
