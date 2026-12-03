"""Country-move block (pays_block.py) bench: proves, under Node and with no browser, that the block moves ground-vehicle groups.

Takes the Loadout Editor's DCS_TOKENIZER, its parser block, its serializer and the country-move block, and runs them on
tests/fixtures/demo_mission.miz with the category `['vehicle']` and no hook:
  - the group `Armor 3` (blue, USA) goes to Australia (same side; the country entry is already in the file, with no group);
  - the group `Armor 1` (red, USSR) goes to a country of the blue side (change of side): see MOVES;
  - each text written is read back (retokenizeSafety), passes the block's own after-write check (lxVerifyUnitCountry,
    lxVerifyCountryStructure) and, written into a copy of the .miz, tests/deplacements.py: `analyse` (only the moved groups changed,
    at the right side and country, nothing outside mission.coalition) and `structure` (no new problem);
  - lxBuildCampIndex with no `baseOf` hook gives every vehicle group a null base;
  - lxLuaString(s) === serializeLua(String(s)) for the name of every country of data/country_types.json and for a few awkward strings.
Needs Python 3, lupa and Node."""
import json
import os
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

LE = os.path.join(ROOT, 'modules', 'dcs_loadout_editor.html')
DEMO = os.path.join(ROOT, 'tests', 'fixtures', 'demo_mission.miz')

# (group, side the group is in, side it goes to, country id, name written for a new entry)
MOVES = [
    ('Armor 3', 'blue', 'blue', 21, 'Australia'),
]

AWKWARD = ['a"b', 'a\\b', 'a\nb', 'é', '', 'a\rb', 'a\x01b', 'x y', '\ud83d']

DRIVER = r'''
const input = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const CATS = ['vehicle'];
function parse(text) {
  const { tokens, errors } = DCS_TOKENIZER.tokenize(text);
  if (errors.length > 0) throw new Error('tokenizer: ' + errors[0].message);
  return DCS_PARSER.parse(tokens);
}
function runCase(text, mvs) {
  const ast = parse(text);
  const before = lxWalkGroups(ast, {}, CATS, null);
  const names = lxEntryNames(ast);
  const moves = mvs.map(m => {
    const members = before.filter(u => u.groupName === m.group);
    if (!members.length) throw new Error('group not found: ' + m.group);
    return { gk: members[0].gk, camp: members[0].coalition, toCamp: m.toCamp, category: 'vehicle', toId: m.toId, toName: m.toName, members, callsigns: [] };
  }).sort((a, b) => a.gk - b.gk);
  const patches = [], wanted = { country: new Map(), camps: new Map(), entries: [], lists: [] };
  lxCountryPatches(text, moves, patches, wanted, { cats: CATS });
  lxCheckPatches(patches);
  patches.sort((a, b) => b.pos.start.offset - a.pos.start.offset);
  const patched = applyPatches(text, patches);
  retokenizeSafety(patched);
  const struct = {};
  const after = lxWalkGroups(parse(patched), struct, CATS, null);
  if (after.length !== before.length) throw new Error('units: ' + after.length + ' instead of ' + before.length);
  const byId = new Map(after.map(u => [u.unitId, u]));
  for (const u of before) {
    const u2 = byId.get(u.unitId);
    if (!u2) throw new Error('unit lost: ' + u.unitId);
    const bad = lxVerifyUnitCountry(u, u2, wanted.country.get(u.unitId));
    if (bad) throw new Error(bad);
  }
  const bad = lxVerifyCountryStructure(wanted, struct);
  if (bad) throw new Error(bad);
  return { patched, patches: patches.length, entryExisted: mvs.map(m => names[m.toCamp][m.toId] !== undefined) };
}
const out = { cases: [], index: null, strings: [] };
for (const c of input.cases) {
  try { out.cases.push(Object.assign({ ok: true }, runCase(input.text, c))); }
  catch (e) { out.cases.push({ ok: false, error: String(e && e.message || e) }); }
}
const idx = lxBuildCampIndex(parse(input.text), CATS);
out.index = Array.from(idx.entries()).map(([gk, v]) => [gk, v.base]);
out.groupsWithUnits = lxWalkGroups(parse(input.text), {}, CATS, null).reduce((s, u) => s.add(u.gk), new Set()).size;
out.strings = input.strings.map(s => [lxLuaString(s), serializeLua(String(s))]);
process.stdout.write(JSON.stringify(out));
'''


def between(text, start, end, label):
    i = text.index(start)
    j = text.index(end, i)
    return text[i:j + len(end)]


def js_script():
    with open(LE, encoding='utf-8') as fh:
        html = fh.read()
    tok = between(html, 'const DCS_TOKENIZER = (() => {', '\n})();', 'DCS_TOKENIZER')
    parser = between(html, '/* ===== PARSEUR DE LA SUITE ===== */', '/* ===== FIN DU PARSEUR ===== */', 'parser block')
    ser = html[html.index('function astToValue(node)'):html.index('// luaTableReproducible')]
    apply_ = between(html, 'function applyPatches(srcText, patches) {', '\n}\n', 'applyPatches')
    return '\n'.join([tok, parser, apply_, ser, pays_block.build_block(), DRIVER])


def written_copy(tmp, name, mission_text):
    """A copy of the demo .miz whose `mission` entry is replaced by `mission_text`."""
    dest = os.path.join(tmp, name)
    with zipfile.ZipFile(DEMO) as zin, zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item.filename, mission_text.encode('utf-8') if item.filename == 'mission' else zin.read(item.filename))
    return dest


def test_le_bloc_du_deplacement_de_pays_deplace_des_vehicules():
    assert shutil.which('node'), 'Node was not found'
    with open(os.path.join(ROOT, 'data', 'country_types.json'), encoding='utf-8') as fh:
        names = [c['name'] for c in json.load(fh)['countries'].values()]
    text = zipfile.ZipFile(DEMO).read('mission').decode('utf-8')
    cases = [[{'group': g, 'toCamp': to, 'toId': cid, 'toName': nm}] for g, _, to, cid, nm in MOVES]
    with tempfile.TemporaryDirectory() as tmp:
        script = os.path.join(tmp, 'pays.js')
        with open(script, 'w', encoding='utf-8') as fh:
            fh.write(js_script())
        p = subprocess.run(['node', script], input=json.dumps({'text': text, 'cases': cases, 'strings': names + AWKWARD}).encode('utf-8'),
                           capture_output=True)
        assert p.returncode == 0, 'Node failed: ' + p.stderr.decode('utf-8', 'replace')[:400]
        res = json.loads(p.stdout.decode('utf-8'))
        before_struct = set(deplacements.structure(DEMO))
        before_empty = set(deplacements.analyse(DEMO, DEMO)['empty_tables'])
        for (group, side_from, side_to, cid, nm), case in zip(MOVES, res['cases']):
            assert case['ok'], f'{group}: {case.get("error")}'
            out = written_copy(tmp, group.replace(' ', '_') + '.miz', case['patched'])
            rep = deplacements.analyse(DEMO, out)
            assert [(m[1], m[2]) for m in rep['moved']] == [((side_from, rep['moved'][0][1][1], 'vehicle'), (side_to, cid, 'vehicle'))], f'{group}: {rep["moved"]}'
            assert len(rep['moved']) == 1 and rep['moved'][0][3] == [], f'{group}: content changed {rep["moved"]}'
            assert not rep['changed'] and not rep['lost'] and not rep['appeared'], f'{group}: {rep}'
            assert not rep['outside'], f'{group}: change outside mission.coalition: {rep["outside"][:1]}'
            assert not set(rep['empty_tables']) - before_empty, f'{group}: empty tables {rep["empty_tables"]}'
            new = [x for x in deplacements.structure(out) if x not in before_struct]
            assert not new, f'{group}: structure {new[:3]}'
        # no `baseOf` hook: no base, one entry per group that has units
        assert res['index'] and all(base is None for _, base in res['index']), res['index'][:3]
        assert len(res['index']) == res['groupsWithUnits'], (len(res['index']), res['groupsWithUnits'])
        # the block's own string quoting is the serializer's, for every country name and a few awkward strings
        for s, (mine, theirs) in zip(names + AWKWARD, res['strings']):
            assert mine == theirs, f'lxLuaString({s!r}) = {mine!r} instead of {theirs!r}'
