#!/usr/bin/env python3
"""Génère data/weapon_categories.json (CLSID -> catégorie du menu de l'éditeur) depuis le relevé de l'éditeur de DCS.

Usage :
    python3 -I tools/gen_weapon_categories.py --releve <releve_dcs.json> [--out <chemin>] [--pylons <chemin>]

Source : le relevé de l'éditeur de DCS World (tools/releve_dcs/, lu par tools/read_releve_dcs.py),
`weapon_categories[CLSID].editor` (`Name` : l'identifiant, `DisplayName` : le libellé du menu) et
`weapon_categories[CLSID].category` (le numéro de la catégorie, quand l'arme en porte un).

Ne sont écrits que les CLSID de `clsids` de data/aircraft_pylons.json (`--pylons`) dont le relevé donne une
catégorie ; un CLSID sans catégorie au relevé est absent de la table. Une catégorie qui porte deux numéros
différents, ou un `Name` qui a deux `DisplayName`, fait sortir en code 1.

Sortie : data/weapon_categories.json (`--out`), UTF-8, fin de ligne \\n, les mêmes octets à chaque relance.
Une ligne de bilan sur la sortie d'erreur. Bibliothèque standard seulement.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import read_releve_dcs  # noqa: E402  (lecture et contrôle du format du relevé)

OUT = os.path.join(HERE, '..', 'data', 'weapon_categories.json')
PYLONS = os.path.join(HERE, '..', 'data', 'aircraft_pylons.json')
FORMAT = 'mission-tools-weapon-categories/1'


def build(releve, clsids):
    """Retourne (table, par_categorie, absents) ; lève ValueError sur une incohérence du relevé."""
    cats = releve.get('weapon_categories')
    if not isinstance(cats, dict):
        raise ValueError('the survey has no weapon_categories')
    pairs = {}
    labels = {}
    numbers = {}
    absent = []
    for clsid in clsids:
        entry = cats.get(clsid)
        editor = entry.get('editor') if isinstance(entry, dict) else None
        name = editor.get('Name') if isinstance(editor, dict) else None
        if not isinstance(name, str):
            absent.append(clsid)
            continue
        pairs[clsid] = name
        label = editor.get('DisplayName')
        labels.setdefault(name, set()).add(label)
        num = entry.get('category')
        if num is not None:
            numbers.setdefault(name, set()).add(num)
    for name, found in sorted(labels.items()):
        if len(found) > 1:
            raise ValueError('category %r has several DisplayName: %s' % (name, sorted(map(str, found))))
    for name, found in sorted(numbers.items()):
        if len(found) > 1:
            raise ValueError('category %r has several numbers: %s' % (name, sorted(map(str, found))))
    categories = [{'id': n, 'editor': next(iter(labels[n])), 'number': next(iter(numbers[n])) if n in numbers else None}
                  for n in labels]
    categories.sort(key=lambda c: (c['number'] is None, c['number'] if c['number'] is not None else 0, c['id']))
    table = {
        'format': FORMAT,
        'dcs_version': releve.get('dcs_version'),
        'categories': categories,
        'clsids': {k: pairs[k] for k in sorted(pairs)},
    }
    return table, absent


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--releve', required=True)
    ap.add_argument('--out', default=OUT)
    ap.add_argument('--pylons', default=PYLONS)
    args = ap.parse_args(argv[1:])
    try:
        releve = read_releve_dcs.read(args.releve)
        with open(args.pylons, encoding='utf-8') as fh:
            clsids = json.load(fh)['clsids']
        table, absent = build(releve, clsids)
    except (ValueError, OSError, KeyError) as e:
        print('[ERREUR] ' + str(e), file=sys.stderr)
        return 1
    with open(args.out, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(json.dumps(table, ensure_ascii=False, indent=1) + '\n')
    per = {}
    for name in table['clsids'].values():
        per[name] = per.get(name, 0) + 1
    print('%d CLSID written (%s); %d without category: %s' % (
        len(table['clsids']), ', '.join('%s %d' % (c['id'], per.get(c['id'], 0)) for c in table['categories']),
        len(absent), ', '.join(absent) or '-'), file=sys.stderr)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
