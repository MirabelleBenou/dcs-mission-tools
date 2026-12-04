-- MissionToolsReleve-hook.lua : the only file to put in Scripts\Hooks (Saved Games). See README.md.
-- It writes a line in releve_dcs.log as soon as it is loaded, then waits (one try a second) until the "gui" state holds
-- the aircraft tables of the mission editor: me_db_api with plane_by_type and helicopter_by_type both filled, the same
-- answer twice in a row. Then, once, it runs releve_dcs.lua in "gui", reads the result in slices and writes
-- releve_dcs.json and releve_env.json in OUT_DIR; after that it does nothing until the game is closed. It starts no
-- mission, quits nothing and writes nowhere else than OUT_DIR (the game's own log gets the lines if OUT_DIR fails).

local OUT_DIR = lfs.writedir() .. 'Logs\\'
local MODULE_PATH = lfs.writedir() .. 'Scripts\\MissionToolsReleve\\releve_dcs.lua'

local Sim = Sim or DCS
local SEP = '\n##mission-tools-releve-sep##\n'
local CHUNK = 262144
local S = { done = false, t_last = nil, last_answer = nil, pending = nil }
local cb = {}

-- what gui answers: the counts of the two tables, or what is missing
local PROBE = [==[
local ok, r = pcall(function()
  local a = me_db_api
  if type(a) ~= 'table' then return 'me_db_api=' .. type(a) end
  local function n(t)
    if type(t) ~= 'table' then return type(t) end
    local c = 0
    for _ in pairs(t) do c = c + 1 end
    return c
  end
  return 'planes=' .. n(a.plane_by_type) .. ' helicopters=' .. n(a.helicopter_by_type)
end)
if ok then return r end
return 'error: ' .. tostring(r)
]==]

local function jlog(msg)
    local line = os.date('%Y-%m-%d %H:%M:%S') .. ' ' .. msg
    local f = io.open(OUT_DIR .. 'releve_dcs.log', 'ab')
    if f then
        f:write(line .. '\n')
        f:close()
        return
    end
    -- the journal does not open (OUT_DIR missing?): the line goes to the game's log, else to the console
    local ok = pcall(function() log.write('MissionToolsReleve', log.INFO, line) end)
    if not ok then pcall(print, 'MissionToolsReleve: ' .. line) end
end

local function lire(chemin)
    local f = io.open(chemin, 'rb')
    if not f then return nil end
    local s = f:read('*a')
    f:close()
    return s
end

local function ecrire(chemin, s)
    local f = io.open(chemin, 'wb')
    if not f then return false end
    f:write(s)
    f:close()
    return true
end

local function couper(s)
    local parts, pos = {}, 1
    while true do
        local i, j = s:find(SEP, pos, true)
        if not i then parts[#parts + 1] = s:sub(pos); break end
        parts[#parts + 1] = s:sub(pos, i - 1)
        pos = j + 1
    end
    return parts
end

local function gui(code)
    local ok, r = pcall(net.dostring_in, 'gui', code)
    if ok and type(r) ~= 'string' then r = tostring(r) end
    return ok, r
end

-- Reads __mt_releve in gui, slice by slice. Returns the text, or nil and the reason.
local function transfert(total)
    local buf, i = {}, 1
    while i <= total do
        local j = math.min(i + CHUNK - 1, total)
        local ok, r = gui('return __mt_releve:sub(' .. i .. ', ' .. j .. ')')
        if not ok then return nil, 'slice at byte ' .. i .. ' failed: ' .. tostring(r) end
        if #r ~= j - i + 1 then
            return nil, 'slice at byte ' .. i .. ' has ' .. #r .. ' bytes, expected ' .. (j - i + 1)
        end
        buf[#buf + 1] = r
        i = j + 1
    end
    local text = table.concat(buf)
    if #text ~= total then return nil, 'length ' .. #text .. ' instead of ' .. total end
    local ok, r = gui('return #__mt_releve')
    if not ok or tonumber(r) ~= total then
        return nil, 'gui holds ' .. tostring(r) .. ' bytes, expected ' .. total .. ' (the text stops early)'
    end
    return text
end

-- The heavy part. Always empties __mt_releve in gui at the end.
local function exporter()
    local src = lire(MODULE_PATH)
    if not src then
        jlog('module not found: ' .. MODULE_PATH)
        return
    end
    src = src:gsub('^\239\187\191', '')
    local code = 'local ok, r = pcall(function()\nlocal M = (function()\n' .. src
        .. '\nend)()\nreturn M.run(me_db_api, _G)\nend)\n'
        .. 'if ok and type(r) == "string" then __mt_releve = r; return "OK " .. #r end\n'
        .. 'return "ERR " .. tostring(r)\n'
    jlog('running the module (' .. #src .. ' bytes)')
    local ok, res = gui(code)
    local total = ok and type(res) == 'string' and tonumber(res:match('^OK (%d+)$'))
    local text, why
    if not ok then
        why = 'net.dostring_in failed: ' .. tostring(res)
    elseif not total then
        why = 'the module failed in gui: ' .. tostring(res):sub(1, 1000)
    else
        text, why = transfert(total)
    end
    pcall(gui, '__mt_releve = nil')
    if not text then
        jlog(why .. '; nothing written')
        return
    end
    local parts = couper(text)
    if #parts < 3 then
        jlog('unexpected answer of the module (' .. #text .. ' bytes, ' .. #parts .. ' parts); nothing written')
        return
    end
    local f_json, f_env = OUT_DIR .. 'releve_dcs.json', OUT_DIR .. 'releve_env.json'
    local w1 = ecrire(f_json, parts[1])
    local w2 = ecrire(f_env, parts[2])
    jlog('module: ' .. MODULE_PATH)
    jlog('written: ' .. f_json .. ' (' .. #parts[1] .. ' bytes, ' .. (w1 and 'ok' or 'FAILED') .. ')')
    jlog('written: ' .. f_env .. ' (' .. #parts[2] .. ' bytes, ' .. (w2 and 'ok' or 'FAILED') .. ')')
    jlog(parts[3])
end

-- One try. Returns true when the export has been tried (done for good).
local function essai()
    local ok, r = gui(PROBE)
    local answer = ok and r or ('error: ' .. tostring(r))
    local planes, helis = answer:match('^planes=(%d+) helicopters=(%d+)$')
    local ready = planes ~= nil and tonumber(planes) > 0 and tonumber(helis) > 0
    if answer ~= S.last_answer then
        S.last_answer = answer
        jlog('gui answered: ' .. (answer == '' and '(empty)' or answer:sub(1, 300))
            .. (ready and ' (tables filled; waiting for the same answer once more)' or ' (not ready)'))
    end
    if not ready then S.pending = nil; return false end
    if S.pending ~= answer then S.pending = answer; return false end
    jlog('ready: ' .. answer)
    exporter()
    return true
end

local function cadre()
    if S.done then return end
    local t = Sim.getRealTime()
    if S.t_last and t - S.t_last < 1 then return end
    S.t_last = t
    local ok, fini = pcall(essai)
    if not ok then
        S.done = true
        pcall(gui, '__mt_releve = nil')
        pcall(jlog, 'error: ' .. tostring(fini))
    elseif fini then
        S.done = true
    end
end

function cb.onSimulationFrame()
    local ok, err = pcall(cadre)
    if not ok and not S.done then
        S.done = true
        pcall(jlog, 'error: ' .. tostring(err))
    end
end

pcall(jlog, 'hook loaded: OUT_DIR=' .. OUT_DIR .. ' MODULE_PATH=' .. MODULE_PATH
    .. ' __DCS_VERSION__=' .. tostring(rawget(_G, '__DCS_VERSION__')))
Sim.setUserCallbacks(cb)
