"""Tests du générateur de la table des catégories d'armes (tools/gen_weapon_categories.py) et de la table commitée.

Rien de DCS ici : un petit relevé inventé (tests/fixtures/releve_categories.json) et sa table de stations de test
(écrite à la volée). Le générateur écrit dans un dossier temporaire.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / 'tests' / 'fixtures'
RELEVE = FIX / 'releve_categories.json'
PYLONS = {'clsids': ['CL_A_BOMB', 'CL_AAM', 'CL_CLEAN', 'CL_MISSING', 'CL_MSL', 'CL_NOEDITOR', 'CL_Z_BOMB'],
          'weights': [], 'types': {}}
sys.path.insert(0, str(ROOT / 'tools'))

import gen_weapon_categories as gen  # noqa: E402


def run(tmp_path, releve=None):
    src = RELEVE
    if releve is not None:
        src = tmp_path / 'releve.json'
        src.write_text(json.dumps(releve), encoding='utf-8')
    pyl = tmp_path / 'pylons.json'
    pyl.write_text(json.dumps(PYLONS), encoding='utf-8')
    out = tmp_path / 'out.json'
    rc = gen.main(['gen', '--releve', str(src), '--out', str(out), '--pylons', str(pyl)])
    return rc, out


def base():
    return json.loads(RELEVE.read_text(encoding='utf-8'))


def test_table(tmp_path):
    rc, out = run(tmp_path)
    assert rc == 0
    raw = out.read_bytes()
    t = json.loads(raw)
    assert list(t) == ['format', 'dcs_version', 'categories', 'clsids']
    assert t['format'] == 'mission-tools-weapon-categories/1'
    assert t['dcs_version'] == '9.9.9.1'
    assert raw == (json.dumps(t, ensure_ascii=False, indent=1) + '\n').encode('utf-8')
    assert b'\r' not in raw


def test_categories_order_and_numbers(tmp_path):
    t = json.loads(run(tmp_path)[1].read_text(encoding='utf-8'))
    # par numéro croissant, puis sans numéro par id ; CL_ODD est hors stations : sa catégorie n'est pas écrite
    assert t['categories'] == [
        {'id': 'BOMBS', 'editor': 'BOMBS', 'number': 1},
        {'id': 'MISSILES', 'editor': 'AG MISSILES', 'number': 2},
        {'id': 'AIR-TO-AIR', 'editor': 'AA MISSILES', 'number': 4},
        {'id': 'CLEAN', 'editor': 'REMOVE PYLON', 'number': None},
    ]


def test_clsids_sorted_absent_and_outside(tmp_path, capsys):
    rc, out = run(tmp_path)
    t = json.loads(out.read_text(encoding='utf-8'))
    assert t['clsids'] == {'CL_AAM': 'AIR-TO-AIR', 'CL_A_BOMB': 'BOMBS', 'CL_CLEAN': 'CLEAN',
                           'CL_MSL': 'MISSILES', 'CL_Z_BOMB': 'BOMBS'}
    assert list(t['clsids']) == sorted(t['clsids'])
    assert 'CL_MISSING' not in t['clsids'] and 'CL_NOEDITOR' not in t['clsids']   # sans catégorie au relevé
    assert 'CL_OUTSIDE' not in t['clsids'] and 'CL_ODD' not in t['clsids']        # hors de nos stations
    err = capsys.readouterr().err
    assert '5 CLSID written' in err and 'BOMBS 2' in err and 'CLEAN 1' in err
    assert '2 without category' in err and 'CL_MISSING' in err and 'CL_NOEDITOR' in err


def test_two_numbers_exit_1(tmp_path, capsys):
    r = base()
    r['weapon_categories']['CL_A_BOMB']['category'] = 9
    rc, out = run(tmp_path, r)
    assert rc == 1 and not out.exists()
    err = capsys.readouterr().err
    assert '[ERREUR]' in err and 'BOMBS' in err


def test_two_labels_exit_1(tmp_path, capsys):
    r = base()
    r['weapon_categories']['CL_A_BOMB']['editor']['DisplayName'] = 'OTHER'
    rc, out = run(tmp_path, r)
    assert rc == 1 and not out.exists()
    err = capsys.readouterr().err
    assert '[ERREUR]' in err and 'BOMBS' in err


def test_no_weapon_categories_exit_1(tmp_path, capsys):
    r = base()
    del r['weapon_categories']
    rc, out = run(tmp_path, r)
    assert rc == 1 and not out.exists()
    assert 'weapon_categories' in capsys.readouterr().err


def test_bad_format_exit_1(tmp_path):
    r = base()
    r['format'] = 'other'
    assert run(tmp_path, r)[0] == 1


def test_same_bytes_on_rerun(tmp_path):
    a = run(tmp_path)[1].read_bytes()
    assert run(tmp_path)[1].read_bytes() == a


def test_committed_table():
    t = json.loads((ROOT / 'data' / 'weapon_categories.json').read_text(encoding='utf-8'))
    pylons = json.loads((ROOT / 'data' / 'aircraft_pylons.json').read_text(encoding='utf-8'))
    assert t['format'] == 'mission-tools-weapon-categories/1'
    ids = {c['id'] for c in t['categories']}
    assert len(ids) == len(t['categories'])
    keys = list(t['clsids'])
    assert keys == sorted(keys)
    assert set(keys) <= set(pylons['clsids'])
    assert set(t['clsids'].values()) <= ids
