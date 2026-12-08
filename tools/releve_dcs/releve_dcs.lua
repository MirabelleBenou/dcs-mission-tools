-- releve_dcs.lua : exporter of the aircraft tables of the installed game (radio panels, pylons, masses, names).
-- Lua 5.1 block that returns the module table M. No side effect when loaded, no require, no I/O outside M.run
-- (M.run itself does no file I/O either: the hook writes the files). Written from scratch.
--
--   M.collect(api[, env])  pure: table of the schema "mission-tools-releve/1" built from api.plane_by_type and
--                          api.helicopter_by_type (api = me_db_api of the game). env (optional, the globals: _G in
--                          the game) lets the weapon and version sources reach global tables.
--   M.to_json(t)           stable JSON: sorted keys (byte order), compact.
--   M.environment(env[, clsids])  what the sources look for, as seen in the game, to correct a source.
--   M.summary(result[, n_clsids]) one line of counts for the log.
--   weapon_categories / sources.editor_categories: per CLSID, what the editor holds about a weapon's category.
--   M.run(api, env)        to call in the "gui" state: the three texts joined by M.SEP.

local M = {}

local type, pairs, ipairs, pcall, tostring, rawget, next = type, pairs, ipairs, pcall, tostring, rawget, next
local sformat, sbyte, sgsub, sfind, ssub, slower = string.format, string.byte, string.gsub, string.find, string.sub,
                                                   string.lower
local tconcat, tsort = table.concat, table.sort
local huge = math.huge

local FORMAT = 'mission-tools-releve/1'
local ENV_FORMAT = 'mission-tools-releve-env/1'
local MAX_DEPTH = 12
local COPY_BUDGET = 100000       -- nodes per copied field
-- { nodes, levels } of the copies of the category fields, and of the samples of the environment
local CAT_LIMITS = { category = { 16, 2 }, attribute = { 64, 2 }, ws_type = { 64, 2 }, editor = { 64, 3 } }
local ENV_COPY_NODES, ENV_COPY_LEVELS = 2000, 4
local AIRCRAFT_PROBES = { 'Mi-24P', 'F-16C_50', 'UH-1H' }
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
-- numbers and keys as text
local function number_text(v)
  if v ~= v then return 'nan' end
  if v == huge then return 'inf' end
  if v == -huge then return '-inf' end
  local s = sformat('%.14g', v)
  return (sgsub(s, ',', '.'))
end

local KEY_PRIORITY = { string = 1, number = 2, boolean = 3 }

-- The keys of a table that can be written, one entry per key text: {text=, key=, kind=}. When two keys give the same
-- text ([1] and ["1"], [true] and ["true"]) the string key is kept, else the number, else the boolean, whatever the
-- order of pairs. Sorted by byte order of the text when `sorted`.
local function key_entries(t, sorted)
  local best = {}
  for k in pairs(t) do
    local tk = type(k)
    local p = KEY_PRIORITY[tk]
    if p then
      local txt
      if tk == 'string' then txt = k elseif tk == 'number' then txt = number_text(k) else txt = tostring(k) end
      local cur = best[txt]
      if cur == nil or p < cur.p or (p == cur.p and tk == 'number' and k < cur.key) then
        best[txt] = { text = txt, key = k, p = p, kind = tk }
      end
    end
  end
  local list = {}
  for _, e in pairs(best) do list[#list + 1] = e end
  if sorted then tsort(list, function(x, y) return bytelt(x.text, y.text) end) end
  return list
end

----------------------------------------------------------------------------------------------------------------
-- copy: strings, numbers, booleans and tables only. A function, userdata or thread is omitted with its key; a cycle
-- becomes "<cycle>"; a table below MAX_DEPTH levels becomes "<profond>"; past the node budget a value becomes
-- "<trop>" (and budget.over is set). A boolean key is turned into text, a key of another type is dropped, and
-- one entry only is kept per key text (see key_entries).
local function copy(v, depth, path, budget)
  local t = type(v)
  if t ~= 'string' and t ~= 'number' and t ~= 'boolean' and t ~= 'table' then return nil end
  budget.n = budget.n - 1
  if budget.n < 0 then budget.over = true; return '<trop>' end
  if t ~= 'table' then return v end
  if path[v] then return '<cycle>' end
  if depth > MAX_DEPTH then return '<profond>' end
  path[v] = true
  local out = {}
  for _, e in ipairs(key_entries(v, false)) do
    local k = e.key
    if e.kind == 'boolean' then k = e.text end
    local c = copy(v[e.key], depth + 1, path, budget)
    if c ~= nil then out[k] = c end
  end
  path[v] = nil
  return out
end
-- copy of one value with a fresh budget; second result true when the budget ran out
local function copy_value(v)
  local budget = { n = COPY_BUDGET }
  local c = copy(v, 1, {}, budget)
  return c, budget.over == true
end
M.copy = function(v) return (copy_value(v)) end

-- Bounded copy for the large values of the editor (the category fields): same rules as `copy`, but with one node
-- budget for the whole value and a limit of table levels (the value itself is level 1). A table whose keys, counted
-- by pairs and stopping as soon as they pass the remaining budget, do not fit becomes "<trop>" at once: no sort, no
-- walk. A value is cut when its copy holds a "<trop>" or a "<profond>". Second result: true when the value is cut.
local function copy_small(v, max_nodes, max_levels)
  local state = { n = max_nodes, cut = false }
  local path = {}
  local function rec(x, level)
    local t = type(x)
    if t ~= 'string' and t ~= 'number' and t ~= 'boolean' and t ~= 'table' then return nil end
    state.n = state.n - 1
    if state.n < 0 then state.cut = true; return '<trop>' end
    if t ~= 'table' then return x end
    if path[x] then return '<cycle>' end
    if level > max_levels then state.cut = true; return '<profond>' end
    local count = 0
    for _ in pairs(x) do
      count = count + 1
      if count > state.n then state.cut = true; return '<trop>' end
    end
    path[x] = true
    local out = {}
    for _, e in ipairs(key_entries(x, false)) do
      local k = e.key
      if e.kind == 'boolean' then k = e.text end
      local c = rec(x[e.key], level + 1)
      if c ~= nil then out[k] = c end
    end
    path[x] = nil
    return out
  end
  local c = rec(v, 1)
  return c, state.cut
end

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
  if v ~= v or v == huge or v == -huge then return '"' .. number_text(v) .. '"' end
  return number_text(v)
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
        local entries = key_entries(v, true)
        buf[#buf + 1] = '{'
        for i = 1, #entries do
          if i > 1 then buf[#buf + 1] = ',' end
          buf[#buf + 1] = json_string(entries[i].text)
          buf[#buf + 1] = ':'
          encode(v[entries[i].key], buf, path)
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

-- name and weight of each CLSID in a container. Returns the entries, how many have something, how many have a name.
local function weapon_entries(container, clsids)
  local out, n, named = {}, 0, 0
  if type(container) ~= 'table' then return out, n, named end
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
        local c = copy_value(weight)
        if c ~= nil then entry.weight = c end
      end
      if entry.name ~= nil or entry.weight ~= nil then
        out[id] = entry
        n = n + 1
        if entry.name ~= nil then named = named + 1 end
      end
    end)
    if not ok and out[id] ~= nil then out[id] = nil; n = n - 1 end
  end
  return out, n, named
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

-- Second result: the sorted list of the CLSID looked for (for M.environment and M.summary).
function M.collect(api, env)
  if type(api) ~= 'table' then api = {} end
  if type(env) ~= 'table' then env = {} end
  local res = { format = FORMAT, aircraft = {}, weapons = {}, weapon_categories = {},
               sources = { weapons = 'none', weapon_categories = 'none', editor_categories = 'none' }, errors = {} }
  local errors = res.errors
  local clsid_set = {}

  local function err(ty, field, msg)
    errors[#errors + 1] = ty .. ' : ' .. field .. ' : ' .. tostring(msg)
  end

  local function read_field(ty, u, field, store)
    local ok, e = pcall(function()
      local v = u[field]
      if v ~= nil then
        local c, over = copy_value(v)
        if over then err(ty, field, 'copy budget exceeded') end
        if c ~= nil then store(c) end
      end
    end)
    if not ok then err(ty, field, e) end
  end

  local function read_category(key, category)
    local okt, tbl = pcall(function() return api[key] end)
    if not okt then err('(api)', key, tbl); return end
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
          read_field(ty, u, 'DisplayName', function(c) entry.display_name = c end)
          read_field(ty, u, 'HumanCockpit', function(c) if type(c) == 'boolean' then entry.human_cockpit = c end end)
          read_field(ty, u, 'panelRadio', function(c) entry.panel_radio = c end)
          read_field(ty, u, 'Pylons', function(c)
            entry.pylons = c
            clsids_of(c, clsid_set)
          end)
          for i = 1, #MASS_FIELDS do
            local f = MASS_FIELDS[i]
            read_field(ty, u, f, function(c) entry.masses[f] = c end)
          end
        end
      end
    end
  end

  read_category('plane_by_type', 'plane')
  read_category('helicopter_by_type', 'helicopter')

  -- weapons: the source that names the most CLSID is kept, for all of them; on a tie the first in the order
  local clsids = {}
  for id in pairs(clsid_set) do clsids[#clsids + 1] = id end
  tsort(clsids, bytelt)
  if #clsids > 0 then
    local best
    for i = 1, #WEAPON_SOURCES do
      local ok, container = pcall(WEAPON_SOURCES[i].get, api, env)
      if ok then
        local found, n, named = weapon_entries(container, clsids)
        if n > 0 and (best == nil or named > best.named) then
          best = { found = found, named = named, name = WEAPON_SOURCES[i].name, container = container }
        end
      end
    end
    if best then
      res.weapons = best.found
      res.sources.weapons = best.name
    end

    -- categories: the fields of the kept weapon source, and the editor's own table, for each CLSID looked for
    local container = best and best.container
    local okt, editor = pcall(function() return api.category_by_weapon_CLSID end)
    if not okt then err('(api)', 'category_by_weapon_CLSID', editor); editor = nil end
    local any_weapon, any_editor = false, false
    local cut_count = { category = 0, attribute = 0, ws_type = 0, editor = 0 }
    for i = 1, #clsids do
      local id = clsids[i]
      local entry = {}
      local function put(key, v)
        if v ~= nil then
          local lim = CAT_LIMITS[key]
          local c, cut = copy_small(v, lim[1], lim[2])
          if cut then cut_count[key] = cut_count[key] + 1 end
          if c ~= nil then entry[key] = c end
        end
      end
      if type(container) == 'table' then
        local ok, e = pcall(function()
          local w = container[id]
          if type(w) ~= 'table' then return end
          put('category', w.category)
          put('attribute', w.attribute)
          put('ws_type', w.wsTypeOfWeapon)
        end)
        if not ok then errors[#errors + 1] = id .. ' : weapon_categories : ' .. tostring(e) end
      end
      if type(editor) == 'table' then
        local ok, e = pcall(function() put('editor', editor[id]) end)
        if not ok then errors[#errors + 1] = id .. ' : weapon_categories : ' .. tostring(e) end
      end
      if next(entry) ~= nil then
        res.weapon_categories[id] = entry
        if entry.category ~= nil or entry.attribute ~= nil or entry.ws_type ~= nil then any_weapon = true end
        if entry.editor ~= nil then any_editor = true end
      end
    end
    for _, key in ipairs({ 'category', 'attribute', 'ws_type', 'editor' }) do
      if cut_count[key] > 0 then
        errors[#errors + 1] = 'weapon_categories : ' .. key .. ' : ' .. cut_count[key] .. ' values cut (at most '
          .. CAT_LIMITS[key][1] .. ' nodes, ' .. CAT_LIMITS[key][2] .. ' levels)'
      end
    end
    if any_weapon then res.sources.weapon_categories = res.sources.weapons end
    if any_editor then res.sources.editor_categories = 'me_db_api.category_by_weapon_CLSID' end
  end

  res.dcs_version = find_version(api, env)
  return res, clsids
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

local function describe_container(c, clsids)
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
    -- named: the entries that carry a name, among the CLSID looked for when they are given, else among all
    local named = 0
    local function has_name(e)
      if type(e) ~= 'table' then return false end
      return type(first_field(e, WEAPON_NAME_FIELDS)) == 'string'
    end
    if clsids then
      for i = 1, #clsids do
        local ok, r = pcall(function() return has_name(c[clsids[i]]) end)
        if ok and r then named = named + 1 end
      end
    else
      for _, e in pairs(c) do
        local ok, r = pcall(has_name, e)
        if ok and r then named = named + 1 end
      end
    end
    d.named = named
  end
  return d
end

-- what the editor holds about the category of a weapon: the shape of api.category_by_weapon_CLSID, and every global key
-- or key of api whose name looks like a category (the names of the categories may live there)
local EDITOR_TABLE = 'category_by_weapon_CLSID'
local function categories_environment(env, api, clsids, out, errors)
  local et = { type = 'nil' }
  out.editor_table = et
  local function note(msg) errors[#errors + 1] = msg end
  if type(api) == 'table' then
    local ok, tbl = pcall(function() return api[EDITOR_TABLE] end)
    if not ok then note(EDITOR_TABLE .. ' : ' .. tostring(tbl)); tbl = nil end
    et.type = type(tbl)
    if type(tbl) == 'table' then
      local n, vt = 0, {}
      for _, v in pairs(tbl) do
        n = n + 1
        local t = type(v)
        vt[t] = (vt[t] or 0) + 1
      end
      et.n, et.value_types = n, vt
      local samples, got = {}, 0
      if clsids then
        for i = 1, #clsids do
          if got >= 5 then break end
          local oks, v = pcall(function() return tbl[clsids[i]] end)
          if oks and v ~= nil then
            got = got + 1
            local c = copy_small(v, ENV_COPY_NODES, ENV_COPY_LEVELS)
            if c ~= nil then samples[clsids[i]] = c end
          end
        end
      end
      et.samples = samples
    end
  end
  local function scan(tbl, prefix, skip)
    if type(tbl) ~= 'table' then return end
    local ok, e = pcall(function()
      for _, k in ipairs(sorted_strings(tbl)) do
        if sfind(slower(k), 'categor', 1, true) and k ~= skip then
          local v = tbl[k]
          local d = { type = type(v) }
          if type(v) == 'table' then
            local n = 0
            for _ in pairs(v) do n = n + 1 end
            d.n = n
            if n <= 64 then d.copy = copy_small(v, ENV_COPY_NODES, ENV_COPY_LEVELS) end
          end
          out.names[prefix .. k] = d
        end
      end
    end)
    if not ok then note(prefix .. '* : ' .. tostring(e)) end
  end
  scan(env, '_G.', nil)
  scan(api, 'me_db_api.', EDITOR_TABLE)
end

function M.environment(env, clsids)
  if type(env) ~= 'table' then env = {} end
  local res = { format = ENV_FORMAT, me_db_api = {}, globals = {}, weapon_sources = {}, version_sources = {},
                aircraft_fields = {}, errors = {} }
  local oka, api = pcall(function() return env.me_db_api end)
  if not oka then
    res.errors[#res.errors + 1] = 'me_db_api : ' .. tostring(api)
    api = nil
  end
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
    if ok then
      local okd, d = pcall(describe_container, c, clsids)
      if okd then res.weapon_sources[WEAPON_SOURCES[i].name] = d end
    end
  end
  for i = 1, #VERSION_SOURCES do
    local ok, v = pcall(VERSION_SOURCES[i].get, api, env)
    if ok and v ~= nil then
      local d = { type = type(v) }
      if type(v) == 'string' or type(v) == 'number' then d.value = v end
      res.version_sources[VERSION_SOURCES[i].name] = d
    end
  end
  -- the fields of a few aircraft, to find a panelRadio or a Pylons that would be named otherwise
  if type(api) == 'table' then
    local wanted = {}
    local tables = {}
    for _, key in ipairs({ 'plane_by_type', 'helicopter_by_type' }) do
      local ok, tbl = pcall(function() return api[key] end)
      if ok and type(tbl) == 'table' then
        tables[#tables + 1] = tbl
        local names = sorted_strings(tbl)
        if names[1] then wanted[names[1]] = true end
      else
        res.errors[#res.errors + 1] = key .. ' : ' .. (ok and ('not a table (' .. type(tbl) .. ')') or tostring(tbl))
      end
    end
    for i = 1, #AIRCRAFT_PROBES do wanted[AIRCRAFT_PROBES[i]] = true end
    for ty in pairs(wanted) do
      for i = 1, #tables do
        local ok, u = pcall(function() return tables[i][ty] end)
        if ok and type(u) == 'table' then
          res.aircraft_fields[ty] = key_types(u)
          break
        end
      end
    end
  end
  res.categories = { names = {} }
  local okc, ec = pcall(categories_environment, env, api, clsids, res.categories, res.errors)
  if not okc then res.errors[#res.errors + 1] = 'categories : ' .. tostring(ec) end
  return res
end

----------------------------------------------------------------------------------------------------------------
function M.summary(res, n_clsids)
  local planes, helis, human, radio, pylons, weapons, nerr = 0, 0, 0, 0, 0, 0, 0
  local ncat, ned = 0, 0
  for _, c in pairs(res.weapon_categories or {}) do
    if c.category ~= nil then ncat = ncat + 1 end
    if c.editor ~= nil then ned = ned + 1 end
  end
  for _, a in pairs(res.aircraft) do
    if a.category == 'plane' then planes = planes + 1 else helis = helis + 1 end
    if a.human_cockpit == true then human = human + 1 end
    if a.panel_radio ~= nil then radio = radio + 1 end
    if a.pylons ~= nil then pylons = pylons + 1 end
  end
  for _ in pairs(res.weapons) do weapons = weapons + 1 end
  for _ in pairs(res.errors) do nerr = nerr + 1 end
  return sformat('types=%d planes=%d helicopters=%d human_cockpit=%d panel_radio=%d pylons=%d clsids=%d weapons=%d '
    .. 'errors=%d weapons_source=%s dcs_version=%s categories=%d editor_categories=%d', planes + helis, planes, helis, human, radio, pylons,
    n_clsids or 0, weapons, nerr, tostring(res.sources.weapons), tostring(res.dcs_version), ncat, ned)
end

-- To call in the "gui" state with the table me_db_api and the globals: the releve, the environment and the summary
-- line, joined by M.SEP. Without arguments: me_db_api and _G of the state.
function M.run(api, env)
  if type(env) ~= 'table' then env = _G end
  if api == nil then
    local ok, v = pcall(function() return env.me_db_api end)
    if ok then api = v end
  end
  local res, clsids = M.collect(api, env)
  local envres = M.environment(env, clsids)
  return M.to_json(res) .. M.SEP .. M.to_json(envres) .. M.SEP .. M.summary(res, #clsids)
end

return M
