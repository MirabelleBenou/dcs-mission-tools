#!/usr/bin/env python3
"""Génère data/weapon_names.json (CLSID -> nom de l'arme) depuis pydcs.

Usage :
    pip download --no-deps pydcs==1.0.0 -d /tmp/pydcs
    python3 -I tools/gen_weapon_names.py /tmp/pydcs/pydcs-1.0.0-py3-none-any.whl
    python3 -I tools/gen_weapon_names.py /tmp/pydcs/pydcs-1.0.0-py3-none-any.whl --releve <releve_dcs.json> --reference <reference.csv>

Source : le module dcs/weapons_data.py de pydcs 1.0.0 (LGPL-3.0-or-later). L'argument est
la roue (.whl) ou le fichier weapons_data.py lui-même. Le fichier n'est pas exécuté : il
est lu comme du texte Python (ast), et chaque entrée de la classe Weapons, un dictionnaire
{"clsid": ..., "name": ..., "weight": ...}, donne une paire CLSID -> nom.

Avec `--releve` : la table de pydcs, plus les CLSID du relevé de l'éditeur de DCS World (tools/releve_dcs/, lu par
tools/read_releve_dcs.py, `weapons[CLSID].name`) ; le nom du relevé l'emporte quand les deux nomment un CLSID.
`--reference` (le CSV des types jouables) va avec `--releve` pour que les trois générateurs se lancent de la même façon :
les noms des armes ne dépendent pas du périmètre. Sans `--releve`, les octets sont ceux de pydcs seul.

Sortie : data/weapon_names.json, trié par clé, une entrée par ligne, UTF-8, fin de ligne \n.
Bibliothèque standard seulement.
"""
import argparse
import ast
import json
import os
import sys
import warnings
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_radio_tables  # noqa: E402  (lecture du CSV de référence)
import read_releve_dcs  # noqa: E402  (lecture et contrôle du format du relevé)
OUT = os.path.join(HERE, '..', 'data', 'weapon_names.json')
MEMBER = 'dcs/weapons_data.py'


def read_source(path):
    if path.lower().endswith('.whl') or zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            return z.read(MEMBER).decode('utf-8')
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def extract(src):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')   # le module contient des "\*" dans des noms : sans effet sur leur valeur
        tree = ast.parse(src)
    names = {}
    for node in tree.body:
        if not (isinstance(node, ast.ClassDef) and node.name == 'Weapons'):
            continue
        for st in node.body:
            if not (isinstance(st, ast.Assign) and isinstance(st.value, ast.Dict)):
                continue
            d = {}
            for k, v in zip(st.value.keys, st.value.values):
                if isinstance(k, ast.Constant) and isinstance(v, ast.Constant):
                    d[k.value] = v.value
            clsid, name = d.get('clsid'), d.get('name')
            if not isinstance(clsid, str) or not isinstance(name, str):
                continue
            if clsid in names and names[clsid] != name:
                sys.exit('CLSID en double avec deux noms : %s' % clsid)
            names[clsid] = name
    return names


def apply_releve(names, releve):
    """La table de pydcs plus les CLSID nommés du relevé ; le nom du relevé l'emporte."""
    weapons = releve.get('weapons') if isinstance(releve.get('weapons'), dict) else {}
    out = dict(names)
    for clsid, w in weapons.items():
        if isinstance(w, dict) and isinstance(w.get('name'), str):
            out[clsid] = w['name']
    return out


def render(names):
    return json.dumps(names, ensure_ascii=False, indent=1, sort_keys=True) + '\n'


def parse_args(argv):
    ap = argparse.ArgumentParser(prog='gen_weapon_names.py', add_help=False,
                                 usage='gen_weapon_names.py <pydcs.whl | weapons_data.py> [--releve <releve_dcs.json> --reference <reference.csv>]')
    ap.add_argument('source')
    ap.add_argument('--releve')
    ap.add_argument('--reference')
    args = ap.parse_args(argv)
    if (args.releve is None) != (args.reference is None):
        ap.error('--releve et --reference vont ensemble')
    return args


def main():
    args = parse_args(sys.argv[1:])
    names = extract(read_source(args.source))
    if not names:
        sys.exit('Aucune arme trouvée dans ' + args.source)
    if args.releve is not None:
        try:
            releve = read_releve_dcs.read(args.releve)
        except ValueError as e:
            sys.exit('[ERREUR] ' + str(e))
        gen_radio_tables.scope_types(args.reference)   # le fichier doit être lisible, même s'il ne sert pas ici
        names = apply_releve(names, releve)
    with open(OUT, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(render(names))
    print('%d armes -> %s' % (len(names), os.path.normpath(OUT)))


if __name__ == '__main__':
    main()
