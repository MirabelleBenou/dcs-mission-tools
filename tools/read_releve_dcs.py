#!/usr/bin/env python3
"""Lit le relevé écrit par l'exporteur des appareils de DCS (tools/releve_dcs/) et en donne les comptes.

Usage : python3 -I tools/read_releve_dcs.py <releve_dcs.json>

Refuse (code 1, une ligne [ERREUR]) un fichier illisible, qui n'est pas du JSON ou dont `format` n'est pas
`mission-tools-releve/1`. Sinon écrit une ligne par compte et rend le code 0. Bibliothèque standard seulement.
"""
import json
import sys

FORMAT = 'mission-tools-releve/1'


def fail(msg):
    print('[ERREUR] ' + msg)
    return 1


def count(v):
    """Nombre d'éléments d'une liste ou d'un objet JSON ; 0 si ce n'est ni l'un ni l'autre
    (l'exporteur écrit une table vide en objet : `errors` vide vaut `{}`)."""
    return len(v) if isinstance(v, (list, dict)) else 0


def read(path):
    try:
        with open(path, 'rb') as f:
            data = json.loads(f.read().decode('utf-8'))
    except OSError as e:
        raise ValueError('cannot read %s: %s' % (path, e.strerror or e))
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError('%s is not a JSON file in UTF-8: %s' % (path, e))
    if not isinstance(data, dict):
        raise ValueError('%s: the top level is not an object' % path)
    if data.get('format') != FORMAT:
        raise ValueError('%s: format is %r, expected %r' % (path, data.get('format'), FORMAT))
    return data


def counts(data):
    aircraft = data.get('aircraft')
    aircraft = aircraft if isinstance(aircraft, dict) else {}
    entries = [a for a in aircraft.values() if isinstance(a, dict)]
    weapons = data.get('weapons')
    weapons = weapons if isinstance(weapons, dict) else {}
    sources = data.get('sources')
    sources = sources if isinstance(sources, dict) else {}
    cats = data.get('weapon_categories')
    cats = cats if isinstance(cats, dict) else {}
    entries_c = [c for c in cats.values() if isinstance(c, dict)]
    return [
        ('dcs_version', data.get('dcs_version', '(absent)')),
        ('planes', sum(1 for a in entries if a.get('category') == 'plane')),
        ('helicopters', sum(1 for a in entries if a.get('category') == 'helicopter')),
        ('human_cockpit true', sum(1 for a in entries if a.get('human_cockpit') is True)),
        ('with panel_radio', sum(1 for a in entries if 'panel_radio' in a)),
        ('with pylons', sum(1 for a in entries if 'pylons' in a)),
        ('named weapons', sum(1 for w in weapons.values() if isinstance(w, dict) and 'name' in w)),
        ('weapons source', sources.get('weapons', '(absent)')),
        ('errors', count(data.get('errors'))),
        ('weapons with category', sum(1 for c in entries_c if 'category' in c)),
        ('weapons with editor category', sum(1 for c in entries_c if 'editor' in c)),
        ('weapon categories source', sources.get('weapon_categories', '(absent)')),
        ('editor categories source', sources.get('editor_categories', '(absent)')),
    ]


def main(argv):
    if len(argv) != 2:
        return fail('usage: read_releve_dcs.py <releve_dcs.json>')
    try:
        data = read(argv[1])
    except ValueError as e:
        return fail(str(e))
    for label, value in counts(data):
        print('%s: %s' % (label, value))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
