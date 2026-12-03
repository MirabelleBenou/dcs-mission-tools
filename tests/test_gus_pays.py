"""Ground Unit Swapper, country change (the Country field of the bulk edit bar): the pure parts, under Node and with no browser.

Takes the code of modules/dcs_ground_unit_swapper.html of the repository (never a copy) and proves:
  (a) the tokenizer of the Ground Unit Swapper decodes the decimal escape `\\ddd` as the Loadout Editor's does: the two `readString` give
      the same values on "a\\065b", "\\233t\\233", "x\\0y", "\\1234", "\\\\065" and "\\n" (and the same text of `readString`);
  (b) gusCountryOptions, on the demo mission (the groups `Armor 3`, then `Armor 1`), gives what an independent computation in Python draws from
      data/country_vehicles.json, data/country_types.json and the file itself (lupa): the ids of each side from mission.coalitions, the
      name of the file's entry over the table's, the order (name in lower case, then id), and the reason of each country that is greyed out
      (`current`, `noCamp`, `noType`, in that order of priority). The test pins no list;
  (c) the COUNTRY_VEHICLES table inline in the module is the composition of data/country_vehicles.json (types, countries) and, for each id of
      `countries`, the name of data/country_types.json — as a value and as the text the build compares.
Needs Python 3, lupa and Node."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tests'))
sys.path.insert(0, ROOT)
import deplacements  # noqa: E402
import pays_block  # noqa: E402

GUS = os.path.join(ROOT, 'modules', 'dcs_ground_unit_swapper.html')
LE = os.path.join(ROOT, 'modules', 'dcs_loadout_editor.html')
DEMO = os.path.join(ROOT, 'tests', 'fixtures', 'demo_mission.miz')

# Lua string literals (source text), read by both tokenizers
ESCAPES = [r'"a\065b"', r'"\233t\233"', r'"x\0y"', r'"\1234"', r'"\\065"', r'"\n"']
SIDES = ('blue', 'red', 'neutrals')


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def between(text, start, end):
    i = text.index(start)
    j = text.index(end, i)
    return text[i:j + len(end)]


def tokenizer(html):
    return between(html, 'const DCS_TOKENIZER = (() => {', '\n})();')


def parser(html):
    return between(html, '/* ===== PARSEUR DE LA SUITE ===== */', '/* ===== FIN DU PARSEUR ===== */')


def run_node(source, payload):
    assert shutil.which('node'), 'Node was not found'
    with tempfile.TemporaryDirectory() as tmp:
        script = os.path.join(tmp, 'gus.js')
        with open(script, 'w', encoding='utf-8') as fh:
            fh.write(source)
        p = subprocess.run(['node', script], input=json.dumps(payload).encode('utf-8'), capture_output=True, timeout=60)
    assert p.returncode == 0, 'Node failed: ' + p.stderr.decode('utf-8', 'replace')[:500]
    return json.loads(p.stdout.decode('utf-8'))


def test_le_tokeniseur_du_gus_decode_l_echappement_decimal_comme_celui_du_le():
    """(a) readString of the Ground Unit Swapper = that of the Loadout Editor, on the escapes of the file format."""
    gus, le = read(GUS), read(LE)
    rs = lambda h: re.search(r'^    function readString\(s,q\)\{.*\}$', h, re.M).group(0)
    assert rs(gus) == rs(le), 'readString differs between the two modules'
    # the code of each module, its own tokenizer: one script per module
    driver = r'''
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const out = input.map(s => { const { tokens, errors } = DCS_TOKENIZER.tokenize('x=' + s); return { errors: errors.length, value: tokens.filter(t => t.type === 'STRING').map(t => t.value) }; });
process.stdout.write(JSON.stringify(out));
'''
    res = {}
    for name, html in (('gus', gus), ('le', le)):
        res[name] = run_node(tokenizer(html) + '\n' + driver, ESCAPES)
    assert res['gus'] == res['le'], res
    # and what they give (the decimal escape is decoded; `\\` stays one backslash)
    assert [r['value'] for r in res['gus']] == [['aAb'], ['été'], ['x\x00y'], ['{4'], ['\\065'], ['\n']]
    assert all(r['errors'] == 0 for r in res['gus'])


# ───────── (b) the lists of countries ─────────

DRIVER_B = r'''
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
function parse(text) {
  const { tokens, errors } = DCS_TOKENIZER.tokenize(text);
  if (errors.length > 0) throw new Error('tokenizer: ' + errors[0].message);
  return DCS_PARSER.parse(tokens);
}
const ast = parse(input.text);
const walk = lxWalkGroups(ast, {}, ['vehicle'], null);
const coalitions = lxCoalitions(ast), names = lxEntryNames(ast), tables = lxCampTables(ast);
const out = {};
for (const c of input.cases) {
  const members = walk.filter(u => u.groupName === c.group);
  if (!members.length) throw new Error('group not found: ' + c.group);
  const types = c.types !== null ? c.types : [...new Set(members.map(u => u.type))];
  const current = [...new Set(members.map(u => u.countryId))];
  out[c.name] = cntCampOrder(members[0].coalition).map(camp => ({
    camp, types, current,
    opts: gusCountryOptions(coalitions[camp] || [], types, current, names[camp], tables[camp] !== false),
  }));
}
process.stdout.write(JSON.stringify(out));
'''


def js_pures():
    """The code of the Ground Unit Swapper that the lists need, taken from the module: tokenizer, parser, country-move block, the table, the pure functions."""
    gus = read(GUS)
    block = between(gus, '/* ===== DEPLACEMENT DE PAYS DE LA SUITE ===== */', '/* ===== FIN DU DEPLACEMENT DE PAYS ===== */')
    table = between(gus, '/* COUNTRY_VEHICLES:BEGIN */', '/* COUNTRY_VEHICLES:END */')
    pures = between(gus, '// PAYS — FONCTIONS PURES (ni DOM, ni t(), ni état de la page) : début', '// ═══ PAYS — FONCTIONS PURES : fin ═══')
    return '\n'.join([tokenizer(gus), parser(gus), block, table, pures])


def expected_options(types, current, ids, entry_names, has_table, veh, ctypes):
    """The country list of one side, computed here from the data files and from what the mission file says (the ids of the side from
    mission.coalitions, the file's entry name over the table's, sorted by lower-case name then id, reasons current > noCamp > noType)."""
    known = set(veh['types'])
    out, seen = [], set()
    for cid in ids:
        if cid in seen:
            continue
        seen.add(cid)
        if str(cid) not in veh['countries']:
            continue
        flies = {veh['types'][i] for i in veh['countries'][str(cid)]}
        if current and all(x == cid for x in current):
            reason = 'current'
        elif not has_table:
            reason = 'noCamp'
        elif any(tp in known and tp not in flies for tp in types):
            reason = 'noType'
        else:
            reason = None
        name = entry_names.get(cid) or ctypes['countries'][str(cid)]['name']
        out.append({'id': cid, 'name': name, 'reason': reason})
    out.sort(key=lambda o: (o['name'].lower(), o['id']))
    return out


def file_facts(path):
    """What the file says: the ids of each side, the name each country entry writes, the sides that have a `country` table."""
    m = deplacements.load(path)
    coalitions = {s: [v for _, v in sorted((m.get('coalitions') or {}).get(s, {}).items())] for s in SIDES}
    entry_names = {s: {} for s in SIDES}
    has_table = {}
    for s in SIDES:
        tbl = (m['coalition'].get(s) or {}).get('country')
        has_table[s] = isinstance(tbl, dict)
        for _, ct in (tbl or {}).items():
            if isinstance(ct.get('id'), (int, float)) and isinstance(ct.get('name'), str):
                entry_names[s].setdefault(int(ct['id']), ct['name'])
    return coalitions, entry_names, has_table


def test_gus_country_options_est_ce_que_calcule_python_sur_les_donnees_et_le_fichier():
    """(b) The lists of Armor 3 and of Armor 1 on the demo mission, and with a type the table does not know."""
    veh = json.loads(read(os.path.join(ROOT, 'data', 'country_vehicles.json')))
    ctypes = json.loads(read(os.path.join(ROOT, 'data', 'country_types.json')))
    text = zipfile.ZipFile(DEMO).read('mission').decode('utf-8')
    coalitions, entry_names, has_table = file_facts(DEMO)
    cases = [
        {'name': 'Armor 3', 'group': 'Armor 3', 'types': None},
        {'name': 'Armor 1', 'group': 'Armor 1', 'types': None},
        # a type that the table does not know greys nothing: only the current country remains greyed out
        {'name': 'Armor 3 / unknown type', 'group': 'Armor 3', 'types': ['No such vehicle']},
        {'name': 'Armor 3 / known and unknown type', 'group': 'Armor 3', 'types': ['M-1 Abrams', 'No such vehicle']},
        # the types of a group once a vehicle of another family has been given to it
        {'name': 'Armor 1 / T-72B and Hawk ln', 'group': 'Armor 1', 'types': ['T-72B', 'Hawk ln']},
    ]
    res = run_node(js_pures() + '\n' + DRIVER_B, {'text': text, 'cases': cases})
    for case in cases:
        got = res[case['name']]
        assert got, case['name']
        for entry in got:
            camp = entry['camp']
            want = expected_options(entry['types'], entry['current'], coalitions[camp], entry_names[camp], has_table[camp], veh, ctypes)
            assert entry['opts'] == want, f"{case['name']} / {camp}: {entry['opts'][:3]} instead of {want[:3]}"
        # the side of the group first, then blue, red, neutrals
        assert [e['camp'] for e in got][0] in SIDES and sorted(e['camp'] for e in got) == sorted(SIDES)
        assert got[0]['current'], case['name']
    # the lists do carry something to tell apart: a country that is allowed, one that lacks the type, a side without a table
    armor3 = {e['camp']: e['opts'] for e in res['Armor 3']}
    reasons = {o['reason'] for opts in armor3.values() for o in opts}
    assert None in reasons and 'noType' in reasons and 'noCamp' in reasons and 'current' in reasons, reasons
    unknown = {o['reason'] for e in res['Armor 3 / unknown type'] for o in e['opts']}
    assert 'noType' not in unknown, unknown
    assert res['Armor 3 / known and unknown type'][0]['opts'] == res['Armor 3'][0]['opts']


# ───────── (c) the table ─────────

def test_la_table_COUNTRY_VEHICLES_du_gus_est_la_composition_des_donnees():
    """(c) types and countries of data/country_vehicles.json, plus `names` (the name of data/country_types.json for each id)."""
    gus = read(GUS)
    assert gus.count('/* COUNTRY_VEHICLES:BEGIN */') == 1 and gus.count('/* COUNTRY_VEHICLES:END */') == 1
    m = re.search(r'/\* COUNTRY_VEHICLES:BEGIN \*/\nconst COUNTRY_VEHICLES = (.*?);\n/\* COUNTRY_VEHICLES:END \*/', gus, re.DOTALL)
    assert m, 'the table has no `const COUNTRY_VEHICLES = <json>;` line between its markers'
    table = json.loads(m.group(1))
    veh = json.loads(read(os.path.join(ROOT, 'data', 'country_vehicles.json')))
    ctypes = json.loads(read(os.path.join(ROOT, 'data', 'country_types.json')))
    want = {'types': veh['types'], 'countries': veh['countries'], 'names': {k: ctypes['countries'][k]['name'] for k in veh['countries']}}
    assert table == want
    assert list(table) == ['types', 'countries', 'names']
    assert set(table['names']) == set(table['countries']), 'a name for each country, and only for them'
    # the text the build compares: the same composition, one vehicle, one country and one name per line
    import build_mission_tools as bm
    assert m.group(1) == bm.render_country_vehicles()
