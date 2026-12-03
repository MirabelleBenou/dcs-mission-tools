"""Country-move block (pays_block.py) bench: proves, under Node and with no browser, that the block moves ground-vehicle groups.

Takes the Loadout Editor's DCS_TOKENIZER, its parser block, its serializer and the country-move block, and runs them on
tests/fixtures/demo_mission.miz with the category `['vehicle']` and no hook:
  - the group `Armor 3` (blue, USA) goes to Australia (same side; the country entry is already in the file, with no group);
  - the group `Armor 1` (red, USSR) goes to the blue side (change of side), in two cases, each on a fresh reading of the file:
    to USA (2), whose entry exists and already holds vehicles (merge into an existing `vehicle` category), then to Turkey (3), on a
    variant of the `mission` text made here in which the Turkey entry is removed from coalition.blue.country (its id stays in
    mission.coalitions.blue, the keys of the entries after it are renumbered without a hole): country entry creation. The entry
    created must carry id 3, the name written by the editor (data/country_types.json) and the indentation of its neighbours;
  - each text written is read back (retokenizeSafety), passes the block's own after-write check (lxVerifyUnitCountry,
    lxVerifyCountryStructure) and, written into a copy of the .miz, tests/deplacements.py: `analyse` (only the moved groups changed,
    at the right side and country, nothing outside mission.coalition; against the variant for the creation case) and `structure`
    (no new problem);
  - a fourth case empties the `vehicle` category of the USSR (every vehicle group goes to the first other red country by id that has an
    entry): the entry stays if it holds other categories, else it is removed and the keys are renumbered without a hole;
  - a fifth case does the same on a variant in which the USSR entry holds nothing but its vehicles: the entry is removed and the keys
    of the red entries are renumbered without a hole (it fails if the count of the other groups of an entry ignores `cats`);
  - lxBuildCampIndex with no `baseOf` hook gives every vehicle group a null base;
  - lxLuaString(s) === serializeLua(String(s)) for the name of every country of data/country_types.json and for a few awkward strings.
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

LE = os.path.join(ROOT, 'modules', 'dcs_loadout_editor.html')
DEMO = os.path.join(ROOT, 'tests', 'fixtures', 'demo_mission.miz')

NO_TARGET_ENTRY, NO_SOURCE_OTHERS = 'no target entry', 'no other category in the source entry'

# (label, group(s), (side, country id) it leaves, side it goes to, country id it goes to, variant of the file it starts from: None,
# NO_TARGET_ENTRY (the entry of the target is removed) or NO_SOURCE_OTHERS (the source entry keeps only its vehicles))
MOVES = [
    ('Armor 3 to Australia (same side, existing entry)', 'Armor 3', ('blue', 2), 'blue', 21, None),
    ('Armor 1 to USA (change of side, existing entry with vehicles)', 'Armor 1', ('red', 68), 'blue', 2, None),
    ('Armor 1 to Turkey (change of side, country entry creation)', 'Armor 1', ('red', 68), 'blue', 3, NO_TARGET_ENTRY),
    # every vehicle group of the USSR (groups None) to the first other red country, by id (cid None), whose entry is in the file:
    # the `vehicle` category of the USSR empties; its entry stays if it holds other categories, else it is removed and the keys
    # of the red entries are renumbered without a hole
    ('All USSR vehicle groups to another red country (same side, vehicle category emptied)', None, ('red', 68), 'red', None, None),
    # the same, on a variant in which the USSR entry holds nothing but its vehicles: the entry is then removed and the keys of the red
    # entries renumbered without a hole (a count of the groups of the other categories that ignored `cats` would keep it, empty)
    ('All USSR vehicle groups to another red country (the emptied USSR entry is removed)', None, ('red', 68), 'red', None, NO_SOURCE_OTHERS),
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
  try { out.cases.push(Object.assign({ ok: true }, runCase(c.text, c.moves))); }
  catch (e) { out.cases.push({ ok: false, error: String(e && e.message || e) }); }
}
const idx = lxBuildCampIndex(parse(input.index), CATS);
out.index = Array.from(idx.entries()).map(([gk, v]) => [gk, v.base]);
out.groupsWithUnits = lxWalkGroups(parse(input.index), {}, CATS, null).reduce((s, u) => s.add(u.gk), new Set()).size;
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


def without_entry(text, cid):
    """The `mission` text with the country entry of id `cid` removed from coalition.blue.country (the demo mission is in the pydcs
    format: `[n]=` then `{`, `["id"]=`, `["name"]=` and `},` at the same indentation), and the keys of the entries after it
    renumbered without a hole. The id stays in mission.coalitions.blue."""
    m = re.search(r'\t\t\t\t\[(\d+)\]=\n\t\t\t\t\{\n\t\t\t\t\t\["id"\]=%d,\n\t\t\t\t\t\["name"\]="[^"]*"\n\t\t\t\t\},\n' % cid, text)
    assert m, f'entry of country {cid} not found in the demo mission'
    n = int(m.group(1))
    head, tail = text[:m.start()], text[m.end():]
    k = n + 1
    while True:
        new, c = re.subn(r'^\t\t\t\t\[%d\]=\n(?=\t\t\t\t\{\n\t\t\t\t\t\["id"\]=)' % k, '\t\t\t\t[%d]=\n' % (k - 1), tail, count=1, flags=re.M)
        if not c:
            break
        tail, k = new, k + 1
    return head + tail


def _close_of(text, a):
    """The index just after the `}` that closes the `{` at index `a` (strings skipped, escapes included)."""
    depth, j = 0, a
    while True:
        c = text[j]
        if c == '"':
            j += 1
            while text[j] != '"':
                j += 2 if text[j] == '\\' else 1
        elif c == '{':
            depth += 1
        elif c == '}':
            depth -= 1
            if depth == 0:
                return j + 1
        j += 1


def without_category(text, cid, cat):
    """The `mission` text with the category `cat` removed from the country entry of id `cid` (pydcs format: one field per line, the
    fields of an entry at five tabs, in alphabetical order)."""
    i = text.index('\t\t\t\t\t["id"]=%d,\n' % cid)
    start = text.rindex('\n\t\t\t\t{\n', 0, i) + 1
    end = _close_of(text, start + 4)
    k = text.index('\t\t\t\t\t["%s"]=\n' % cat, start, end)
    a = text.index('{', k)
    j = _close_of(text, a)
    if text[j] == ',':
        j += 1
    assert text[j] == '\n'
    return text[:k] + text[j + 1:]


def written_copy(tmp, name, mission_text):
    """A copy of the demo .miz whose `mission` entry is replaced by `mission_text`."""
    dest = os.path.join(tmp, name)
    with zipfile.ZipFile(DEMO) as zin, zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item.filename, mission_text.encode('utf-8') if item.filename == 'mission' else zin.read(item.filename))
    return dest


def test_le_bloc_du_deplacement_de_pays_deplace_des_vehicules_et_cree_une_entree_de_pays():
    """Déplacement de véhicules par le bloc, dont la création d'entrée de pays (Armor 1 vers la Turquie, entrée retirée du fichier)."""
    assert shutil.which('node'), 'Node was not found'
    with open(os.path.join(ROOT, 'data', 'country_types.json'), encoding='utf-8') as fh:
        countries = json.load(fh)['countries']
    names = [c['name'] for c in countries.values()]
    text = zipfile.ZipFile(DEMO).read('mission').decode('utf-8')
    demo = deplacements.load(DEMO)
    moves_def = []
    for label, groups, frm, to, cid, variant in MOVES:
        if groups is None:
            groups = [x['name'] for loc, x in deplacements.groups(demo).values() if loc == (frm[0], frm[1], 'vehicle')]
            assert groups, f'{label}: no vehicle group in {frm}'
        if cid is None:
            cid = min(c['id'] for c in demo['coalition'][to]['country'].values() if c['id'] != frm[1])
        moves_def.append((label, [groups] if isinstance(groups, str) else list(groups), frm, to, cid, variant))
    with tempfile.TemporaryDirectory() as tmp:
        # the file each case starts from: the demo mission, or its variant without the entry of the target country
        starts = []
        for n, (label, groups, frm, to, cid, variant) in enumerate(moves_def):
            if variant:
                start_text = without_entry(text, cid) if variant == NO_TARGET_ENTRY else without_category(text, frm[1], 'helicopter')
                start = written_copy(tmp, f'variante_{n}.miz', start_text)
            else:
                start_text, start = text, DEMO
            starts.append((start_text, start))
        cases = [{'text': st[0], 'moves': [{'group': g, 'toCamp': to, 'toId': cid, 'toName': countries[str(cid)]['name']} for g in groups]}
                 for st, (_, groups, _, to, cid, _) in zip(starts, moves_def)]
        script = os.path.join(tmp, 'pays.js')
        with open(script, 'w', encoding='utf-8') as fh:
            fh.write(js_script())
        p = subprocess.run(['node', script], input=json.dumps({'cases': cases, 'index': text, 'strings': names + AWKWARD}).encode('utf-8'),
                           capture_output=True)
        assert p.returncode == 0, 'Node failed: ' + p.stderr.decode('utf-8', 'replace')[:400]
        res = json.loads(p.stdout.decode('utf-8'))
        for n, ((label, groups, frm, to, cid, variant), (start_text, start), case) in enumerate(zip(moves_def, starts, res['cases'])):
            assert case['ok'], f'{label}: {case.get("error")}'
            # the entry of the target exists in the file the case starts from, except in the creation case
            assert case['entryExisted'] == [variant != NO_TARGET_ENTRY] * len(groups), f'{label}: entry existed {case["entryExisted"]}'
            out = written_copy(tmp, f'ecrit_{n}.miz', case['patched'])
            # the index of a country entry may change (renumbering): a known problem keeps its text without it
            unindexed = lambda msgs: {re.sub(r'country\[\d+\]', 'country[]', x) for x in msgs}
            before_struct = unindexed(deplacements.structure(start))
            before_empty = set(deplacements.analyse(start, start)['empty_tables'])
            rep = deplacements.analyse(start, out)
            assert len(rep['moved']) == len(groups), f'{label}: {rep["moved"]}'
            for _, loc_from, loc_to, keys in rep['moved']:
                assert loc_from == (frm[0], frm[1], 'vehicle') and loc_to == (to, cid, 'vehicle'), f'{label}: {loc_from} -> {loc_to}'
                assert keys == [], f'{label}: content changed {keys}'
            assert not rep['changed'] and not rep['lost'] and not rep['appeared'], f'{label}: {rep}'
            assert not rep['outside'], f'{label}: change outside mission.coalition: {rep["outside"][:1]}'
            assert not set(rep['empty_tables']) - before_empty, f'{label}: empty tables {rep["empty_tables"]}'
            new = [x for x in deplacements.structure(out) if re.sub(r'country\[\d+\]', 'country[]', x) not in before_struct]
            assert not new, f'{label}: structure {new[:3]}'
            if len(groups) > 1:
                # the source entry: kept if it holds other categories, else removed (the keys stay without a hole: `structure`)
                entries = lambda path: [c for c in deplacements.load(path)['coalition'][frm[0]]['country'].values() if c['id'] == frm[1]]
                other = [cat for cat in deplacements.CATEGORIES if cat != 'vehicle' and (entries(start)[0].get(cat) or {}).get('group')]
                kept = entries(out)
                assert bool(kept) == bool(other), f'{label}: source entry kept: {bool(kept)}, other categories: {other}'
                if kept:
                    assert not (kept[0].get('vehicle') or {}).get('group'), f'{label}: vehicle category not emptied'
                    assert all((kept[0].get(cat) or {}).get('group') for cat in other), f'{label}: categories lost {other}'
            if variant == NO_TARGET_ENTRY:
                # country entry creation: id, name as the editor writes it, and the indentation of the neighbours
                written = case['patched']
                name = countries[str(cid)]['name']
                m = re.search(r'^(\t*)\[(\d+)\] = \n\1\{\n\1\t\["id"\] = %d,\n\1\t\["name"\] = "%s",\n' % (cid, re.escape(name)), written, re.M)
                assert m, f'{label}: no new entry with id {cid} and name {name!r}'
                neighbour = re.search(r'^(\t*)\[\d+\]=\n\1\{\n\1\t\["id"\]=', written, re.M)
                assert m.group(1) == neighbour.group(1), f'{label}: indentation {m.group(1)!r} instead of {neighbour.group(1)!r}'
                assert written.count('["id"] = %d,' % cid) == 1
        # no `baseOf` hook: no base, one entry per group that has units
        assert res['index'] and all(base is None for _, base in res['index']), res['index'][:3]
        assert len(res['index']) == res['groupsWithUnits'], (len(res['index']), res['groupsWithUnits'])
        # the block's own string quoting is the serializer's, for every country name and a few awkward strings
        for s, (mine, theirs) in zip(names + AWKWARD, res['strings']):
            assert mine == theirs, f'lxLuaString({s!r}) = {mine!r} instead of {theirs!r}'
