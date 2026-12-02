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
    assert set(r) == {'format', 'dcs_version', 'aircraft', 'weapons', 'sources', 'errors'}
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
    assert r['sources'] == {'weapons': 'me_db_api.db.Weapons.ByCLSID'}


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
    assert r == {'format': 'mission-tools-releve/1', 'aircraft': {}, 'weapons': {}, 'sources': {'weapons': 'none'},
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
    assert r['sources'] == {'weapons': 'me_db_api.Weapons.ByCLSID'}
    assert r['weapons'] == {'X': {'name': 'Two', 'weight': 2}}
    # une source qui lève une erreur est sautée
    r = collect_of(lua, "{ %s, db = setmetatable({}, { __index = function() error('no') end }), "
                        "Weapons = { ByCLSID = { X = { name = 'Two' } } } }" % base)
    assert r['sources'] == {'weapons': 'me_db_api.Weapons.ByCLSID'}
    # une source qui ne connaît aucun des CLSID ne répond pas : la suivante
    r = collect_of(lua, "{ %s, db = { Weapons = { ByCLSID = { Y = { name = 'Why' } } } }, "
                        "Weapons = { ByCLSID = { X = { name = 'Two' } } } }" % base)
    assert r['sources'] == {'weapons': 'me_db_api.Weapons.ByCLSID'} and r['weapons'] == {'X': {'name': 'Two'}}
    # 3e source : les globales, seulement si l'on donne les globales
    env = "{ db = { Weapons = { ByCLSID = { X = { displayName = 'Three' } } } } }"
    r = collect_of(lua, '{ %s }' % base, env)
    assert r['sources'] == {'weapons': 'db.Weapons.ByCLSID'} and r['weapons'] == {'X': {'name': 'Three'}}
    r = collect_of(lua, '{ %s }' % base)
    assert r['sources'] == {'weapons': 'none'} and r['weapons'] == {}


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
    assert e['me_db_api'] == {'db': 'table', 'helicopter_by_type': 'table', 'plane_by_type': 'table'}
    assert e['globals'] == {'__DCS_VERSION__': {'type': 'string', 'value': VERSION}}
    assert e['version_sources'] == {'__DCS_VERSION__': {'type': 'string', 'value': VERSION}}
    ws = e['weapon_sources']['me_db_api.db.Weapons.ByCLSID']
    assert ws['type'] == 'table' and ws['n'] == 3 and ws['sample_key'] == '{FAKE-BOMB-250}'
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
                                        'weapons=3 errors=2 weapons_source=me_db_api.db.Weapons.ByCLSID '
                                        'dcs_version=' + VERSION)
    # le séparateur ne peut pas se trouver dans du JSON : il porte des retours à la ligne, que le JSON écrit échappés
    assert b'\n' not in parts[0] and b'\n' not in parts[1]


# ------------------------------------------------------------------------------------------------ le crochet
class Game:
    """DCS simulé pour le crochet : un état hôte (le crochet) et un état gui (où net.dostring_in exécute le code)."""

    def __init__(self, tmp_path, module_src=None, patch_dirs=True):
        self.out_dir = tmp_path / 'out'
        self.out_dir.mkdir()
        self.module_path = tmp_path / 'mod' / 'releve_dcs.lua'
        self.module_path.parent.mkdir()
        if module_src is not None:
            self.module_path.write_bytes(module_src)
        self.answer = False          # False : gui ne répond pas (chaîne vide) ; 'raise' : net.dostring_in lève une erreur
        self.calls = 0
        self.gui = lupa.lua51.LuaRuntime(encoding=None)
        self.host = lupa.lua51.LuaRuntime(encoding=None)
        host = self.host
        host.execute(b'__t = 0; __cb = nil\n'
                     b'lfs = { writedir = function() return "/nonexistent/" end }\n'
                     b'DCS = { getRealTime = function() return __t end, setUserCallbacks = function(c) __cb = c end }')
        host.globals().net = host.table_from({b'dostring_in': self._dostring_in})
        hook = HOOK.read_text('utf-8')
        if patch_dirs:                                   # les deux lignes que l'on change à la main, et elles seules
            hook, n1 = re.subn(r'^local OUT_DIR = .*$', "local OUT_DIR = '%s/'" % self.out_dir, hook, flags=re.M)
            hook, n2 = re.subn(r'^local MODULE_PATH = .*$', "local MODULE_PATH = '%s'" % self.module_path, hook,
                               flags=re.M)
            assert (n1, n2) == (1, 1)
        host.execute(hook.encode('utf-8'))
        assert host.eval(b'type(__cb)') == b'table'

    def _dostring_in(self, state, code):
        self.calls += 1
        assert state == b'gui'
        if self.answer == 'raise':
            raise RuntimeError('gui is not there')
        if not self.answer:
            return b''
        try:
            r = self.gui.execute(code)
        except Exception as e:                           # une erreur de compilation : le texte de l'erreur
            return str(e).encode('utf-8')
        return r if r is not None else b''

    def frame(self, t):
        self.host.execute(('__t = %r' % t).encode())
        self.host.execute(b'__cb.onSimulationFrame()')

    def files(self):
        return {p.name: p.read_bytes() for p in sorted(self.out_dir.iterdir())}


def lua_game(tmp_path):
    return Game(tmp_path, MODULE.read_bytes())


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
    assert g.calls == 2 and g.files() == {}


def test_hook_writes_nothing_until_gui_answers_then_writes_once(tmp_path):
    g = lua_game(tmp_path)
    g.frame(0)
    g.frame(0.5)                                         # moins d'une seconde : pas de nouvel essai
    assert g.calls == 1
    g.answer = 'raise'
    g.frame(2)
    g.frame(4)
    g.answer = False
    g.frame(6)
    assert g.calls == 4 and g.files() == {}              # gui ne répond pas : rien d'écrit
    g.answer = True
    g.frame(8)                                           # gui répond mais n'a pas me_db_api : rien d'écrit
    assert g.calls == 5 and g.files() == {}
    g.gui.execute(FIXTURE.read_bytes())
    g.frame(10)
    files = g.files()
    assert sorted(files) == ['releve_dcs.json', 'releve_dcs.log', 'releve_env.json']
    # le contenu : celui de M.run() sous le même état
    rt = lupa.lua51.LuaRuntime(encoding=None)
    rt.execute(b'M = (function()\n' + MODULE.read_bytes() + b'\nend)()')
    rt.execute(FIXTURE.read_bytes())
    expected = rt.execute(b'return M.run()').split(rt.execute(b'return M.SEP'))
    assert files['releve_dcs.json'] == expected[0]
    assert files['releve_env.json'] == expected[1]
    assert json.loads(files['releve_dcs.json'].decode('utf-8'))['format'] == 'mission-tools-releve/1'
    log = files['releve_dcs.log'].decode('utf-8')
    lines = log.splitlines()
    assert all(re.match(r'\d{4}-\d\d-\d\d \d\d:\d\d:\d\d ', ln) for ln in lines)
    assert str(g.module_path) in log
    assert '%s/releve_dcs.json (%d bytes' % (g.out_dir, len(expected[0])) in log
    assert '%s/releve_env.json (%d bytes' % (g.out_dir, len(expected[1])) in log
    assert expected[2].decode('utf-8') in log            # types=7 ... errors=2 weapons_source=...
    # puis plus rien : ni appel à gui, ni fichier touché
    calls = g.calls
    stamp = {p.name: p.stat().st_mtime_ns for p in g.out_dir.iterdir()}
    for t in (12, 14, 20, 100):
        g.frame(t)
    assert g.calls == calls and g.files() == files
    assert {p.name: p.stat().st_mtime_ns for p in g.out_dir.iterdir()} == stamp
    assert sorted(p.name for p in tmp_path.iterdir()) == ['mod', 'out']       # rien écrit ailleurs


@pytest.mark.parametrize('module_src, expected_in_log', [
    (b'local M = {}\nfunction M.run() error("boom") end\nreturn M', 'boom'),
    (b'this is not lua', 'the module failed in gui'),
    (b'return 42', 'the module failed in gui'),
    (None, 'module not found'),
])
def test_hook_logs_a_module_error_and_does_not_raise(tmp_path, module_src, expected_in_log):
    g = Game(tmp_path, module_src)
    g.answer = True
    g.gui.execute(FIXTURE.read_bytes())
    g.frame(0)                                           # aucune exception ne remonte
    files = g.files()
    assert list(files) == ['releve_dcs.log']
    assert expected_in_log in files['releve_dcs.log'].decode('utf-8')
    calls = g.calls
    g.frame(2)
    g.frame(4)
    assert g.calls == calls and g.files() == files       # un échec est définitif jusqu'à la fermeture du jeu


def test_hook_survives_a_failing_clock(tmp_path):
    g = lua_game(tmp_path)
    g.host.execute(b'DCS.getRealTime = function() error("no clock") end')
    g.host.execute(b'__cb.onSimulationFrame()')          # ne lève pas ; l'erreur est journalisée
    assert list(g.files()) == ['releve_dcs.log'] and b'no clock' in g.files()['releve_dcs.log']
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
                                'errors: 0']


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
