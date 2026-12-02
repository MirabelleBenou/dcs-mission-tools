-- MissionToolsReleve-hook.lua : the only file to put in Scripts\Hooks (Saved Games). See README.md.
-- Once, at the first callback where the "gui" state answers and holds the table me_db_api, it runs releve_dcs.lua
-- in "gui" and writes releve_dcs.json, releve_env.json and releve_dcs.log in OUT_DIR; then it does nothing until the
-- game is closed. It starts no mission, quits nothing and writes nowhere else than OUT_DIR.

local OUT_DIR = lfs.writedir() .. 'Logs\\'
local MODULE_PATH = lfs.writedir() .. 'Scripts\\MissionToolsReleve\\releve_dcs.lua'

local Sim = Sim or DCS
local SEP = '\n##mission-tools-releve-sep##\n'
local S = { done = false, t_last = nil }
local cb = {}

local function jlog(msg)
    local f = io.open(OUT_DIR .. 'releve_dcs.log', 'ab')
    if f then
        f:write(os.date('%Y-%m-%d %H:%M:%S') .. ' ' .. msg .. '\n')
        f:close()
    end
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

-- Runs the export. Returns true when it is over (done or failed for good), false when the game is not ready yet.
local function exporter()
    local ok, r = pcall(net.dostring_in, 'gui', 'return type(me_db_api)')
    if not ok or r ~= 'table' then return false end

    local src = lire(MODULE_PATH)
    if not src then
        jlog('module not found: ' .. MODULE_PATH)
        return true
    end
    src = src:gsub('^\239\187\191', '')
    local code = 'local ok, r = pcall(function()\nlocal M = (function()\n' .. src .. '\nend)()\nreturn M.run()\nend)\n'
        .. 'if ok then return "OK\\n" .. r end\nreturn "ERR\\n" .. tostring(r)\n'
    local ok2, res = pcall(net.dostring_in, 'gui', code)
    if not ok2 then
        jlog('net.dostring_in failed: ' .. tostring(res))
        return true
    end
    if type(res) ~= 'string' or res:sub(1, 3) ~= 'OK\n' then
        jlog('the module failed in gui: ' .. tostring(res):sub(1, 1000))
        return true
    end
    local parts = couper(res:sub(4))
    if #parts < 3 then
        jlog('unexpected answer of the module (' .. #res .. ' bytes, ' .. #parts .. ' parts)')
        return true
    end
    local f_json, f_env = OUT_DIR .. 'releve_dcs.json', OUT_DIR .. 'releve_env.json'
    local w1 = ecrire(f_json, parts[1])
    local w2 = ecrire(f_env, parts[2])
    jlog('module: ' .. MODULE_PATH .. ' (' .. #src .. ' bytes)')
    jlog('written: ' .. f_json .. ' (' .. #parts[1] .. ' bytes, ' .. (w1 and 'ok' or 'FAILED') .. ')')
    jlog('written: ' .. f_env .. ' (' .. #parts[2] .. ' bytes, ' .. (w2 and 'ok' or 'FAILED') .. ')')
    jlog(parts[3])
    return true
end

local function cadre()
    if S.done then return end
    local t = Sim.getRealTime()
    if S.t_last and t - S.t_last < 1 then return end
    S.t_last = t
    local ok, fini = pcall(exporter)
    if not ok then
        S.done = true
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

Sim.setUserCallbacks(cb)
