#!/usr/bin/env python3
"""Génère data/aircraft_pylons.json (type DCS -> pylônes -> emports permis, avec la masse de chaque emport) depuis pydcs.

Usage :
    pip download --no-deps pydcs==1.0.0 -d /tmp/pydcs
    python3 -I tools/gen_aircraft_pylons.py /tmp/pydcs/pydcs-1.0.0-py3-none-any.whl
    python3 -I tools/gen_aircraft_pylons.py /tmp/pydcs/pydcs-1.0.0-py3-none-any.whl --releve <releve_dcs.json> --reference <reference.csv>

Source : les modules dcs/planes.py, dcs/helicopters.py et dcs/weapons_data.py de pydcs 1.0.0 (LGPL-3.0-or-later) et,
avec `--releve`, le relevé de l'éditeur de DCS World (tools/releve_dcs/, lu par tools/read_releve_dcs.py).
L'argument est la roue (.whl) ou un dossier qui contient ces trois fichiers (dcs/planes.py, dcs/helicopters.py,
dcs/weapons_data.py). Les fichiers ne sont pas exécutés : ils sont lus comme du texte Python (ast).

Chaque classe d'appareil qui déclare un `id` et au moins une classe `PylonN` donne une entrée ; chaque attribut de
`PylonN` est un couple (N, Weapons.X) et Weapons.X, dans weapons_data.py, donne le CLSID et la masse (kg).

Sortie : data/aircraft_pylons.json
    {"clsids": [...], "weights": [...], "offMenu": [index, ...], "labels": {"<id>": {"<N>": "<nom>"}}, "types": {"<id>": {"<N>": [index, ...]}}}
`clsids` est trié, `weights` est au même rang (kg de pydcs, null s'il manque) ; `offMenu` (écrit seulement s'il a un index) : les index de `clsids` cités par aucune station. Par type, les pylônes sont dans
l'ordre numérique et, pour chacun, les emports (index dans `clsids`) dans l'ordre de pydcs ; les types sont triés
par clé. UTF-8, fin de ligne \\n. Bibliothèque standard seulement.

Avec `--releve` (et `--reference`, le CSV des types jouables : `epoque` autre que WWII, moins JF-17) : pour un type du
périmètre présent au relevé, les pylônes sont ceux du jeu (`pylons[].Number`), seulement ceux qui portent au moins un
CLSID, chacun avec les CLSID de ses `Launchers` dans l'ordre du jeu (sans doublon, le premier gardé) ; une station ne garde
que les CLSID présents dans `weapons` du relevé (les autres, cités par aucune station finale, sont hors menu, de masse 0)
et une station vidée disparaît ; tout autre type garde ses pylônes de pydcs. `clsids` reste trié et rassemble tous les CLSID cités ; `weights` : la masse du relevé
(`weapons[CLSID].weight`, telle quelle, négative comprise) quand il la donne, sinon celle de pydcs, sinon null. Sans
`--releve`, les octets sont ceux de pydcs seul.
`labels` (avec `--releve` et écrit seulement s'il a une entrée) : le nom de colonne de l'éditeur de DCS, `pylons[].DisplayName`,
d'une station de la table qui en a un, non vide et autre que son numéro.
"""
import argparse
import ast
import json
import os
import re
import sys
import warnings
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen_radio_tables  # noqa: E402  (le périmètre : scope_types)
import read_releve_dcs  # noqa: E402  (lecture et contrôle du format du relevé)
OUT = os.path.join(HERE, '..', 'data', 'aircraft_pylons.json')
MEMBERS = ('dcs/planes.py', 'dcs/helicopters.py', 'dcs/weapons_data.py')
PYLON_RE = re.compile(r'^Pylon(\d+)$')


def read_sources(path):
    out = []
    if path.lower().endswith('.whl') or zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            for m in MEMBERS:
                out.append(z.read(m).decode('utf-8'))
    else:
        for m in MEMBERS:
            with open(os.path.join(path, m), encoding='utf-8') as fh:
                out.append(fh.read())
    return out


def parse(src):
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')   # des "\*" dans des noms de weapons_data.py : sans effet sur leur valeur
        return ast.parse(src)


def weapons_table(src):
    """Attribut de la classe Weapons -> (clsid, masse ou None)."""
    table = {}
    seen = {}
    for node in parse(src).body:
        if not (isinstance(node, ast.ClassDef) and node.name == 'Weapons'):
            continue
        for st in node.body:
            if not (isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name)
                    and isinstance(st.value, ast.Dict)):
                continue
            d = {}
            for k, v in zip(st.value.keys, st.value.values):
                if isinstance(k, ast.Constant) and isinstance(v, ast.Constant):
                    d[k.value] = v.value
            clsid, weight = d.get('clsid'), d.get('weight')
            if not isinstance(clsid, str):
                continue
            if isinstance(weight, bool) or not isinstance(weight, (int, float)):
                weight = None
            if clsid in seen and seen[clsid] != weight:
                sys.exit('CLSID en double avec deux masses : %s (%s, %s)' % (clsid, seen[clsid], weight))
            seen[clsid] = weight
            table[st.targets[0].id] = (clsid, weight)
    return table


def extract(plane_sources, weapons):
    types = {}      # id -> {N -> [clsid, ...]}
    masses = {}     # clsid -> masse ou None
    for src in plane_sources:
        for node in parse(src).body:
            if not isinstance(node, ast.ClassDef):
                continue
            tid = None
            pylons = {}
            for st in node.body:
                if (isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name)
                        and st.targets[0].id == 'id' and isinstance(st.value, ast.Constant)):
                    tid = st.value.value
                if not isinstance(st, ast.ClassDef):
                    continue
                m = PYLON_RE.match(st.name)
                if not m:
                    continue
                lst = []
                for a in st.body:
                    if not (isinstance(a, ast.Assign) and isinstance(a.value, ast.Tuple) and len(a.value.elts) == 2):
                        continue
                    num, ref = a.value.elts
                    if not (isinstance(num, ast.Constant) and isinstance(ref, ast.Attribute)
                            and isinstance(ref.value, ast.Name) and ref.value.id == 'Weapons'):
                        continue
                    if ref.attr not in weapons:
                        sys.exit('Arme inconnue de weapons_data.py : %s (%s, %s)' % (ref.attr, tid, st.name))
                    if num.value != int(m.group(1)):
                        sys.exit('Numéro de pylône incohérent : %s (%s, %s)' % (ref.attr, tid, st.name))
                    clsid, weight = weapons[ref.attr]
                    masses[clsid] = weight
                    if clsid not in lst:
                        lst.append(clsid)
                pylons[int(m.group(1))] = lst
            if not isinstance(tid, str) or not pylons:
                continue
            if tid in types:
                sys.exit('Type en double : %s' % tid)
            types[tid] = pylons
    return types, masses


def game_pylons(entry):
    """Les pylônes du jeu pour un type du relevé : {Number: [CLSID, ...]}, seulement ceux qui portent au moins un CLSID,
    les CLSID dans l'ordre du jeu, sans doublon (le premier gardé). Une table `Launchers` vide est écrite en objet
    par l'exporteur : elle n'a pas de CLSID."""
    out = {}
    pylons = entry.get('pylons')
    for p in pylons if isinstance(pylons, list) else []:
        if not isinstance(p, dict) or isinstance(p.get('Number'), bool) or not isinstance(p.get('Number'), int):
            continue
        launchers = p.get('Launchers')
        lst = []
        for la in launchers if isinstance(launchers, list) else []:
            c = la.get('CLSID') if isinstance(la, dict) else None
            if isinstance(c, str) and c not in lst:
                lst.append(c)
        if lst:
            out[p['Number']] = lst
    return out


def apply_releve(types, masses, releve, scope, pydcs_weights):
    """Remplace les pylônes des types du périmètre présents au relevé par ceux du jeu, puis rend (types, masses) :
    les CLSID cités par les types finals, chacun avec sa masse (relevé, sinon pydcs, sinon None).
    `pydcs_weights` : clsid -> masse de pydcs (toute la table Weapons, cités ou non)."""
    aircraft = releve.get('aircraft') if isinstance(releve.get('aircraft'), dict) else {}
    weapons = releve.get('weapons') if isinstance(releve.get('weapons'), dict) else {}
    types = dict(types)
    dropped = set()
    for t in scope:
        entry = aircraft.get(t)
        if not isinstance(entry, dict):
            continue
        pylons = {}
        for n, lst in game_pylons(entry).items():
            kept = [c for c in lst if c in weapons]
            dropped.update(c for c in lst if c not in weapons)
            if kept:
                pylons[n] = kept
        if pylons:
            types[t] = pylons
    cited = {c for pyl in types.values() for lst in pyl.values() for c in lst}
    out = {}
    for c in cited:
        w = weapons.get(c, {}).get('weight') if isinstance(weapons.get(c), dict) else None
        if isinstance(w, bool) or not isinstance(w, (int, float)):
            w = pydcs_weights.get(c, masses.get(c))
        out[c] = w
    for c in dropped - cited:   # hors menu : cités par le jeu sur un pylône, absents de sa table des armes
        out[c] = 0
    return types, out


def game_labels(types, releve, scope):
    """Le nom de colonne de l'éditeur de DCS (`DisplayName`) des stations de la table qui en ont un, non vide et autre
    que leur numéro, pour les types du périmètre présents au relevé : {type: {Number: nom}}, sans type vide."""
    aircraft = releve.get('aircraft') if isinstance(releve.get('aircraft'), dict) else {}
    out = {}
    for t in scope:
        entry = aircraft.get(t)
        if not isinstance(entry, dict) or t not in types:
            continue
        pylons = entry.get('pylons')
        names = {}
        for p in pylons if isinstance(pylons, list) else []:
            if not isinstance(p, dict):
                continue
            n = p.get('Number')
            if isinstance(n, bool) or not isinstance(n, int) or n not in types[t]:
                continue
            d = p.get('DisplayName')
            if isinstance(d, str) and d and d != str(n):
                names[n] = d
        if names:
            out[t] = names
    return out


def render(types, masses, labels=None):
    clsids = sorted(masses)
    index = {c: i for i, c in enumerate(clsids)}
    j = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':'))
    out = ['{"clsids":[']
    out.append(',\n'.join(j(c) for c in clsids))
    out.append('],\n"weights":[')
    out.append(',\n'.join(j(masses[c]) for c in clsids))
    cited = {c for pyl in types.values() for lst in pyl.values() for c in lst}
    off = [i for i, c in enumerate(clsids) if c not in cited]
    tail = '],\n"offMenu":[%s\n],' % ','.join(str(i) for i in off) if off else '],'
    if labels:
        out.append(tail + '\n"labels":{')
        out.append(',\n'.join('%s:{%s}' % (j(t), ','.join('%s:%s' % (j(str(n)), j(labels[t][n]))
                                                           for n in sorted(labels[t]))) for t in sorted(labels)))
        out.append('},\n"types":{')
    else:
        out.append(tail + '\n"types":{')
    rows = []
    for tid in sorted(types):
        body = ','.join('%s:%s' % (j(str(n)), j([index[c] for c in types[tid][n]])) for n in sorted(types[tid]))
        rows.append('%s:{%s}' % (j(tid), body))
    out.append(',\n'.join(rows))
    out.append('}}\n')
    return '\n'.join(out)


def parse_args(argv):
    ap = argparse.ArgumentParser(prog='gen_aircraft_pylons.py', add_help=False,
                                 usage='gen_aircraft_pylons.py <pydcs.whl | dossier> [--releve <releve_dcs.json> --reference <reference.csv>]')
    ap.add_argument('source')
    ap.add_argument('--releve')
    ap.add_argument('--reference')
    args = ap.parse_args(argv)
    if (args.releve is None) != (args.reference is None):
        ap.error('--releve et --reference vont ensemble')
    return args


def main():
    args = parse_args(sys.argv[1:])
    planes, helis, wsrc = read_sources(args.source)
    weapons = weapons_table(wsrc)
    types, masses = extract((planes, helis), weapons)
    labels = None
    if not types:
        sys.exit('Aucun type trouvé dans ' + args.source)
    if args.releve is not None:
        try:
            releve = read_releve_dcs.read(args.releve)
        except ValueError as e:
            sys.exit('[ERREUR] ' + str(e))
        scope = gen_radio_tables.scope_types(args.reference)
        types, masses = apply_releve(types, masses, releve, scope, {c: w for c, w in weapons.values()})
        labels = game_labels(types, releve, scope)
    with open(OUT, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write(render(types, masses, labels))
    print('%d types, %d emports -> %s' % (len(types), len(masses), os.path.normpath(OUT)))


if __name__ == '__main__':
    main()
