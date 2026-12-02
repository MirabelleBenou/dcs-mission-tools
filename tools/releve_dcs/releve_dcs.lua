-- releve_dcs.lua : exporter of the aircraft tables of the installed game (radio panels, pylons, masses, names).
-- Lua 5.1 block that returns the module table M. No side effect when loaded, no require, no I/O outside M.run
-- (M.run itself does no file I/O either: the hook writes the files). Written from scratch.
--
--   M.collect(api[, env])  pure: table of the schema "mission-tools-releve/1" built from api.plane_by_type and
--                          api.helicopter_by_type (api = me_db_api of the game). env (optional, the globals: _G in
--                          the game) lets the weapon and version sources reach global tables.
--   M.to_json(t)           stable JSON: sorted keys (byte order), compact.
--   M.environment(env)     what the sources look for, as seen in the game, to correct a source.
--   M.summary(result)      one line of counts for the log.
--   M.run()                to call in the "gui" state: the three texts joined by M.SEP.

local M = {}

local type, pairs, ipairs, pcall, tostring, rawget = type, pairs, ipairs, pcall, tostring, rawget
local sformat, sbyte, sgsub, sfind, ssub = string.format, string.byte, string.gsub, string.find, string.sub
local tconcat, tsort = table.concat, table.sort
local huge = math.huge

local FORMAT = 'mission-tools-releve/1'
local ENV_FORMAT = 'mission-tools-releve-env/1'
local MAX_DEPTH = 12
M.FORMAT = FORMAT
M.SEP = '\n##mission-tools-releve-sep##\n'

local MASS_FIELDS = { 'EmptyWeight', 'M_empty', 'AmmoWeight', 'MaxFuelWeight', 'M_fuel_max', 'MaxTakeOffWeight',
                      'M_max', 'HardpointRacksWeight' }

-- Sources tried in order, each under pcall; the first that answers is the one named in the file.
local WEAPON_SOURCES = {
  { name = 'me_db_api.db.Weapons.ByCLSID', get = function(api, env) return api.db.Weapons.ByCLSID end },
  { name = 'me_db_api.Weapons.ByCLSID', get = function(api, env) return api.Weapons.ByCLSID end },
  { name = 'db.Weapons.ByCLSID', get = function(api, env) return env.db.Weapons.ByCLSID end },
  { name = 'Weapons.ByCLSID', get = function(api, env) return env.Weapons.ByCLSID end },
}
local WEAPON_NAME_FIELDS = { 'displayName', 'DisplayName', 'name' }
local WEAPON_WEIGHT_FIELDS = { 'Weight', 'weight', 'mass' }

local VERSION_SOURCES = {
  { name = '__DCS_VERSION__', get = function(api, env) return env.__DCS_VERSION__ end },
  { name = 'DCS.getProductVersion()', get = function(api, env) return env.DCS.getProductVersion() end },
  { name = 'version', get = function(api, env) return env.version end },
}

-- Global tables looked at by the sources, listed by M.environment.
local ENV_GLOBALS = { 'db', 'Weapons', 'DCS', 'version', '__DCS_VERSION__' }

----------------------------------------------------------------------------------------------------------------
-- order of keys: byte order, whatever the locale (string < uses strcoll)
local function bytelt(a, b)
  local la, lb = #a, #b
  local n = la < lb and la or lb
  for i = 1, n do
    local x, y = sbyte(a, i), sbyte(b, i)
    if x ~= y then return x < y end
  end
  return la < lb
end

local function sorted_strings(t)
  local keys = {}
  for k in pairs(t) do
    if type(k) == 'string' then keys[#keys + 1] = k end
  end
  tsort(keys, bytelt)
  return keys
end

----------------------------------------------------------------------------------------------------------------
-- copy: strings, numbers, booleans and tables only. A function, userdata or thread is omitted with its key; a cycle
-- becomes "<cycle>"; a table below MAX_DEPTH levels becomes "<profond>". A key that is neither a string nor a number
-- is turned into text if it is a boolean, dropped otherwise.
local function copy(v, depth, path)
  local t = type(v)
  if t == 'string' or t == 'number' or t == 'boolean' then return v end
  if t ~= 'table' then return nil end
  if path[v] then return '<cycle>' end
  if depth > MAX_DEPTH then return '<profond>' end
  path[v] = true
  local out = {}
  for k, x in pairs(v) do
    local tk = type(k)
    if tk == 'boolean' then k = tostring(k) elseif tk ~= 'string' and tk ~= 'number' then k = nil end
    if k ~= nil then
      local c = copy(x, depth + 1, path)
      if c ~= nil then out[k] = c end
    end
  end
  path[v] = nil
  return out
end
M.copy = function(v) return copy(v, 1, {}) end

----------------------------------------------------------------------------------------------------------------
-- JSON
local ESC = { ['"'] = '\\"', ['\\'] = '\\\\', ['\n'] = '\\n', ['\r'] = '\\r', ['\t'] = '\\t', ['\b'] = '\\b', ['\f'] = '\\f' }
local function esc_char(c)
  return ESC[c] or sformat('\\u%04x', sbyte(c))
end

local function json_string(s)
  return '"' .. sgsub(s, '[%z\1-\31"\\]', esc_char) .. '"'
end

local function json_number(v)
  if v ~= v then return '"nan"' end
  if v == huge then return '"inf"' end
  if v == -huge then return '"-inf"' end
  local s = sformat('%.14g', v)
  return (sgsub(s, ',', '.'))
end

local function key_text(k)
  local tk = type(k)
  if tk == 'string' then return k end
  if tk == 'number' then return json_number(k) end
  return tostring(k)
end

local function encode(v, buf, path)
  local t = type(v)
  if t == 'string' then
    buf[#buf + 1] = json_string(v)
  elseif t == 'number' then
    buf[#buf + 1] = json_number(v)
  elseif t == 'boolean' then
    buf[#buf + 1] = v and 'true' or 'false'
  elseif t == 'table' then
    if path[v] then buf[#buf + 1] = '"<cycle>"'; return end
    path[v] = true
    local n = 0
    for _ in pairs(v) do n = n + 1 end
    if n == 0 then
      buf[#buf + 1] = '{}'
    else
      local is_array = true
      for i = 1, n do
        if rawget(v, i) == nil then is_array = false; break end
      end
      if is_array then
        buf[#buf + 1] = '['
        for i = 1, n do
          if i > 1 then buf[#buf + 1] = ',' end
          encode(rawget(v, i), buf, path)
        end
        buf[#buf + 1] = ']'
      else
        local entries = {}
        for k, x in pairs(v) do entries[#entries + 1] = { key_text(k), type(k), x } end
        tsort(entries, function(a, b)
          if a[1] ~= b[1] then return bytelt(a[1], b[1]) end
          return a[2] < b[2]
        end)
        buf[#buf + 1] = '{'
        for i = 1, #entries do
          if i > 1 then buf[#buf + 1] = ',' end
          buf[#buf + 1] = json_string(entries[i][1])
          buf[#buf + 1] = ':'
          encode(entries[i][3], buf, path)
        end
        buf[#buf + 1] = '}'
      end
    end
    path[v] = nil
  else
    buf[#buf + 1] = 'null'
  end
end

function M.to_json(t)
  local buf = {}
  encode(t, buf, {})
  return tconcat(buf)
end

----------------------------------------------------------------------------------------------------------------
-- collect
local function first_field(e, fields)
  for i = 1, #fields do
    local v = e[fields[i]]
    if v ~= nil then return v end
  end
  return nil
end

local function weapon_entries(container, clsids)
  local out, n = {}, 0
  if type(container) ~= 'table' then return out, n end
  for i = 1, #clsids do
    local id = clsids[i]
    local ok = pcall(function()
      local e = container[id]
      if type(e) ~= 'table' then return end
      local name = first_field(e, WEAPON_NAME_FIELDS)
      local weight = first_field(e, WEAPON_WEIGHT_FIELDS)
      local entry = {}
      if type(name) == 'string' then entry.name = name end
      if weight ~= nil then
        local c = copy(weight, 1, {})
        if c ~= nil then entry.weight = c end
      end
      if entry.name ~= nil or entry.weight ~= nil then out[id] = entry; n = n + 1 end
    end)
    if not ok then out[id] = nil end
  end
  return out, n
end

local function find_version(api, env)
  for i = 1, #VERSION_SOURCES do
    local ok, v = pcall(VERSION_SOURCES[i].get, api, env)
    if ok then
      if type(v) == 'number' then v = tostring(v) end
      if type(v) == 'string' and v ~= '' then return v end
    end
  end
  return nil
end

-- the CLSID of every launcher of a copied Pylons table
local function clsids_of(pylons, set)
  if type(pylons) ~= 'table' then return end
  for _, p in pairs(pylons) do
    if type(p) == 'table' and type(p.Launchers) == 'table' then
      for _, l in pairs(p.Launchers) do
        if type(l) == 'table' and type(l.CLSID) == 'string' then set[l.CLSID] = true end
      end
    end
  end
end

function M.collect(api, env)
  if type(api) ~= 'table' then api = {} end
  if type(env) ~= 'table' then env = {} end
  local res = { format = FORMAT, aircraft = {}, weapons = {}, sources = { weapons = 'none' }, errors = {} }
  local errors = res.errors
  local clsid_set = {}

  local function err(ty, field, msg)
    errors[#errors + 1] = ty .. ' : ' .. field .. ' : ' .. tostring(msg)
  end

  local function read_field(ty, u, field, store)
    local ok, e = pcall(function()
      local v = u[field]
      if v ~= nil then store(v) end
    end)
    if not ok then err(ty, field, e) end
  end

  local function read_category(tbl, category)
    if type(tbl) ~= 'table' then return end
    local names = sorted_strings(tbl)
    for k in pairs(tbl) do
      if type(k) ~= 'string' then err(tostring(k), '*', 'the type is not a string') end
    end
    for _, ty in ipairs(names) do
      local ok, u = pcall(function() return tbl[ty] end)
      if not ok then
        err(ty, '*', u)
      elseif res.aircraft[ty] ~= nil then
        err(ty, '*', 'type declared twice')
      else
        local entry = { category = category, masses = {} }
        res.aircraft[ty] = entry
        if type(u) ~= 'table' then
          err(ty, '*', 'not a table (' .. type(u) .. ')')
        else
          read_field(ty, u, 'DisplayName', function(v) entry.display_name = copy(v, 1, {}) end)
          read_field(ty, u, 'HumanCockpit', function(v) if type(v) == 'boolean' then entry.human_cockpit = v end end)
          read_field(ty, u, 'panelRadio', function(v) entry.panel_radio = copy(v, 1, {}) end)
          read_field(ty, u, 'Pylons', function(v)
            entry.pylons = copy(v, 1, {})
            clsids_of(entry.pylons, clsid_set)
          end)
          for i = 1, #MASS_FIELDS do
            local f = MASS_FIELDS[i]
            read_field(ty, u, f, function(v) entry.masses[f] = copy(v, 1, {}) end)
          end
        end
      end
    end
  end

  read_category(api.plane_by_type, 'plane')
  read_category(api.helicopter_by_type, 'helicopter')

  -- weapons: the first source that names at least one CLSID is kept, for all of them
  local clsids = {}
  for id in pairs(clsid_set) do clsids[#clsids + 1] = id end
  tsort(clsids, bytelt)
  if #clsids > 0 then
    for i = 1, #WEAPON_SOURCES do
      local ok, container = pcall(WEAPON_SOURCES[i].get, api, env)
      if ok then
        local found, n = weapon_entries(container, clsids)
        if n > 0 then
          res.weapons = found
          res.sources.weapons = WEAPON_SOURCES[i].name
          break
        end
      end
    end
  end

  res.dcs_version = find_version(api, env)
  return res
end

----------------------------------------------------------------------------------------------------------------
-- environment: the keys (and their types) the sources look at
local MAX_KEYS = 1000

local function key_types(t)
  local out, n = {}, 0
  for k, v in pairs(t) do
    if type(k) == 'string' then
      n = n + 1
      if n > MAX_KEYS then out['<plus>'] = 'truncated'; break end
      out[k] = type(v)
    end
  end
  return out
end

local function describe_container(c)
  local d = { type = type(c) }
  if type(c) == 'table' then
    local n = 0
    for _ in pairs(c) do n = n + 1 end
    d.n = n
    local names = sorted_strings(c)
    if #names > 0 then
      d.sample_key = names[1]
      local e = c[names[1]]
      d.sample_type = type(e)
      if type(e) == 'table' then d.sample_fields = key_types(e) end
    end
  end
  return d
end

function M.environment(env)
  if type(env) ~= 'table' then env = {} end
  local res = { format = ENV_FORMAT, me_db_api = {}, globals = {}, weapon_sources = {}, version_sources = {} }
  local api = env.me_db_api
  res.me_db_api_type = type(api)
  if type(api) == 'table' then res.me_db_api = key_types(api) end
  for i = 1, #ENV_GLOBALS do
    local name = ENV_GLOBALS[i]
    local ok, v = pcall(function() return env[name] end)
    if ok and v ~= nil then
      local d = { type = type(v) }
      if type(v) == 'table' then d.keys = key_types(v)
      elseif type(v) == 'string' or type(v) == 'number' then d.value = v end
      res.globals[name] = d
    end
  end
  for i = 1, #WEAPON_SOURCES do
    local ok, c = pcall(WEAPON_SOURCES[i].get, api, env)
    if ok then res.weapon_sources[WEAPON_SOURCES[i].name] = describe_container(c) end
  end
  for i = 1, #VERSION_SOURCES do
    local ok, v = pcall(VERSION_SOURCES[i].get, api, env)
    if ok and v ~= nil then
      local d = { type = type(v) }
      if type(v) == 'string' or type(v) == 'number' then d.value = v end
      res.version_sources[VERSION_SOURCES[i].name] = d
    end
  end
  return res
end

----------------------------------------------------------------------------------------------------------------
function M.summary(res)
  local planes, helis, human, radio, pylons, weapons, nerr = 0, 0, 0, 0, 0, 0, 0
  for _, a in pairs(res.aircraft) do
    if a.category == 'plane' then planes = planes + 1 else helis = helis + 1 end
    if a.human_cockpit == true then human = human + 1 end
    if a.panel_radio ~= nil then radio = radio + 1 end
    if a.pylons ~= nil then pylons = pylons + 1 end
  end
  for _ in pairs(res.weapons) do weapons = weapons + 1 end
  for _ in pairs(res.errors) do nerr = nerr + 1 end
  return sformat('types=%d planes=%d helicopters=%d human_cockpit=%d panel_radio=%d pylons=%d weapons=%d errors=%d '
    .. 'weapons_source=%s dcs_version=%s', planes + helis, planes, helis, human, radio, pylons, weapons, nerr,
    tostring(res.sources.weapons), tostring(res.dcs_version))
end

-- To call in the "gui" state: the releve, the environment and the summary line, joined by M.SEP.
function M.run()
  local g = _G
  local res = M.collect(g.me_db_api, g)
  return M.to_json(res) .. M.SEP .. M.to_json(M.environment(g)) .. M.SEP .. M.summary(res)
end

return M
