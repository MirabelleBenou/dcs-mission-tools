"""Tests des générateurs qui lisent le relevé de l'éditeur de DCS : les tables de la radio (tools/gen_radio_tables.py),
les pylônes et les masses des emports (tools/gen_aircraft_pylons.py), les noms des armes (tools/gen_weapon_names.py).

Rien de DCS ni de pydcs réel ici : un petit relevé (tests/fixtures/releve_tables.json), une petite référence
(tests/fixtures/reference_tables.csv) et un faux pydcs écrit à la volée. Chaque générateur écrit dans un dossier
temporaire, jamais dans le dépôt.
"""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / 'tests' / 'fixtures'
RELEVE = FIX / 'releve_tables.json'
REFERENCE = FIX / 'reference_tables.csv'
sys.path.insert(0, str(ROOT / 'tools'))

import gen_aircraft_pylons  # noqa: E402
import gen_radio_tables as radio  # noqa: E402
import gen_weapon_names  # noqa: E402
import read_releve_dcs  # noqa: E402

# ─── Les tables de départ du banc de la radio (la forme de celles du dépôt : commentaires, colonnes, entrée sur plusieurs lignes)
OLD_POSTES = '''const RADIO_POSTES = {
  // ─── un groupe ───
  "Radio-Kept":  { 1: "Kept One (UHF)" },
  "Radio-Absent": { 1: "Absent One" },
  "Radio-Missing": { 1: "Missing One" },
  "Radio-Trim":  { 1: "Trim A", 2: "Trim B", 3: "Trim C" },
  "Radio-Name":  { 1: "My Own Name" },
  "MiG-21Bis":   { 1: "R-832M (VHF/UHF)" },
  "UH-1H":       { 1: "AN/ARC-51BX (UHF)" },
  // ─── un autre ───
  "F-14B": {
    1: "Fam One", 2: "Fam Two"
  },
  "Ka-50_3":     { 1: "K1", 2: "K2" },
  "JF-17":       { 1: "JF One" },
  "Radio-Wwii":  { 1: "Wwii One" },
  "Radio-Outside": { 1: "Outside One" },
};'''
OLD_BANDES = '''const RADIO_BANDES = {
  "Radio-Kept":    { 1: [[1, 2]] },
  "Radio-Trim":    { 1: [[10, 20]], 3: [[1, 5]] },
  "Radio-Missing": { 1: [[225, 400]] },
  "JF-17":         { 1: [[30, 400.0]] },
  "Radio-Outside": { 1: [[100, 150], [220, 390]] }
};'''
CPE_TEMPLATE = '''<html><script>
const A_BEFORE = 1;
@@BEGIN@@ stale block @@END@@

// En-tête de la table des bandes : il reste.
@@BANDES@@

// Après la table.
const A_AFTER = 2;
</script></html>
'''


def _radio_block_source(real_text, poste_table):
    """radio_block.py du dépôt, avec une autre table des postes."""
    return radio.TABLE_RE.sub(lambda m: m.group(1) + poste_table + m.group(3), real_text, count=1)


@pytest.fixture
def tree(tmp_path):
    """Un dépôt minimal : radio_block.py (table du banc) et un module du Comm Plan Editor (bloc périmé, bandes du banc)."""
    real = (ROOT / 'radio_block.py').read_text(encoding='utf-8')
    (tmp_path / 'radio_block.py').write_text(_radio_block_source(real, OLD_POSTES), encoding='utf-8', newline='')
    ns = radio.load_block_module(str(tmp_path / 'radio_block.py'))
    html = (CPE_TEMPLATE.replace('@@BEGIN@@', ns['BLOCK_BEGIN']).replace('@@END@@', ns['BLOCK_END'])
            .replace('@@BANDES@@', OLD_BANDES))
    (tmp_path / 'modules').mkdir()
    (tmp_path / 'modules' / 'dcs_comm_plan_editor.html').write_text(html, encoding='utf-8', newline='')
    return tmp_path


def run_radio(root):
    postes, bandes, touched = radio.run(str(RELEVE), str(REFERENCE), str(root))
    return postes, bandes, touched


def table_of(root):
    """Les deux tables telles que le générateur les a écrites, relues par ses analyseurs."""
    rb = (root / 'radio_block.py').read_text(encoding='utf-8')
    cpe = (root / 'modules' / 'dcs_comm_plan_editor.html').read_text(encoding='utf-8')
    return (radio.parse_postes(radio.TABLE_RE.search(rb).group(2)),
            radio.parse_bandes(radio.BANDES_RE.search(cpe).group(0)), rb, cpe)


# ─── A · La radio ───────────────────────────────────────────────────────────────────────────────────

def test_scope_is_not_wwii_without_jf17():
    scope = radio.scope_types(str(REFERENCE))
    assert 'Radio-Wwii' not in scope and 'JF-17' not in scope
    assert 'Radio-Trim' in scope and 'Pylon-Missing' in scope


def test_touched_types_are_those_of_the_scope_with_a_panel(tree):
    _, _, touched = run_radio(tree)
    assert sorted(touched) == sorted([
        'F-14B', 'F-14BU', 'Ka-50', 'Ka-50_3', 'MiG-21Bis', 'Radio-Bands', 'Radio-Name', 'Radio-Pieces', 'Radio-Trim', 'UH-1H'])


def test_untouched_types_keep_their_lines(tree):
    """Hors périmètre (WWII, JF-17, absent de la référence), sans poste au jeu (vide ou absent), absent du relevé."""
    old_p = radio.parse_postes(OLD_POSTES)
    old_b = radio.parse_bandes(OLD_BANDES)
    run_radio(tree)
    postes, bandes, _, _ = table_of(tree)
    for t in ('Radio-Wwii', 'JF-17', 'Radio-Outside', 'Radio-Kept', 'Radio-Absent', 'Radio-Missing'):
        assert postes[t] == old_p[t], t
        assert bandes.get(t) == old_b.get(t), t
    assert bandes['JF-17'] == {1: [[30, 400]]}      # 400.0 du banc, relu : le nombre n'est pas touché


def test_extra_radio_leaves_the_table(tree):
    run_radio(tree)
    postes, bandes, _, _ = table_of(tree)
    assert postes['Radio-Trim'] == {1: 'Trim A', 2: 'Trim B'}          # le 3 sort
    assert bandes['Radio-Trim'] == {1: [[225, 399.975]], 2: [[20, 59.9]]}   # la bande du 3 aussi


def test_existing_name_stays_and_new_one_takes_the_game_name_and_band(tree):
    run_radio(tree)
    postes, _, _, _ = table_of(tree)
    assert postes['Radio-Name'] == {1: 'My Own Name', 2: 'Game Two (VHF FM)'}


def test_the_two_exceptions(tree):
    run_radio(tree)
    postes, bandes, _, _ = table_of(tree)
    assert postes['MiG-21Bis'] == {1: 'R-832 (VHF/UHF)'}
    assert postes['UH-1H'] == {1: 'AN/ARC-51 (UHF)'}
    assert bandes['MiG-21Bis'] == {1: [[118, 140], [220, 390]]}
    assert bandes['UH-1H'] == {1: [[225, 399.975]]}


def test_the_exceptions_apply_without_an_existing_entry():
    releve = {'aircraft': {'MiG-21Bis': {'panel_radio': [{'name': 'R-832', 'range': {'min': 118, 'max': 390}}]},
                           'UH-1H': {'panel_radio': [{'name': 'AN/ARC-51', 'range': {'min': 225, 'max': 399}}]}}}
    postes, _, _ = radio.compute(releve, ['MiG-21Bis', 'UH-1H'], {}, {})
    assert postes == {'MiG-21Bis': {1: 'R-832 (VHF/UHF)'}, 'UH-1H': {1: 'AN/ARC-51 (UHF)'}}


def test_family_names_then_game_name_for_a_radio_the_family_lacks(tree):
    run_radio(tree)
    postes, _, _, _ = table_of(tree)
    assert postes['F-14B'] == {1: 'Fam One', 2: 'Fam Two'}
    assert postes['F-14BU'] == {1: 'Fam One', 2: 'Fam Two', 3: 'Third Radio (HF)'}
    assert postes['Ka-50'] == {1: 'K1', 2: 'K2'}
    assert postes['Ka-50_3'] == {1: 'K1', 2: 'K2'}


@pytest.mark.parametrize('pieces, label', [
    ([(0.15, 1.75)], 'ADF'),
    ([(1.999, 1.999)], 'ADF'),
    ([(3, 29.9)], 'HF'),
    ([(2, 29.999)], 'HF'),
    ([(30, 88)], 'VHF FM'),
    ([(30, 87.975), (50, 60)], 'VHF FM'),
    ([(88, 224.999)], 'VHF'),
    ([(108, 151.975), (156, 173.975)], 'VHF'),
    ([(225, 400)], 'UHF'),
    ([(225, 399.975), (300, 400)], 'UHF'),
    ([(118, 140), (225, 400)], 'V/UHF'),
    ([(88, 225)], 'V/UHF'),
    ([(30, 400)], 'V/UHF'),
    ([(225, 400.5)], 'V/UHF'),
])
def test_band_label_of_the_name(pieces, label):
    assert radio.band_label([list(p) for p in pieces]) == label


def test_each_band_label_in_a_generated_name(tree):
    run_radio(tree)
    postes, _, _, _ = table_of(tree)
    assert postes['Radio-Bands'] == {
        1: 'Adf (ADF)', 2: 'Hf (HF)', 3: 'VhfFm (VHF FM)', 4: 'Vhf (VHF)', 5: 'Uhf (UHF)', 6: 'Both (V/UHF)',
        7: 'Edge (V/UHF)', 8: 'NoRange'}


def test_a_radio_without_range_has_the_game_name_alone_and_no_band(tree):
    run_radio(tree)
    postes, bandes, _, _ = table_of(tree)
    assert postes['Radio-Bands'][8] == 'NoRange'
    assert 8 not in bandes['Radio-Bands']
    assert sorted(bandes['Radio-Bands']) == [1, 2, 3, 4, 5, 6, 7]


def test_pieces_are_kept_as_the_game_gives_them_sorted_by_min(tree):
    run_radio(tree)
    _, bandes, _, _ = table_of(tree)
    # trois morceaux contigus, donnés dans le désordre : triés, aucun joint, aucune borne arrondie
    assert bandes['Radio-Pieces'][1] == [[30, 87.975], [108, 135.995], [136, 155.995]]
    assert bandes['Radio-Pieces'][2] == [[100, 399.9]]


def test_number_form_is_the_shortest(tree):
    run_radio(tree)
    _, _, rb, cpe = table_of(tree)
    obj = radio.BANDES_RE.search(cpe).group(0)
    assert '[100, 399.9]' in obj and '[30, 87.975]' in obj and '[225, 400]' in obj
    assert not re.search(r'\d\.0\b', obj)
    assert radio.fmt_num(100.0) == '100' and radio.fmt_num(399.9) == '399.9' and radio.fmt_num(87.975) == '87.975'
    assert radio.fmt_num(0.15) == '0.15' and radio.fmt_num(400) == '400'


def test_written_form_one_line_per_type_in_byte_order(tree):
    run_radio(tree)
    _, _, rb, cpe = table_of(tree)
    for text in (radio.TABLE_RE.search(rb).group(2), radio.BANDES_RE.search(cpe).group(0)):
        lines = text.split('\n')
        assert lines[0].startswith('const RADIO_') and lines[-1] == '};'
        rows = lines[1:-1]
        assert all(re.fullmatch(r'  "[^"]+": \{ \d+: .* \},?', r) for r in rows), rows
        keys = [re.match(r'  "([^"]+)"', r).group(1) for r in rows]
        assert keys == sorted(keys, key=lambda k: k.encode('utf-8'))
        assert not any('//' in r for r in rows)           # les commentaires de regroupement disparaissent
    assert '"Radio-Name": { 1: "My Own Name", 2: "Game Two (VHF FM)" },' in rb
    assert '"Radio-Trim": { 1: [[225, 399.975]], 2: [[20, 59.9]] },' in cpe


def test_header_comment_of_the_bands_stays_and_the_block_is_identical(tree):
    run_radio(tree)
    _, _, rb, cpe = table_of(tree)
    assert '// En-tête de la table des bandes : il reste.\nconst RADIO_BANDES = {' in cpe
    assert 'const A_BEFORE = 1;' in cpe and 'const A_AFTER = 2;' in cpe
    ns = radio.load_block_module(str(tree / 'radio_block.py'))
    assert cpe.count(ns['build_block']()) == 1
    assert 'stale block' not in cpe
    # le commentaire d'en-tête de la table des postes (dans le bloc) reste aussi
    assert "// Noms des postes par type d'appareil" in rb


def test_radio_two_passes_write_the_same_bytes(tree):
    run_radio(tree)
    first = {p: (tree / p).read_bytes() for p in ('radio_block.py', 'modules/dcs_comm_plan_editor.html')}
    run_radio(tree)
    second = {p: (tree / p).read_bytes() for p in first}
    assert first == second


def test_radio_refuses_a_file_that_is_not_a_survey(tree, tmp_path):
    bad = tmp_path / 'bad.json'
    bad.write_text('{"format": "other"}', encoding='utf-8')
    with pytest.raises(SystemExit):
        radio.run(str(bad), str(REFERENCE), str(tree))


# ─── B · Les emports ────────────────────────────────────────────────────────────────────────────────

PYDCS_WEAPONS = '''class Weapons:
    A = {"clsid": "{A}", "name": "pydcs A", "weight": 7}
    B = {"clsid": "{B}", "name": "pydcs B", "weight": 5}
    E = {"clsid": "{E}", "name": "pydcs E", "weight": 3}
    F = {"clsid": "{F}", "name": "pydcs F"}
'''
PYDCS_PLANES = '''from dcs.weapons_data import Weapons
class PylonPlane(PlaneType):
    id = "Pylon-Plane"
    class Pylon1:
        A = (1, Weapons.A)
        B = (1, Weapons.B)
    class Pylon2:
        A = (2, Weapons.A)
class PylonMissing(PlaneType):
    id = "Pylon-Missing"
    class Pylon1:
        F = (1, Weapons.F)
class PylonOutside(PlaneType):
    id = "Pylon-Outside"
    class Pylon1:
        A = (1, Weapons.A)
'''
PYDCS_HELIS = '''from dcs.weapons_data import Weapons
class NoPylons(HelicopterType):
    id = "No-Pylons"
'''


@pytest.fixture
def pydcs(tmp_path):
    d = tmp_path / 'pydcs' / 'dcs'
    d.mkdir(parents=True)
    (d / 'planes.py').write_text(PYDCS_PLANES, encoding='utf-8')
    (d / 'helicopters.py').write_text(PYDCS_HELIS, encoding='utf-8')
    (d / 'weapons_data.py').write_text(PYDCS_WEAPONS, encoding='utf-8')
    return str(tmp_path / 'pydcs')


def pylons_of(pydcs_dir, with_releve):
    planes, helis, wsrc = gen_aircraft_pylons.read_sources(pydcs_dir)
    weapons = gen_aircraft_pylons.weapons_table(wsrc)
    types, masses = gen_aircraft_pylons.extract((planes, helis), weapons)
    if with_releve:
        releve = read_releve_dcs.read(str(RELEVE))
        scope = radio.scope_types(str(REFERENCE))
        types, masses = gen_aircraft_pylons.apply_releve(types, masses, releve, scope, {c: w for c, w in weapons.values()})
    return types, masses


def decoded(text):
    d = json.loads(text)
    cl = d['clsids']
    return ({t: {n: [cl[i] for i in v] for n, v in m.items()} for t, m in d['types'].items()},
            dict(zip(cl, d['weights'])), cl)


def test_pylons_of_a_type_of_the_scope_are_the_games(pydcs):
    types, masses = pylons_of(pydcs, True)
    types2, _, _ = decoded(gen_aircraft_pylons.render(types, masses))
    # station 1 : l'ordre du jeu (A), sans le doublon ; 2 (Launchers vide) et 3 (sans CLSID) écartées ; 4 et 5 nouvelles ;
    # {B} et {D}, cités par le jeu et absents de `weapons` du relevé, ne sont pas gardés
    assert types2['Pylon-Plane'] == {'1': ['{A}'], '4': ['{E}'], '5': ['{C}']}
    assert types2['Pylon-Heli'] == {'1': ['{H}']}            # un type du jeu que pydcs n'a pas


def test_other_types_keep_the_pylons_of_pydcs(pydcs):
    types, masses = pylons_of(pydcs, True)
    out, _, _ = decoded(gen_aircraft_pylons.render(types, masses))
    assert out['Pylon-Outside'] == {'1': ['{A}']}            # au relevé, mais hors périmètre
    assert out['Pylon-Missing'] == {'1': ['{F}']}            # du périmètre, mais absent du relevé
    assert 'No-Pylons' not in out                            # aucun pylône : pas d'entrée, comme avant


def test_clsids_are_sorted_and_hold_every_cited_clsid(pydcs):
    types, masses = pylons_of(pydcs, True)
    out, w, cl = decoded(gen_aircraft_pylons.render(types, masses))
    assert cl == sorted(cl)
    assert cl == ['{A}', '{B}', '{C}', '{D}', '{E}', '{F}', '{H}']
    off = {cl[i] for i in json.loads(gen_aircraft_pylons.render(types, masses))['offMenu']}
    assert set(cl) == {c for m in out.values() for v in m.values() for c in v} | off


def test_weight_from_the_survey_then_pydcs_then_null(pydcs):
    types, masses = pylons_of(pydcs, True)
    _, w, _ = decoded(gen_aircraft_pylons.render(types, masses))
    assert w['{A}'] == 10          # le relevé l'emporte sur pydcs (7)
    assert w['{C}'] == -200.5      # négative, telle quelle
    assert w['{E}'] == 4           # le relevé donne une masse (sans nom) : elle l'emporte sur pydcs (3)
    assert w['{B}'] == 0           # hors menu (cité par le jeu, absent de la table des armes du relevé) : 0
    assert w['{D}'] == 0           # idem
    assert w['{F}'] is None        # pydcs sans masse, relevé muet
    assert w['{H}'] is None        # nommée au relevé, sans masse


def test_off_menu_lists_the_game_clsids_missing_from_the_weapons_table(pydcs):
    types, masses = pylons_of(pydcs, True)
    d = json.loads(gen_aircraft_pylons.render(types, masses))
    assert d['offMenu'] == sorted(d['clsids'].index(c) for c in ('{B}', '{D}'))
    assert list(d) == ['clsids', 'weights', 'offMenu', 'types']


def test_labels_are_the_editor_column_names(pydcs):
    types, _ = pylons_of(pydcs, True)
    releve = read_releve_dcs.read(str(RELEVE))
    scope = radio.scope_types(str(REFERENCE))
    # 1 : "1L" ; 2 n'est plus une station ; 4 est son propre numéro ; 5 est vide ; Pylon-Outside est hors périmètre
    assert gen_aircraft_pylons.game_labels(types, releve, scope) == {'Pylon-Plane': {1: '1L'}}


def test_render_writes_labels_between_off_menu_and_types(pydcs):
    types, masses = pylons_of(pydcs, True)
    text = gen_aircraft_pylons.render(types, masses, {'Pylon-Plane': {1: '1L'}})
    assert list(json.loads(text)) == ['clsids', 'weights', 'offMenu', 'labels', 'types']
    assert '\n],\n"labels":{\n"Pylon-Plane":{"1":"1L"}\n},\n"types":{\n' in text
    assert gen_aircraft_pylons.render(types, masses, {}) == gen_aircraft_pylons.render(types, masses)


def test_without_releve_the_bytes_are_pydcs_alone(pydcs, tmp_path, monkeypatch):
    out = tmp_path / 'p.json'
    monkeypatch.setattr(gen_aircraft_pylons, 'OUT', str(out))
    monkeypatch.setattr(sys, 'argv', ['gen_aircraft_pylons.py', pydcs])
    gen_aircraft_pylons.main()
    types, masses = pylons_of(pydcs, False)
    assert out.read_text(encoding='utf-8') == gen_aircraft_pylons.render(types, masses)
    t, w, _ = decoded(out.read_text(encoding='utf-8'))
    assert t['Pylon-Plane'] == {'1': ['{A}', '{B}'], '2': ['{A}']} and w == {'{A}': 7, '{B}': 5, '{F}': None}


def test_pylons_two_passes_write_the_same_bytes(pydcs, tmp_path, monkeypatch):
    out = tmp_path / 'p.json'
    monkeypatch.setattr(gen_aircraft_pylons, 'OUT', str(out))
    argv = ['gen_aircraft_pylons.py', pydcs, '--releve', str(RELEVE), '--reference', str(REFERENCE)]
    monkeypatch.setattr(sys, 'argv', argv)
    gen_aircraft_pylons.main()
    first = out.read_bytes()
    gen_aircraft_pylons.main()
    assert out.read_bytes() == first
    assert b'"{D}"' in first and b'null' in first


def test_releve_and_reference_go_together(pydcs, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['gen_aircraft_pylons.py', pydcs, '--releve', str(RELEVE)])
    with pytest.raises(SystemExit):
        gen_aircraft_pylons.main()
    monkeypatch.setattr(sys, 'argv', ['gen_weapon_names.py', pydcs + '/dcs/weapons_data.py', '--reference', str(REFERENCE)])
    with pytest.raises(SystemExit):
        gen_weapon_names.main()


def test_weapon_names_pydcs_plus_survey_with_the_survey_first(pydcs, tmp_path, monkeypatch):
    out = tmp_path / 'w.json'
    monkeypatch.setattr(gen_weapon_names, 'OUT', str(out))
    src = pydcs + '/dcs/weapons_data.py'
    monkeypatch.setattr(sys, 'argv', ['gen_weapon_names.py', src, '--releve', str(RELEVE), '--reference', str(REFERENCE)])
    gen_weapon_names.main()
    names = json.loads(out.read_text(encoding='utf-8'))
    assert names == {
        '{A}': 'Game A',      # nommé des deux côtés : le relevé
        '{B}': 'pydcs B',     # pydcs seul
        '{C}': 'Game C', '{G}': 'Game G', '{H}': 'Game H',   # le relevé seul
        '{E}': 'pydcs E',     # le relevé n'a pas de nom pour lui : pydcs
        '{F}': 'pydcs F',
    }                         # aucun nom retiré
    first = out.read_bytes()
    gen_weapon_names.main()
    assert out.read_bytes() == first                                              # deux passages : mêmes octets


def test_weapon_names_without_releve_are_pydcs_alone(pydcs, tmp_path, monkeypatch):
    out = tmp_path / 'w.json'
    monkeypatch.setattr(gen_weapon_names, 'OUT', str(out))
    src = pydcs + '/dcs/weapons_data.py'
    monkeypatch.setattr(sys, 'argv', ['gen_weapon_names.py', src])
    gen_weapon_names.main()
    assert out.read_text(encoding='utf-8') == gen_weapon_names.render(gen_weapon_names.extract(gen_weapon_names.read_source(src)))
    assert set(json.loads(out.read_text(encoding='utf-8'))) == {'{A}', '{B}', '{E}', '{F}'}


def test_the_fixture_is_a_survey_of_the_expected_format():
    data = read_releve_dcs.read(str(RELEVE))
    assert data['format'] == read_releve_dcs.FORMAT
