"""Tests de l'exporteur des appareils de DCS (tools/releve_dcs/) et de son lecteur (tools/read_releve_dcs.py).

Rien de DCS ici : le jeu est simulé par tests/fixtures/releve_fake_api.lua, joué sous lupa (Lua 5.1 et LuaJIT 2.1).
  - le module (releve_dcs.lua) : sous les deux interpréteurs ;
  - le crochet (MissionToolsReleve-hook.lua) : sous Lua 5.1, avec DCS, net et lfs simulés ;
  - le lecteur (read_releve_dcs.py) : en sous-processus.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import lupa.lua51
import lupa.luajit21
import pytest

ROOT = Path(__file__).resolve().parent.parent
MODULE = ROOT / 'tools' / 'releve_dcs' / 'releve_dcs.lua'
HOOK = ROOT / 'tools' / 'releve_dcs' / 'MissionToolsReleve-hook.lua'
READER = ROOT / 'tools' / 'read_releve_dcs.py'
FIXTURE = ROOT / 'tests' / 'fixtures' / 'releve_fake_api.lua'
VERSION = '9.9.99.99999'

RUNTIMES = {'lua51': lupa.lua51, 'luajit21': lupa.luajit21}


# ------------------------------------------------------------------------------------------------ aides
@pytest.fixture(params=sorted(RUNTIMES))
def lua(request):
    """Un état Lua (5.1, puis LuaJIT 2.1) où le module est chargé dans M et le faux me_db_api défini."""
    rt = RUNTIMES[request.param].LuaRuntime(encoding=None)
    rt.execute(b'M = (function()\n' + MODULE.read_bytes() + b'\nend)()')
    rt.execute(FIXTURE.read_bytes())
    return rt


def run(rt, code):
    return rt.execute(code.encode('utf-8') if isinstance(code, str) else code)


def releve(rt, extra=''):
    """Le relevé du faux me_db_api, décodé (l'exporteur écrit de l'UTF-8)."""
    out = run(rt, extra + '\nreturn M.to_json(M.collect(me_db_api, _G))')
    return json.loads(out.decode('utf-8'))


def collect_of(rt, api_lua, env_lua='nil'):
    """Le relevé d'un me_db_api donné en code Lua."""
    out = run(rt, 'return M.to_json(M.collect(%s, %s))' % (api_lua, env_lua))
    return json.loads(out.decode('utf-8'))


def plane_with(field, value_lua):
    return 'plane_by_type = { P = { %s = %s } }' % (field, value_lua)


# ------------------------------------------------------------------------------------------------ le module
def test_module_loads_in_one_block_without_side_effect():
    code = '\n'.join(ln for ln in MODULE.read_text('utf-8').split('\n') if not ln.lstrip().startswith('--'))
    for banned in (r'\brequire\b', r'\bio\.', r'\bos\.', r'\bloadstring\b', r'\bdofile\b', r'\bsetfenv\b'):
        assert not re.search(banned, code), banned
    for name, runtime in RUNTIMES.items():
        rt = runtime.LuaRuntime(encoding=None)
        before = sorted(k for k in rt.globals().keys())
        # une E/S qui servirait au chargement échouerait ici
        rt.execute(b'io, os = nil, nil')
        M = rt.execute(b'return (function()\n' + MODULE.read_bytes() + b'\nend)()')
        after = sorted(k for k in rt.globals().keys())
        assert [k for k in after if k not in before and k not in (b'io', b'os')] == [], name
        for fn in ('collect', 'to_json', 'environment', 'run'):
            assert callable(M[fn.encode()]), (name, fn)


def test_collect_follows_the_schema_field_by_field(lua):
    r = releve(lua)
    assert set(r) == {'format', 'dcs_version', 'aircraft', 'weapons', 'weapon_categories', 'sources', 'errors'}
    assert r['format'] == 'mission-tools-releve/1'
    assert r['dcs_version'] == VERSION
    assert sorted(r['aircraft']) == ['FakeHeli-A', 'FakeHeli-B', 'FakePlane-A', 'FakePlane-B', 'FakePlane-Broken',
                                     'FakePlane-C', 'FakePlane-NotATable']
    a = r['aircraft']['FakePlane-A']
    assert a == {
        'category': 'plane',
        'display_name': 'Fake Plane A',
        'human_cockpit': True,
        'panel_radio': [
            {'name': 'Fake VHF', 'range': {'min': 118, 'max': 151.975}, 'channels': [1, 2, 3]},
            {'name': 'Fake UHF', 'range': [{'min': 225, 'max': 399.975}, {'min': 100, 'max': 110}], 'channels': {}},
        ],
        'pylons': [
            {'Number': 1, 'Launchers': [{'CLSID': '{FAKE-BOMB-250}'}, {'CLSID': '{FAKE-ROCKET-POD}'}]},
            {'Number': 2, 'Launchers': [{'CLSID': '{FAKE-BOMB-250}'}, {'CLSID': '{FAKE-UNKNOWN}'}]},
        ],
        # un nombre écrit en texte reste du texte ; les champs hors liste (Guns, AddPropAircraft, Skill) ne sortent pas
        'masses': {'EmptyWeight': '8891', 'M_empty': 8891.5, 'AmmoWeight': 0, 'MaxFuelWeight': 3000, 'M_fuel_max': 3000,
                   'MaxTakeOffWeight': 15000, 'M_max': 15000, 'HardpointRacksWeight': 12},
    }
    assert r['aircraft']['FakePlane-B'] == {
        'category': 'plane', 'display_name': 'Fake Plane B', 'human_cockpit': False, 'masses': {'EmptyWeight': 5000},
        'pylons': [{'Number': 1, 'Launchers': [{'CLSID': '{FAKE-TANK}'}]}]}
    # HumanCockpit qui n'est pas un booléen : absent ; ni panelRadio ni Pylons ni DisplayName : absents
    assert r['aircraft']['FakePlane-C'] == {'category': 'plane', 'masses': {'MaxTakeOffWeight': '30000'}}
    assert r['aircraft']['FakeHeli-A'] == {
        'category': 'helicopter', 'display_name': 'Fake Heli A', 'human_cockpit': True,
        'panel_radio': [{'name': 'Fake R-828', 'range': {'min': 20, 'max': 59.975}, 'channels': [1, 2]}],
        'pylons': [{'Number': 1, 'Launchers': [{'CLSID': '{FAKE-ROCKET-POD}'}]}],
        'masses': {'EmptyWeight': 8000, 'MaxFuelWeight': 1500, 'MaxTakeOffWeight': 11500}}
    assert r['aircraft']['FakeHeli-B'] == {
        'category': 'helicopter', 'display_name': 'Fake Heli B', 'human_cockpit': False, 'masses': {'M_empty': 100}}
    assert r['weapons'] == {
        '{FAKE-BOMB-250}': {'name': 'Fake bomb 250', 'weight': 250},
        '{FAKE-ROCKET-POD}': {'name': 'Fake rocket pod', 'weight': '120.5'},
        '{FAKE-TANK}': {'name': 'Fake tank éà'},
    }
    assert r['sources']['weapons'] == 'me_db_api.db.Weapons.ByCLSID'


def test_a_failing_read_goes_to_errors_and_the_type_stays(lua):
    r = releve(lua)
    assert r['aircraft']['FakePlane-Broken'] == {
        'category': 'plane', 'display_name': 'Fake broken', 'masses': {'EmptyWeight': 1234}}
    assert r['aircraft']['FakePlane-NotATable'] == {'category': 'plane', 'masses': {}}
    assert len(r['errors']) == 2
    assert re.fullmatch(r'FakePlane-Broken : panelRadio : .*fake failure on panelRadio', r['errors'][0])
    assert r['errors'][1] == 'FakePlane-NotATable : * : not a table (string)'


def test_missing_tables_are_empty(lua):
    r = collect_of(lua, '{}')
    assert r == {'format': 'mission-tools-releve/1', 'aircraft': {}, 'weapons': {}, 'weapon_categories': {},
                 'sources': {'weapons': 'none', 'weapon_categories': 'none', 'editor_categories': 'none'},
                 'errors': {}}
    assert collect_of(lua, '{ helicopter_by_type = { H = { EmptyWeight = 1 } } }')['aircraft'] == {
        'H': {'category': 'helicopter', 'masses': {'EmptyWeight': 1}}}
    assert collect_of(lua, 'nil')['aircraft'] == {}


@pytest.mark.parametrize('field', ['panelRadio', 'Pylons'])
def test_copy_cases(lua, field):
    key = 'panel_radio' if field == 'panelRadio' else 'pylons'

    def copied(value_lua):
        return collect_of(lua, '{ %s }' % plane_with(field, value_lua))['aircraft']['P'].get(key)

    # une fonction, un userdata, un thread : omis avec leur clé
    assert copied("{ a = 1, f = function() end, u = io.stdout, th = coroutine.create(function() end), ok = true, "
                  "s = 'x', n = 2.5 }") == {'a': 1, 'ok': True, 's': 'x', 'n': 2.5}
    # un tableau dont un élément est une fonction : plus de suite 1..n, donc un objet
    assert copied('{ 10, function() end, 30 }') == {'1': 10, '3': 30}
    # un cycle : la chaîne <cycle> ; un sous-tableau partagé sans cycle est copié aux deux endroits
    assert copied("(function() local p = { name = 'r' }; p.me = p; p.sub = { back = p }; return p end)()") == {
        'name': 'r', 'me': '<cycle>', 'sub': {'back': '<cycle>'}}
    assert copied('(function() local s = { 1 }; return { a = s, b = s } end)()') == {'a': [1], 'b': [1]}
    # la profondeur : 12 niveaux de tables passent, le 13e devient <profond>
    chain = '(function() local root = {}; local cur = root; for _ = 1, %d do cur.n = {}; cur = cur.n end; return root end)()'
    node, levels = copied(chain % 11), 1
    while isinstance(node, dict) and 'n' in node:
        node, levels = node['n'], levels + 1
    assert levels == 12 and node == {}
    node = copied(chain % 14)
    for _ in range(11):
        node = node['n']
    assert node == {'n': '<profond>'}
    # des clés booléennes deviennent du texte, des clés tables sont abandonnées
    assert copied('{ [true] = 1, [{}] = 2, z = 3 }') == {'true': 1, 'z': 3}


def test_a_text_number_stays_a_text_in_the_masses(lua):
    r = collect_of(lua, "{ plane_by_type = { P = { EmptyWeight = '8891', M_max = 8891 } } }")
    assert r['aircraft']['P']['masses'] == {'EmptyWeight': '8891', 'M_max': 8891}


# ---- to_json
def to_json_bytes(rt, expr):
    return run(rt, 'return M.to_json(%s)' % expr)


@pytest.mark.parametrize('expr, expected', [
    ('{ b = 1, a = 2 }', '{"a":2,"b":1}'),
    ('{ ["\\195\\169"] = 1, B = 2, a = 3, ["10"] = 4, ["2"] = 5 }', '{"10":4,"2":5,"B":2,"a":3,"\u00e9":1}'),
    ('{ 10, 20, 30 }', '[10,20,30]'),
    ('{ [1] = 1, [3] = 3 }', '{"1":1,"3":3}'),
    ('{ [2] = 1 }', '{"2":1}'),
    ('{ 1, 2, x = 3 }', '{"1":1,"2":2,"x":3}'),
    ('{}', '{}'),
    ('{ {} }', '[{}]'),
    ('{ a = {}, b = { {}, { 1 } } }', '{"a":{},"b":[{},[1]]}'),
    ('{ true, false }', '[true,false]'),
    ('{ 0.1, -0.5, 8891, 1e15, 123456789012345678, 2^53, -0 }',
     '[0.1,-0.5,8891,1e+15,1.2345678901235e+17,9.007199254741e+15,-0]'),
    ('{ 1/0, -1/0, 0/0 }', '["inf","-inf","nan"]'),
    ("{ '8891', '1e3' }", '["8891","1e3"]'),
    ('{ f = function() end }', '{"f":null}'),
])
def test_to_json_cases(lua, expr, expected):
    assert to_json_bytes(lua, expr) == expected.encode('utf-8')


def test_to_json_strings(lua):
    raw = to_json_bytes(lua, "'a\"b\\\\c\\n\\r\\t\\b\\f\\0\\1\\31\\127/ \\195\\169 \\226\\130\\172 \\240\\159\\146\\169'")
    assert raw == '"a\\"b\\\\c\\n\\r\\t\\b\\f\\u0000\\u0001\\u001f\x7f/ é € \U0001f4a9"'.encode('utf-8')
    assert json.loads(raw.decode('utf-8')) == 'a"b\\c\n\r\t\b\f\x00\x01\x1f\x7f/ é € \U0001f4a9'


def test_to_json_cycle_does_not_loop(lua):
    assert to_json_bytes(lua, '(function() local t = { a = 1 }; t.self = t; return t end)()') == \
        b'{"a":1,"self":"<cycle>"}'


def test_to_json_is_stable_whatever_the_insertion_order(lua):
    a = to_json_bytes(lua, "(function() local t = {}; for i = 1, 60 do t['k' .. i] = { v = i } end; return t end)()")
    b = to_json_bytes(lua, "(function() local t = {}; for i = 60, 1, -1 do t['k' .. i] = { v = i } end; return t end)()")
    assert a == b
    keys = list(json.loads(a.decode('utf-8')))
    assert keys == sorted(keys)           # ASCII : l'ordre des octets est celui du texte


def test_two_passes_give_the_same_bytes(lua):
    one = run(lua, 'return M.to_json(M.collect(me_db_api, _G))')
    two = run(lua, 'return M.to_json(M.collect(me_db_api, _G))')
    assert one == two
    assert run(lua, 'return M.run()') == run(lua, 'return M.run()')


# ---- sources des armes et de la version
def test_weapon_sources_are_tried_in_order(lua):
    base = "plane_by_type = { P = { Pylons = { { Launchers = { { CLSID = 'X' } } } } } }"
    # 2e source : me_db_api.Weapons.ByCLSID, la première étant absente
    r = collect_of(lua, "{ %s, Weapons = { ByCLSID = { X = { DisplayName = 'Two', weight = 2 } } } }" % base)
    assert r['sources']['weapons'] == 'me_db_api.Weapons.ByCLSID'
    assert r['weapons'] == {'X': {'name': 'Two', 'weight': 2}}
    # une source qui lève une erreur est sautée
    r = collect_of(lua, "{ %s, db = setmetatable({}, { __index = function() error('no') end }), "
                        "Weapons = { ByCLSID = { X = { name = 'Two' } } } }" % base)
    assert r['sources']['weapons'] == 'me_db_api.Weapons.ByCLSID'
    # une source qui ne connaît aucun des CLSID ne répond pas : la suivante
    r = collect_of(lua, "{ %s, db = { Weapons = { ByCLSID = { Y = { name = 'Why' } } } }, "
                        "Weapons = { ByCLSID = { X = { name = 'Two' } } } }" % base)
    assert r['sources']['weapons'] == 'me_db_api.Weapons.ByCLSID' and r['weapons'] == {'X': {'name': 'Two'}}
    # 3e source : les globales, seulement si l'on donne les globales
    env = "{ db = { Weapons = { ByCLSID = { X = { displayName = 'Three' } } } } }"
    r = collect_of(lua, '{ %s }' % base, env)
    assert r['sources']['weapons'] == 'db.Weapons.ByCLSID' and r['weapons'] == {'X': {'name': 'Three'}}
    r = collect_of(lua, '{ %s }' % base)
    assert r['sources']['weapons'] == 'none' and r['weapons'] == {}


def test_version_sources(lua):
    base = '{ plane_by_type = {} }'
    assert 'dcs_version' not in collect_of(lua, base)
    assert collect_of(lua, base, "{ __DCS_VERSION__ = '1.2.3' }")['dcs_version'] == '1.2.3'
    assert collect_of(lua, base, "{ DCS = { getProductVersion = function() return '4.5.6' end } }")['dcs_version'] == '4.5.6'
    assert collect_of(lua, base, "{ DCS = { getProductVersion = function() error('x') end }, version = 7 }"
                      )['dcs_version'] == '7'


def test_environment_lists_what_the_sources_look_at(lua):
    e = json.loads(run(lua, 'return M.to_json(M.environment(_G))').decode('utf-8'))
    assert e['format'] == 'mission-tools-releve-env/1'
    assert e['me_db_api_type'] == 'table'
    assert e['me_db_api'] == {'category_by_weapon_CLSID': 'table', 'db': 'table', 'helicopter_by_type': 'table',
                              'plane_by_type': 'table', 'weapon_category_names': 'table'}
    assert e['globals'] == {'__DCS_VERSION__': {'type': 'string', 'value': VERSION}}
    assert e['version_sources'] == {'__DCS_VERSION__': {'type': 'string', 'value': VERSION}}
    ws = e['weapon_sources']['me_db_api.db.Weapons.ByCLSID']
    assert ws['type'] == 'table' and ws['n'] == 4 and ws['sample_key'] == '{FAKE-BOMB-250}'
    assert ws['sample_fields'] == {'displayName': 'string', 'Weight': 'number'}
    assert 'me_db_api.Weapons.ByCLSID' not in e['weapon_sources']      # absente : rien à dire
    empty = json.loads(run(lua, 'return M.to_json(M.environment(nil))').decode('utf-8'))
    assert empty['me_db_api'] == {} and empty['me_db_api_type'] == 'nil'


def test_run_gives_three_parts_json_json_summary(lua):
    sep = run(lua, 'return M.SEP')
    out = run(lua, 'return M.run()')
    parts = out.split(sep)
    assert len(parts) == 3
    assert json.loads(parts[0].decode('utf-8'))['format'] == 'mission-tools-releve/1'
    assert json.loads(parts[1].decode('utf-8'))['format'] == 'mission-tools-releve-env/1'
    assert parts[2].decode('utf-8') == ('types=7 planes=5 helicopters=2 human_cockpit=2 panel_radio=2 pylons=3 '
                                        'clsids=4 weapons=3 errors=2 weapons_source=me_db_api.db.Weapons.ByCLSID '
                                        'dcs_version=' + VERSION + ' categories=1 editor_categories=3')
    # le séparateur ne peut pas se trouver dans du JSON : il porte des retours à la ligne, que le JSON écrit échappés
    assert b'\n' not in parts[0] and b'\n' not in parts[1]


# ---- l'addendum : même octets sous les deux interpréteurs, budget, armes, clés, lectures sous pcall
def build(name):
    rt = RUNTIMES[name].LuaRuntime(encoding=None)
    rt.execute(b'M = (function()\n' + MODULE.read_bytes() + b'\nend)()')
    rt.execute(FIXTURE.read_bytes())
    return rt


def test_same_bytes_under_both_interpreters():
    """pairs ne parcourt pas les tables dans le même ordre sous Lua 5.1 et LuaJIT : les octets sont les mêmes."""
    extra = ("me_db_api.plane_by_type.Z = { panelRadio = { [1] = 'n', ['1'] = 's', [true] = 'b', ['true'] = 'sb', "
             "[0.1 + 0.2] = 'a', [0.3] = 'c', [1/0] = 'i', z = 1, y = 2, x = 3 } }\n")
    out = {}
    for name in RUNTIMES:
        rt = build(name)
        rt.execute(extra.encode())
        out[name] = (rt.execute(b'return M.to_json(M.collect(me_db_api, _G))'),
                     rt.execute(b'return M.to_json(M.environment(_G))'),
                     rt.execute(b'return M.run()'))
    assert out['lua51'] == out['luajit21']
    assert b'"1":"s"' in out['lua51'][0] and b'"true":"sb"' in out['lua51'][0]


def test_copy_budget_is_per_field(lua):
    prog = ("local s = {}; for i = 1, 1000 do s[i] = i end\n"
            "local big = {}; for i = 1, 200 do big[i] = s end\n"          # 200 x 1001 nodes : trop
            "local mid = {}; for i = 1, 90 do mid[i] = s end\n"           # 90 x 1001 : passe
            "return { plane_by_type = { P = { panelRadio = big, Pylons = mid, EmptyWeight = 5 } } }")
    r = json.loads(run(lua, 'return M.to_json(M.collect((function()\n%s\nend)(), nil))' % prog).decode('utf-8'))
    p = r['aircraft']['P']
    flat = json.dumps(p['panel_radio'])
    assert '"<trop>"' in flat and len(flat) < 2_000_000
    assert 'P : panelRadio : copy budget exceeded' in r['errors']
    assert not any('Pylons' in e for e in r['errors'])
    assert len(p['pylons']) == 90 and p['pylons'][0] == list(range(1, 1001))      # recopié à chaque endroit
    assert p['masses'] == {'EmptyWeight': 5}


def test_weapon_source_with_the_most_named_clsid(lua):
    base = "plane_by_type = { P = { Pylons = { { Launchers = { { CLSID = 'X' }, { CLSID = 'Y' } } } } } }"
    # la première source ne donne que des masses, la deuxième nomme : la deuxième l'emporte
    r = collect_of(lua, "{ %s, db = { Weapons = { ByCLSID = { X = { Weight = 1 } } } }, "
                        "Weapons = { ByCLSID = { X = { name = 'Two' } } } }" % base)
    assert r['sources']['weapons'] == 'me_db_api.Weapons.ByCLSID' and r['weapons'] == {'X': {'name': 'Two'}}
    # la troisième en nomme deux, la première un : la troisième
    env = "{ db = { Weapons = { ByCLSID = { X = { name = 'a' }, Y = { name = 'b' } } } } }"
    r = collect_of(lua, "{ %s, db = { Weapons = { ByCLSID = { X = { name = 'one' } } } } }" % base, env)
    assert r['sources']['weapons'] == 'db.Weapons.ByCLSID' and sorted(r['weapons']) == ['X', 'Y']
    # égalité : la première dans l'ordre
    r = collect_of(lua, "{ %s, db = { Weapons = { ByCLSID = { X = { name = 'one' } } } }, "
                        "Weapons = { ByCLSID = { Y = { name = 'two' } } } }" % base)
    assert r['sources']['weapons'] == 'me_db_api.db.Weapons.ByCLSID'
    # un seul poids, aucun nom : la première source qui répond
    r = collect_of(lua, "{ %s, Weapons = { ByCLSID = { X = { Weight = 1 } } } }" % base)
    assert r['sources']['weapons'] == 'me_db_api.Weapons.ByCLSID' and r['weapons'] == {'X': {'weight': 1}}


def test_environment_counts_named_per_source(lua):
    api = ("{ db = { Weapons = { ByCLSID = { X = { name = 'a' }, Y = { Weight = 2 }, Z = { name = 'c' } } } } }")
    out = run(lua, 'return M.to_json(M.environment({ me_db_api = %s }, { "X", "Y" }))' % api)
    assert json.loads(out.decode('utf-8'))['weapon_sources']['me_db_api.db.Weapons.ByCLSID']['named'] == 1
    out = run(lua, 'return M.to_json(M.environment({ me_db_api = %s }))' % api)
    assert json.loads(out.decode('utf-8'))['weapon_sources']['me_db_api.db.Weapons.ByCLSID']['named'] == 2
    # M.run : les CLSID cherchés sont ceux du relevé (4 dans le faux), 3 nommés
    parts = run(lua, 'return M.run()').split(run(lua, 'return M.SEP'))
    env = json.loads(parts[1].decode('utf-8'))
    assert env['weapon_sources']['me_db_api.db.Weapons.ByCLSID']['named'] == 3
    assert b'clsids=4 weapons=3' in parts[2]


def test_environment_aircraft_fields(lua):
    e = json.loads(run(lua, 'return M.to_json(M.environment(_G))').decode('utf-8'))
    assert sorted(e['aircraft_fields']) == ['FakeHeli-A', 'FakePlane-A']        # le premier de chaque, ordre des octets
    assert e['aircraft_fields']['FakePlane-A']['panelRadio'] == 'table'
    assert e['aircraft_fields']['FakeHeli-A']['Pylons'] == 'table'
    api = ("{ plane_by_type = { ['F-16C_50'] = { Pylons = {}, other = 1 }, ['A-1'] = { x = 1 }, B = { y = 2 } }, "
           "helicopter_by_type = { ['Mi-24P'] = { panelRadio = {} }, ['UH-1H'] = { z = 'x' }, ['Ka-50'] = {} } }")
    e = json.loads(run(lua, 'return M.to_json(M.environment({ me_db_api = %s }))' % api).decode('utf-8'))
    assert e['aircraft_fields'] == {'A-1': {'x': 'number'}, 'F-16C_50': {'Pylons': 'table', 'other': 'number'},
                                    'Ka-50': {}, 'Mi-24P': {'panelRadio': 'table'}, 'UH-1H': {'z': 'string'}}


def test_json_keys_inf_and_collisions(lua):
    assert to_json_bytes(lua, '{ [1/0] = 1, [-1/0] = 2 }') == b'{"-inf":2,"inf":1}'
    # une entrée par clé texte : la clé texte, sinon le nombre, sinon le booléen
    assert to_json_bytes(lua, "{ [1] = 1, ['1'] = 2, [true] = 3, ['true'] = 4, x = 5 }") == \
        b'{"1":2,"true":4,"x":5}'
    assert to_json_bytes(lua, '{ [1] = 1, [true] = 3 }') == b'{"1":1,"true":3}'
    assert to_json_bytes(lua, '{ [0.1 + 0.2] = "a", [0.3] = "b" }') == b'{"0.3":"b"}'
    assert to_json_bytes(lua, "{ [true] = 3, ['true'] = 4 }") == b'{"true":4}'


@pytest.mark.parametrize('order', ['asc', 'desc'])
def test_copy_collisions_do_not_depend_on_insertion_order(lua, order):
    steps = ["t[1] = 'n'", "t['1'] = 's'", "t[true] = 'b'", "t['true'] = 'sb'", "t[0.1 + 0.2] = 'a'", "t[0.3] = 'c'"]
    if order == 'desc':
        steps.reverse()
    prog = "local t = {}; %s; return { plane_by_type = { P = { panelRadio = t } } }" % '; '.join(steps)
    r = json.loads(run(lua, 'return M.to_json(M.collect((function() %s end)(), nil))' % prog).decode('utf-8'))
    assert r['aircraft']['P']['panel_radio'] == {'1': 's', 'true': 'sb', '0.3': 'c'}


def test_reads_of_the_tables_are_under_pcall(lua):
    api = ("setmetatable({ helicopter_by_type = { H = { EmptyWeight = 1 } } }, "
           "{ __index = function(_, k) if k == 'plane_by_type' then error('nope') end end })")
    r = collect_of(lua, api)
    assert r['aircraft'] == {'H': {'category': 'helicopter', 'masses': {'EmptyWeight': 1}}}
    assert len(r['errors']) == 1 and re.fullmatch(r'\(api\) : plane_by_type : .*nope', r['errors'][0])
    bad_env = "setmetatable({}, { __index = function() error('bad') end })"
    e = json.loads(run(lua, 'return M.to_json(M.environment(%s))' % bad_env).decode('utf-8'))
    assert e['me_db_api'] == {} and len(e['errors']) == 1 and e['errors'][0].startswith('me_db_api : ')
    out = run(lua, 'return M.run(nil, %s)' % bad_env)             # ne lève pas
    assert out.split(run(lua, 'return M.SEP'))[0].startswith(b'{"aircraft":{}')


# ------------------------------------------------------------------------------------------------ le crochet
class Game:
    """DCS simulé pour le crochet : un état hôte (le crochet) et un état gui (où net.dostring_in exécute le code)."""

    def __init__(self, tmp_path, module_src=b'__DEFAULT__', patch_dirs=True, chunk=None, out_exists=True,
                 has_log=True, version=None):
        if module_src == b'__DEFAULT__':
            module_src = MODULE.read_bytes()
        self.out_dir = tmp_path / 'out'
        if out_exists:
            self.out_dir.mkdir()
        self.module_path = tmp_path / 'mod' / 'releve_dcs.lua'
        self.module_path.parent.mkdir()
        if module_src is not None:
            self.module_path.write_bytes(module_src)
        self.answer = True           # False : gui répond une chaîne vide ; 'raise' : net.dostring_in lève une erreur
        self.calls = 0
        self.slices = 0
        self.tamper = None           # tamper(code, résultat) -> résultat, pour les appels de tranche et le gros appel
        self.game_log = []           # ce que reçoit log.write
        self.printed = []            # ce que reçoit print
        self.gui = lupa.lua51.LuaRuntime(encoding=None)
        self.host = lupa.lua51.LuaRuntime(encoding=None)
        host = self.host
        host.execute(b'__t = 0; __cb = nil\n'
                     b'lfs = { writedir = function() return "/nonexistent/" end }\n'
                     b'DCS = { getRealTime = function() return __t end, setUserCallbacks = function(c) __cb = c end }')
        g = host.globals()
        g.net = host.table_from({b'dostring_in': self._dostring_in})
        g.print = lambda *a: self.printed.append(b' '.join(a).decode('utf-8'))
        if has_log:
            g[b'__logw'] = lambda name, level, line: self.game_log.append((name, level, line.decode('utf-8')))
            host.execute(b'log = { INFO = 1, write = function(a, b, c) __logw(a, b, c) end }')
        if version is not None:
            host.execute(('__DCS_VERSION__ = %r' % version).encode())
        hook = HOOK.read_text('utf-8')
        if patch_dirs:                                   # les deux lignes que l'on change à la main, et elles seules
            hook, n1 = re.subn(r'^local OUT_DIR = .*$', "local OUT_DIR = '%s/'" % self.out_dir, hook, flags=re.M)
            hook, n2 = re.subn(r'^local MODULE_PATH = .*$', "local MODULE_PATH = '%s'" % self.module_path, hook,
                               flags=re.M)
            assert (n1, n2) == (1, 1)
        if chunk:
            hook, n = re.subn(r'^local CHUNK = \d+', 'local CHUNK = %d' % chunk, hook, flags=re.M)
            assert n == 1
        host.execute(hook.encode('utf-8'))
        assert host.eval(b'type(__cb)') == b'table'

    def _dostring_in(self, state, code):
        self.calls += 1
        assert state == b'gui'
        if self.answer == 'raise':
            raise RuntimeError('gui is not there')
        if not self.answer:
            return b''
        is_slice = code.startswith(b'return __mt_releve:sub(')
        self.slices += is_slice
        try:
            r = self.gui.execute(code)
        except Exception as e:                           # une erreur de compilation : le texte de l'erreur
            return str(e).encode('utf-8')
        if self.tamper:
            r = self.tamper(code, r)
        return r if r is not None else b''

    def fill(self):
        self.gui.execute(FIXTURE.read_bytes())

    def frame(self, t):
        self.host.execute(('__t = %r' % t).encode())
        self.host.execute(b'__cb.onSimulationFrame()')

    def export(self, t=1):
        """Gui rempli : deux rappels de suite avec la même réponse."""
        self.fill()
        self.frame(t)
        self.frame(t + 2)

    def files(self):
        return {p.name: p.read_bytes() for p in sorted(self.out_dir.iterdir())}

    def log(self):
        f = self.out_dir / 'releve_dcs.log'
        return f.read_text('utf-8') if f.exists() else ''

    def mt_releve(self):
        return self.gui.globals()[b'__mt_releve']


def direct_run():
    rt = lupa.lua51.LuaRuntime(encoding=None)
    rt.execute(b'M = (function()\n' + MODULE.read_bytes() + b'\nend)()')
    rt.execute(FIXTURE.read_bytes())
    return rt.execute(b'return M.run(me_db_api, _G)').split(rt.execute(b'return M.SEP'))


def test_hook_default_lines_are_the_two_to_change_by_hand():
    text = HOOK.read_text('utf-8')
    head = text.split('\n')[:12]
    assert "local OUT_DIR = lfs.writedir() .. 'Logs\\\\'" in head
    assert "local MODULE_PATH = lfs.writedir() .. 'Scripts\\\\MissionToolsReleve\\\\releve_dcs.lua'" in head
    assert len(re.findall(r'^local OUT_DIR = ', text, flags=re.M)) == 1
    assert len(re.findall(r'^local MODULE_PATH = ', text, flags=re.M)) == 1


def test_hook_loads_with_its_default_lines(tmp_path):
    g = Game(tmp_path, patch_dirs=False)
    g.frame(0)
    g.frame(2)
    assert g.calls == 2 and g.files() == {}              # le journal par défaut n'existe pas ici : repli vers log.write
    assert any('hook loaded' in line for _, _, line in g.game_log)


def test_hook_writes_its_loading_line_and_no_json(tmp_path):
    g = Game(tmp_path, version='9.8.7')
    assert list(g.files()) == ['releve_dcs.log'] and g.calls == 0
    line = g.log().strip()
    assert re.fullmatch(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d hook loaded: OUT_DIR=%s/ MODULE_PATH=%s '
                        r'__DCS_VERSION__=9\.8\.7' % (re.escape(str(g.out_dir)), re.escape(str(g.module_path))), line)
    (tmp_path / 'b').mkdir()
    g2 = Game(tmp_path / 'b')
    assert '__DCS_VERSION__=nil' in g2.log()


def test_hook_waits_and_logs_each_change_of_answer_once(tmp_path):
    g = Game(tmp_path)
    g.answer = False
    g.frame(0)
    g.frame(0.5)                                         # moins d'une seconde : pas de nouvel essai
    assert g.calls == 1
    g.frame(2)
    g.frame(4)                                           # la même réponse : pas de nouvelle ligne
    g.answer = 'raise'
    g.frame(6)
    g.frame(8)
    g.answer = True
    g.frame(10)                                          # me_db_api n'existe pas dans gui
    g.gui.execute(b'me_db_api = { plane_by_type = {}, helicopter_by_type = {} }')
    g.frame(12)
    g.gui.execute(b'me_db_api.plane_by_type.A = {}')     # avions remplis, hélicoptères vides : pas prêt
    g.frame(14)
    answers = [ln for ln in g.log().splitlines() if 'gui answered' in ln]
    assert len(answers) == 5
    assert '(empty)' in answers[0] and 'error: ' in answers[1] and 'gui is not there' in answers[1]
    assert 'me_db_api=nil' in answers[2] and 'planes=0 helicopters=0' in answers[3]
    assert 'planes=1 helicopters=0' in answers[4] and all('(not ready)' in a for a in answers)
    assert sorted(g.files()) == ['releve_dcs.log'] and 'running the module' not in g.log()
    assert g.calls == 8


def test_hook_exports_once_after_the_same_answer_twice(tmp_path):
    g = Game(tmp_path)
    g.fill()
    g.frame(0)                                           # première réponse prête : on attend la même
    assert sorted(g.files()) == ['releve_dcs.log']
    assert 'planes=5 helicopters=2 (tables filled; waiting for the same answer once more)' in g.log()
    g.gui.execute(b'me_db_api.plane_by_type.Extra = { }')   # les comptes changent : la seconde réponse diffère
    g.frame(2)
    assert sorted(g.files()) == ['releve_dcs.log']
    g.frame(4)                                           # même réponse que la précédente : export
    files = g.files()
    assert sorted(files) == ['releve_dcs.json', 'releve_dcs.log', 'releve_env.json']
    log = g.log()
    assert 'ready: planes=6 helicopters=2' in log and 'running the module (' in log
    assert log.index('ready: ') < log.index('running the module')
    j = json.loads(files['releve_dcs.json'].decode('utf-8'))
    assert 'Extra' in j['aircraft'] and j['format'] == 'mission-tools-releve/1'
    assert g.mt_releve() is None
    # puis plus rien : ni appel à gui, ni fichier touché
    calls = g.calls
    stamp = {p.name: p.stat().st_mtime_ns for p in g.out_dir.iterdir()}
    for t in (6, 8, 20, 100):
        g.frame(t)
    assert g.calls == calls and g.files() == files
    assert {p.name: p.stat().st_mtime_ns for p in g.out_dir.iterdir()} == stamp
    assert sorted(p.name for p in tmp_path.iterdir()) == ['mod', 'out']       # rien écrit ailleurs


def test_hook_content_is_what_the_module_gives_and_the_log_has_the_counts(tmp_path):
    g = Game(tmp_path)
    g.export()
    files = g.files()
    expected = direct_run()
    assert files['releve_dcs.json'] == expected[0]
    assert files['releve_env.json'] == expected[1]
    log = g.log()
    lines = log.splitlines()
    assert all(re.match(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ', ln) for ln in lines)
    assert str(g.module_path) in log
    assert '%s/releve_dcs.json (%d bytes' % (g.out_dir, len(expected[0])) in log
    assert '%s/releve_env.json (%d bytes' % (g.out_dir, len(expected[1])) in log
    assert expected[2].decode('utf-8') in log            # types=7 ... clsids=4 weapons=3 errors=2 ...
    assert g.mt_releve() is None


def test_hook_reads_the_result_in_slices(tmp_path):
    g = Game(tmp_path, chunk=100)
    g.export()
    expected = direct_run()
    total = len(expected[0]) + len(expected[1]) + len(expected[2]) + 2 * len(b'\n##mission-tools-releve-sep##\n')
    assert g.slices == -(-total // 100) > 10
    assert g.files()['releve_dcs.json'] == expected[0] and g.files()['releve_env.json'] == expected[1]
    assert g.mt_releve() is None


def cut_slice(code, r):
    return r[:-1] if code.startswith(b'return __mt_releve:sub(') and code.endswith(b', 200)') else r


def announce(delta):
    def tamper(code, r):
        if isinstance(r, bytes) and r.startswith(b'OK '):
            return b'OK %d' % (int(r[3:]) + delta)
        return r
    return tamper


@pytest.mark.parametrize('tamper, expected_in_log', [
    (cut_slice, 'slice at byte 101 has 99 bytes, expected 100'),
    (announce(+5), 'has '),                              # annonce trop longue : la dernière tranche est trop courte
    (announce(-5), 'gui holds '),                        # annonce trop courte : gui en détient plus
    (lambda code, r: (_ for _ in ()).throw(RuntimeError('boom')) if code.startswith(b'return __mt_releve:sub(')
     else r, 'slice at byte 1 failed'),
])
def test_hook_writes_no_json_when_the_transfer_breaks(tmp_path, tamper, expected_in_log):
    g = Game(tmp_path, chunk=100)
    g.tamper = tamper
    g.export()
    assert sorted(g.files()) == ['releve_dcs.log']
    log = g.log()
    assert expected_in_log in log and 'nothing written' in log
    assert g.mt_releve() is None
    calls = g.calls
    g.frame(10)
    g.frame(12)
    assert g.calls == calls                              # définitif jusqu'à la fermeture du jeu


@pytest.mark.parametrize('module_src, expected_in_log', [
    (b'local M = {}\nfunction M.run() error("boom") end\nreturn M', 'boom'),
    (b'this is not lua', 'the module failed in gui'),
    (b'return 42', 'the module failed in gui'),
    (None, 'module not found'),
])
def test_hook_logs_a_module_error_and_does_not_raise(tmp_path, module_src, expected_in_log):
    g = Game(tmp_path, module_src)
    g.export()                                           # aucune exception ne remonte
    files = g.files()
    assert list(files) == ['releve_dcs.log']
    assert expected_in_log in g.log()
    assert g.mt_releve() is None
    calls = g.calls
    g.frame(10)
    g.frame(12)
    assert g.calls == calls and g.files() == files       # un échec est définitif jusqu'à la fermeture du jeu


def test_hook_falls_back_to_the_game_log_when_its_journal_fails(tmp_path):
    g = Game(tmp_path, out_exists=False)
    g.export()
    assert not g.out_dir.exists()
    names = {n for n, _, _ in g.game_log}
    assert names == {b'MissionToolsReleve'} and {lv for _, lv, _ in g.game_log} == {1}
    text = '\n'.join(line for _, _, line in g.game_log)
    for part in ('hook loaded', 'gui answered', 'ready: ', 'running the module', 'releve_dcs.json', 'FAILED'):
        assert part in text, part
    assert g.printed == []


def test_hook_falls_back_to_print_without_a_game_log(tmp_path):
    g = Game(tmp_path, out_exists=False, has_log=False)
    g.frame(0)
    assert any('hook loaded' in line for line in g.printed) and g.game_log == []


def test_hook_survives_a_failing_clock(tmp_path):
    g = Game(tmp_path)
    g.host.execute(b'DCS.getRealTime = function() error("no clock") end')
    g.host.execute(b'__cb.onSimulationFrame()')          # ne lève pas ; l'erreur est journalisée
    assert 'no clock' in g.log()
    g.host.execute(b'__cb.onSimulationFrame()')


# ------------------------------------------------------------------------------------------------ le lecteur
def read_cli(*args):
    p = subprocess.run([sys.executable, '-I', str(READER), *map(str, args)], capture_output=True, text=True,
                       encoding='utf-8')
    return p.returncode, p.stdout, p.stderr


@pytest.fixture
def releve_file(tmp_path):
    rt = lupa.lua51.LuaRuntime(encoding=None)
    rt.execute(b'M = (function()\n' + MODULE.read_bytes() + b'\nend)()')
    rt.execute(FIXTURE.read_bytes())
    path = tmp_path / 'releve_dcs.json'
    path.write_bytes(rt.execute(b'return M.to_json(M.collect(me_db_api, _G))'))
    return path


def test_reader_counts(releve_file):
    code, out, err = read_cli(releve_file)
    assert code == 0 and err == ''
    assert out.splitlines() == [
        'dcs_version: ' + VERSION,
        'planes: 5',
        'helicopters: 2',
        'human_cockpit true: 2',
        'with panel_radio: 2',
        'with pylons: 3',
        'named weapons: 3',
        'weapons source: me_db_api.db.Weapons.ByCLSID',
        'errors: 2',
        'weapons with category: 1',
        'weapons with editor category: 3',
        'weapon categories source: me_db_api.db.Weapons.ByCLSID',
        'editor categories source: me_db_api.category_by_weapon_CLSID',
    ]


def test_reader_on_an_empty_releve(tmp_path):
    rt = lupa.lua51.LuaRuntime(encoding=None)
    rt.execute(b'M = (function()\n' + MODULE.read_bytes() + b'\nend)()')
    path = tmp_path / 'empty.json'
    path.write_bytes(rt.execute(b'return M.to_json(M.collect({}))'))
    code, out, _ = read_cli(path)
    assert code == 0
    assert out.splitlines() == ['dcs_version: (absent)', 'planes: 0', 'helicopters: 0', 'human_cockpit true: 0',
                                'with panel_radio: 0', 'with pylons: 0', 'named weapons: 0', 'weapons source: none',
                                'errors: 0', 'weapons with category: 0', 'weapons with editor category: 0',
                                'weapon categories source: none', 'editor categories source: none']


@pytest.mark.parametrize('fmt', ['mission-tools-releve/2', 'other', None, 1])
def test_reader_refuses_a_wrong_format(releve_file, fmt):
    data = json.loads(releve_file.read_text('utf-8'))
    if fmt is None:
        del data['format']
    else:
        data['format'] = fmt
    releve_file.write_text(json.dumps(data), encoding='utf-8')
    code, out, _ = read_cli(releve_file)
    assert code == 1
    assert len(out.splitlines()) == 1 and out.startswith('[ERREUR] ')


def test_reader_refuses_what_it_cannot_read(tmp_path):
    bad = tmp_path / 'bad.json'
    bad.write_text('{not json', encoding='utf-8')
    latin = tmp_path / 'latin.json'
    latin.write_bytes(b'{"format":"\xe9"}')
    lst = tmp_path / 'list.json'
    lst.write_text('[]', encoding='utf-8')
    for args in ([bad], [latin], [lst], [tmp_path / 'absent.json'], []):
        code, out, _ = read_cli(*args)
        assert code == 1 and len(out.splitlines()) == 1 and out.startswith('[ERREUR] '), args


# ------------------------------------------------------------------------------------------------ les catégories
def test_weapon_categories_field_by_field(lua):
    r = releve(lua)
    assert r['weapon_categories'] == {
        # the four fields; the editor's value is a number
        '{FAKE-ROCKET-POD}': {'category': 4, 'attribute': [4, 7, 32, 2], 'ws_type': {'level1': 4, 'level2': 7},
                              'editor': 4},
        # no category: attribute and editor (a text) only
        '{FAKE-TANK}': {'attribute': [1, 3, 43], 'editor': 'Fuel tanks'},
        # only in the editor's table (in no weapon source), the function inside the value is dropped
        '{FAKE-UNKNOWN}': {'editor': {'name': 'Fake group'}},
    }
    # {FAKE-BOMB-250}: on a station, nothing to say: absent; {FAKE-OFF-PYLON}: not on a station: absent
    assert '{FAKE-BOMB-250}' not in r['weapon_categories'] and '{FAKE-OFF-PYLON}' not in r['weapon_categories']
    assert r['sources']['weapon_categories'] == r['sources']['weapons'] == 'me_db_api.db.Weapons.ByCLSID'
    assert r['sources']['editor_categories'] == 'me_db_api.category_by_weapon_CLSID'
    # weapons itself gains nothing
    assert sorted(r['weapons']) == ['{FAKE-BOMB-250}', '{FAKE-ROCKET-POD}', '{FAKE-TANK}']


def test_category_as_a_text_stays_a_text(lua):
    base = "plane_by_type = { P = { Pylons = { { Launchers = { { CLSID = 'X' } } } } } }"
    r = collect_of(lua, "{ %s, db = { Weapons = { ByCLSID = { X = { name = 'x', category = '4' } } } } }" % base)
    assert r['weapon_categories'] == {'X': {'category': '4'}}
    assert r['sources']['weapon_categories'] == 'me_db_api.db.Weapons.ByCLSID'
    assert r['sources']['editor_categories'] == 'none'


def test_category_source_states(lua):
    base = "plane_by_type = { P = { Pylons = { { Launchers = { { CLSID = 'X' } } } } } }"
    # a weapon with a name only: no category entry, both sources none
    r = collect_of(lua, "{ %s, db = { Weapons = { ByCLSID = { X = { name = 'x' } } } } }" % base)
    assert r['weapon_categories'] == {}
    assert r['sources'] == {'weapons': 'me_db_api.db.Weapons.ByCLSID', 'weapon_categories': 'none',
                            'editor_categories': 'none'}
    # an editor value alone: the weapon categories source stays none
    r = collect_of(lua, "{ %s, category_by_weapon_CLSID = { X = 3 } }" % base)
    assert r['weapon_categories'] == {'X': {'editor': 3}}
    assert r['sources'] == {'weapons': 'none', 'weapon_categories': 'none',
                            'editor_categories': 'me_db_api.category_by_weapon_CLSID'}
    # the fields are read in the source kept for weapons, not in another one
    r = collect_of(lua, "{ %s, db = { Weapons = { ByCLSID = { X = { name = 'one' } } } }, "
                        "Weapons = { ByCLSID = { X = { name = 'two', category = 7 } } } }" % base)
    assert r['sources']['weapons'] == 'me_db_api.db.Weapons.ByCLSID' and r['weapon_categories'] == {}


def test_a_failing_category_read_goes_to_errors_and_the_entry_keeps_what_was_read(lua):
    base = "plane_by_type = { P = { Pylons = { { Launchers = { { CLSID = 'X' }, { CLSID = 'Y' } } } } } }"
    weapons = ("{ X = setmetatable({ name = 'x', category = 5 }, { __index = function(_, k) "
               "if k == 'attribute' then error('fake failure on ' .. k) end end }), Y = { name = 'y' } }")
    r = collect_of(lua, "{ %s, db = { Weapons = { ByCLSID = %s } }, category_by_weapon_CLSID = { X = 1 } }"
                   % (base, weapons))
    assert r['weapon_categories'] == {'X': {'category': 5, 'editor': 1}}
    assert len(r['errors']) == 1
    assert re.fullmatch(r'X : weapon_categories : .*fake failure on attribute', r['errors'][0])
    # an error on the editor's table: the weapon fields stay
    r = collect_of(lua, "{ %s, db = { Weapons = { ByCLSID = { X = { name = 'x', category = 5 } } } }, "
                        "category_by_weapon_CLSID = setmetatable({}, { __index = function() error('boom') end }) }"
                   % base)
    assert r['weapon_categories'] == {'X': {'category': 5}}
    assert [e.split(' : ')[:2] for e in r['errors']] == [['X', 'weapon_categories'], ['Y', 'weapon_categories']]


def test_environment_categories_editor_table_and_names(lua):
    e = json.loads(run(lua, 'return M.to_json(select(1, M.environment(_G, (select(2, M.collect(me_db_api, _G))))))')
                   .decode('utf-8'))
    c = e['categories']
    assert c['editor_table'] == {
        'type': 'table', 'n': 4, 'value_types': {'number': 2, 'string': 1, 'table': 1},
        # the first five CLSID of the sorted list that are in the table; the function is dropped
        'samples': {'{FAKE-ROCKET-POD}': 4, '{FAKE-TANK}': 'Fuel tanks', '{FAKE-UNKNOWN}': {'name': 'Fake group'}}}
    # category_by_weapon_CLSID is left out of the names; weapon_category_names matches 'categor'
    assert c['names'] == {'me_db_api.weapon_category_names': {'type': 'table', 'n': 1, 'copy': {'4': 'Rockets'}}}
    assert e['errors'] == {}


def test_environment_categories_names_cases(lua):
    code = ("_G.Categories = 'x'; _G.my_CATEGORY_list = { 1, 2 }; _G.other = 1\n"
            "local big = {}; for i = 1, 65 do big['k' .. i] = i end\n"
            "local api = { category_by_weapon_CLSID = { a = 1 }, WeaponCategor = big, unrelated = {}, "
            "plane_by_type = {}, helicopter_by_type = {} }\n"
            "_G.me_db_api = api\n"
            "return M.to_json(M.environment(_G, { 'zzz' }))")
    c = json.loads(run(lua, code).decode('utf-8'))['categories']
    assert c['names']['_G.Categories'] == {'type': 'string'}
    assert c['names']['_G.my_CATEGORY_list'] == {'type': 'table', 'n': 2, 'copy': [1, 2]}
    assert c['names']['me_db_api.WeaponCategor'] == {'type': 'table', 'n': 65}      # 65 entries: no copy
    assert not any(k.endswith('category_by_weapon_CLSID') or k.endswith('other') or k.endswith('unrelated')
                   for k in c['names'])
    assert c['editor_table'] == {'type': 'table', 'n': 1, 'value_types': {'number': 1}, 'samples': {}}


def test_environment_categories_without_the_table(lua):
    c = json.loads(run(lua, 'return M.to_json(M.environment({ me_db_api = {} }))').decode('utf-8'))['categories']
    assert c == {'editor_table': {'type': 'nil'}, 'names': {}}
    c = json.loads(run(lua, "return M.to_json(M.environment({ me_db_api = { category_by_weapon_CLSID = 'x' } }))")
                   .decode('utf-8'))['categories']
    assert c['editor_table'] == {'type': 'string'}
    c = json.loads(run(lua, 'return M.to_json(M.environment(nil))').decode('utf-8'))['categories']
    assert c == {'editor_table': {'type': 'nil'}, 'names': {}}


def test_environment_categories_error_goes_to_errors(lua):
    code = ("return M.to_json(M.environment({ me_db_api = setmetatable({ plane_by_type = {} }, { __index = function(_, k) "
            "if k == 'category_by_weapon_CLSID' then error('boom') end end }) }))")
    e = json.loads(run(lua, code).decode('utf-8'))
    assert e['categories']['editor_table'] == {'type': 'nil'}
    assert any(x.startswith('category_by_weapon_CLSID : ') and 'boom' in x for x in e['errors'])


def test_categories_same_bytes_under_both_interpreters():
    out = {}
    for name in RUNTIMES:
        rt = build(name)
        out[name] = rt.execute(b'return M.run()')
    assert out['lua51'] == out['luajit21']


# ------------------------------------------------------------------------------------------------ le lecteur
def test_reader_on_the_releve_of_the_base_format(tmp_path):
    """A releve without the new keys (the one of the 4th of December has none): the four new lines say 0, 0, (absent)."""
    old = tmp_path / 'old.json'
    old.write_text(json.dumps({'format': 'mission-tools-releve/1', 'aircraft': {}, 'weapons': {},
                               'sources': {'weapons': 'none'}, 'errors': {}}), encoding='utf-8')
    code, out, _ = read_cli(old)
    assert code == 0
    assert out.splitlines()[-4:] == ['weapons with category: 0', 'weapons with editor category: 0',
                                     'weapon categories source: (absent)', 'editor categories source: (absent)']


# ------------------------------------------------------------------------------------------------ la copie bornée
# Limits (nodes, levels): category 16/2, attribute 64/2, ws_type 64/2, editor 64/3; environment samples and names 2000/4.
CUT = 'weapon_categories : %s : %d values cut (at most %d nodes, %d levels)'


def bounded(rt, setup, n_clsids=1, field='editor', value='V'):
    """Collect of a me_db_api with `n_clsids` CLSID ('C1'...) whose `field` ('editor', 'category', 'attribute',
    'ws_type') holds the Lua value `value` (expression evaluated after `setup`). Returns (releve, seconds)."""
    import time
    holder = {'editor': 'editor[id] = %s', 'category': 'w.category = %s', 'attribute': 'w.attribute = %s',
              'ws_type': 'w.wsTypeOfWeapon = %s'}[field] % value
    code = ("%s\nlocal launchers, editor, weapons = {}, {}, {}\n"
            "for i = 1, %d do local id = 'C' .. i; launchers[i] = { CLSID = id }\n"
            "  local w = { name = 'w' .. i }; weapons[id] = w; %s end\n"
            "local api = { plane_by_type = { P = { Pylons = { { Launchers = launchers } } } },\n"
            "  db = { Weapons = { ByCLSID = weapons } }, category_by_weapon_CLSID = editor }\n"
            "return M.to_json((M.collect(api, {})))") % (setup, n_clsids, holder)
    t0 = time.time()
    out = run(rt, code)
    return json.loads(out.decode('utf-8')), time.time() - t0


def test_copy_small_scalars_omissions_and_cycle(lua):
    setup = ("V = { s = 'x', n = 1.5, b = true, f = function() end, t = { 7, 8 }, [true] = 'k' }\n"
             "V.self = V; V.t.back = V")
    r, _ = bounded(lua, setup)
    assert r['weapon_categories']['C1']['editor'] == {
        's': 'x', 'n': 1.5, 'b': True, 'true': 'k', 'self': '<cycle>', 't': {'1': 7, '2': 8, 'back': '<cycle>'}}
    assert not r['errors']            # a cycle is not a cut


def test_copy_small_levels(lua):
    # editor: 3 levels, the value itself being level 1: a table at level 4 becomes "<profond>"
    r, _ = bounded(lua, 'V = { a = { b = { c = { d = 1 } }, x = 1 } }')
    assert r['weapon_categories']['C1']['editor'] == {'a': {'b': {'c': '<profond>'}, 'x': 1}}
    assert r['errors'] == [CUT % ('editor', 1, 64, 3)]
    # exactly 3 levels: not cut
    r, _ = bounded(lua, 'V = { a = { b = { 1 } } }')
    assert r['weapon_categories']['C1']['editor'] == {'a': {'b': [1]}} and not r['errors']
    # category: 2 levels, 16 nodes
    r, _ = bounded(lua, 'V = { a = { b = { 1 } } }', field='category')
    assert r['weapon_categories']['C1']['category'] == {'a': {'b': '<profond>'}}
    assert r['errors'] == [CUT % ('category', 1, 16, 2)]


def test_copy_small_a_flat_table_over_the_budget_is_not_walked(lua):
    r, secs = bounded(lua, "V = {}; for i = 1, 100000 do V['k' .. i] = i end")
    assert r['weapon_categories']['C1']['editor'] == '<trop>'
    assert r['errors'] == [CUT % ('editor', 1, 64, 3)]
    assert secs < 1
    # inside a table: only the big one is replaced
    r, secs = bounded(lua, "local big = {}; for i = 1, 100000 do big[i] = i end; V = { small = 1, big = big }")
    assert r['weapon_categories']['C1']['editor'] == {'small': 1, 'big': '<trop>'}
    assert secs < 1


@pytest.mark.parametrize('field, limit', [('category', 16), ('attribute', 64), ('ws_type', 64), ('editor', 64)])
def test_copy_small_node_budget_by_field(lua, field, limit):
    # `limit` scalar keys: the keys fit the budget left after the table itself? limit keys > limit - 1: cut
    r, _ = bounded(lua, "V = {}; for i = 1, %d do V['k' .. i] = i end" % limit, field=field)
    assert r['weapon_categories']['C1'][field] == '<trop>'
    # limit - 1 keys: all kept
    r, _ = bounded(lua, "V = {}; for i = 1, %d do V['k' .. i] = i end" % (limit - 1), field=field)
    assert len(r['weapon_categories']['C1'][field]) == limit - 1 and not r['errors']


def test_copy_small_budget_spent_in_the_middle_of_a_table(lua):
    # the table holds 10 keys (fits), but the first child spends the budget: later values become "<trop>"
    setup = "V = { a = {1,2,3,4,5,6}, b = 1, c = 2, d = 3, e = 4, f = 5, g = 6, h = 7, i = 8, j = 9 }"
    r, _ = bounded(lua, setup, field='category')
    cat = r['weapon_categories']['C1']['category']
    assert list(cat.values()).count('<trop>') >= 1
    assert r['errors'] == [CUT % ('category', 1, 16, 2)]


def test_copy_small_a_value_shared_by_many_clsids(lua):
    # a big value (2551 nodes) shared by 300 CLSID: each is cut quickly, one line counts them
    setup = "V = {}; for i = 1, 50 do local t = {}; for j = 1, 50 do t['j' .. j] = j end; V['i' .. i] = t end"
    r, secs = bounded(lua, setup, n_clsids=300)
    assert len(r['weapon_categories']) == 300
    assert r['errors'] == [CUT % ('editor', 300, 64, 3)]
    assert secs < 5
    # a small shared value: copied in full for each CLSID, no line
    r, _ = bounded(lua, 'V = { 1, 2, { 3 } }', n_clsids=3, field='attribute')
    assert all(r['weapon_categories']['C%d' % i]['attribute'] == [1, 2, [3]] for i in (1, 2, 3))
    assert not r['errors']


def test_copy_small_cut_lines_come_after_clsid_errors_and_one_per_field(lua):
    code = ("local launchers = { { CLSID = 'X' }, { CLSID = 'Y' } }\n"
            "local big = {}; for i = 1, 100 do big[i] = i end\n"
            "local weapons = { X = setmetatable({ name = 'x', category = big, attribute = big }, "
            "{ __index = function(_, k) if k == 'wsTypeOfWeapon' then error('boom') end end }),\n"
            "                  Y = { name = 'y', category = big, attribute = { 1 } } }\n"
            "local api = { plane_by_type = { P = { Pylons = { { Launchers = launchers } } } },\n"
            "  db = { Weapons = { ByCLSID = weapons } }, category_by_weapon_CLSID = { X = big, Y = big } }\n"
            "return M.to_json((M.collect(api, {})))")
    r = json.loads(run(lua, code).decode('utf-8'))
    assert len(r['errors']) == 4
    assert r['errors'][0].startswith('X : weapon_categories : ')
    assert r['errors'][1:] == [CUT % ('category', 2, 16, 2), CUT % ('attribute', 1, 64, 2),
                               CUT % ('editor', 2, 64, 3)]
    assert r['weapon_categories']['Y']['category'] == '<trop>' and r['weapon_categories']['Y']['attribute'] == [1]


def test_environment_samples_and_names_are_bounded(lua):
    code = ("local big = {}; for i = 1, 100000 do big['k' .. i] = i end\n"
            "local mid = {}; for i = 1, 100 do mid['k' .. i] = { i } end\n"
            "local deep = { a = { b = { c = { d = { e = 1 } } } } }\n"
            "_G.me_db_api = { category_by_weapon_CLSID = { A = big, B = mid, C = deep }, plane_by_type = {}, "
            "helicopter_by_type = {} }\n"
            "_G.my_categories = { x = deep, y = 2 }\n"
            "local t0 = os and os.clock and os.clock() or 0\n"
            "return M.to_json(M.environment(_G, { 'A', 'B', 'C' }))")
    e = json.loads(run(lua, code).decode('utf-8'))['categories']
    s = e['editor_table']['samples']
    assert s['A'] == '<trop>'
    assert len(s['B']) == 100                                # 100 keys, 201 nodes: under 2000, copied in full
    assert s['C'] == {'a': {'b': {'c': {'d': '<profond>'}}}}  # 4 levels: the table at level 5 is cut
    assert e['names']['_G.my_categories']['copy'] == {'x': {'a': {'b': {'c': '<profond>'}}}, 'y': 2}


def test_bounded_copy_leaves_the_aircraft_copies_unchanged(lua):
    # `copy` keeps its budget per value (100000 nodes) and its depth (12): a 20000-key flat table stays whole there
    r = collect_of(lua, "{ plane_by_type = { P = { panelRadio = (function() local t = {}; "
                        "for i = 1, 20000 do t[i] = i end; return t end)() } } }")
    assert len(r['aircraft']['P']['panel_radio']) == 20000 and not r['errors']
