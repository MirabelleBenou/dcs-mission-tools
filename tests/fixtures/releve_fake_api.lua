-- A fake me_db_api for tests/test_releve_dcs.py: run in a Lua state, it defines the globals me_db_api (the tables of the
-- aircraft editor of the game, reduced to a few invented types) and __DCS_VERSION__. Nothing here comes from the game.
__DCS_VERSION__ = '9.9.99.99999'

local weapons = {
  ['{FAKE-BOMB-250}'] = { displayName = 'Fake bomb 250', Weight = 250 },
  ['{FAKE-ROCKET-POD}'] = { displayName = 'Fake rocket pod', Weight = '120.5' },
  ['{FAKE-TANK}'] = { displayName = 'Fake tank \195\169\195\160' },
}

me_db_api = {
  db = { Weapons = { ByCLSID = weapons } },
  plane_by_type = {
    ['FakePlane-A'] = {
      DisplayName = 'Fake Plane A',
      HumanCockpit = true,
      EmptyWeight = '8891', M_empty = 8891.5, AmmoWeight = 0, MaxFuelWeight = 3000, M_fuel_max = 3000,
      MaxTakeOffWeight = 15000, M_max = 15000, HardpointRacksWeight = 12,
      Guns = { { name = 'Fake gun' } },
      AddPropAircraft = { { id = 'FakeOption', control = 'checkbox' } },
      Skill = 'not exported',
      panelRadio = {
        [1] = { name = 'Fake VHF', range = { min = 118, max = 151.975 }, channels = { 1, 2, 3 } },
        [2] = { name = 'Fake UHF', range = { { min = 225, max = 399.975 }, { min = 100, max = 110 } }, channels = {} },
      },
      Pylons = {
        { Number = 1, Launchers = { { CLSID = '{FAKE-BOMB-250}' }, { CLSID = '{FAKE-ROCKET-POD}' } } },
        { Number = 2, Launchers = { { CLSID = '{FAKE-BOMB-250}' }, { CLSID = '{FAKE-UNKNOWN}' } } },
      },
    },
    ['FakePlane-B'] = {
      DisplayName = 'Fake Plane B',
      HumanCockpit = false,
      EmptyWeight = 5000,
      Pylons = { { Number = 1, Launchers = { { CLSID = '{FAKE-TANK}' } } } },
    },
    -- no panelRadio, no Pylons, a text for HumanCockpit (not a boolean: not exported)
    ['FakePlane-C'] = { HumanCockpit = 'yes', MaxTakeOffWeight = '30000' },
    -- reading panelRadio raises an error: the type stays with what could be read
    ['FakePlane-Broken'] = setmetatable({ DisplayName = 'Fake broken', EmptyWeight = 1234 }, {
      __index = function(_, k)
        if k == 'panelRadio' then error('fake failure on ' .. k) end
        return nil
      end,
    }),
    ['FakePlane-NotATable'] = 'oops',
  },
  helicopter_by_type = {
    ['FakeHeli-A'] = {
      DisplayName = 'Fake Heli A',
      HumanCockpit = true,
      EmptyWeight = 8000, MaxFuelWeight = 1500, MaxTakeOffWeight = 11500,
      panelRadio = { [1] = { name = 'Fake R-828', range = { min = 20, max = 59.975 }, channels = { 1, 2 } } },
      Pylons = { { Number = 1, Launchers = { { CLSID = '{FAKE-ROCKET-POD}' } } } },
    },
    ['FakeHeli-B'] = { DisplayName = 'Fake Heli B', HumanCockpit = false, M_empty = 100 },
  },
}
