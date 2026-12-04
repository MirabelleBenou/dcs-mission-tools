#!/usr/bin/env python3
"""Régénère les tables de la radio du Comm Plan Editor (postes et bandes) depuis le relevé de l'éditeur de DCS.

Usage :
    python3 -I tools/gen_radio_tables.py <releve_dcs.json> <reference.csv>

Entrées :
- le relevé écrit par l'exporteur de tools/releve_dcs/ (format `mission-tools-releve/1`), lu par tools/read_releve_dcs.py ;
- la référence des types jouables (CSV, séparateur « ; », colonnes `genre;type_dcs;classe_pydcs;epoque`) : le
  périmètre est l'ensemble des lignes dont `epoque` n'est pas `WWII`, moins `JF-17`.

Ce que le générateur écrit :
- la table `RADIO_POSTES` de radio_block.py (la chaîne `TABLE`) ;
- l'objet `RADIO_BANDES` de modules/dcs_comm_plan_editor.html ;
- puis le bloc radio du Comm Plan Editor, remis identique à radio_block.build_block() (la garde `check_radio_block`
  du build le contrôle).
Il lit les deux tables en place pour garder ce que les règles gardent. Deux passages sur les mêmes entrées écrivent les
mêmes octets.

Règles :
1. Un type est « touché » s'il est du périmètre et que son `panel_radio` au relevé n'est pas vide. Tout autre type garde
   ses lignes telles quelles (postes et bandes).
2. Les postes d'un type touché : un par entrée de `panel_radio`, numéroté dans l'ordre du jeu (1, 2…) ; un numéro au-delà
   du dernier poste du jeu sort de la table.
3. Le nom d'un poste : celui qui existe déjà, mot pour mot ; sinon (deux exceptions posées telles quelles, `EXCEPTIONS`)
   ; sinon celui du même poste de sa famille (`FAMILLES`) ; sinon le nom du jeu, une espace, la bande entre
   parenthèses (`band_label`), ou le nom du jeu seul si le poste n'a pas de `range`.
4. Les bandes d'un poste : les morceaux de `range` tels que le jeu les donne, triés par `min`, aucun joint, aucun arrondi ;
   pas de bande si le poste n'a pas de `range`.
5. Écriture : une ligne par type, les types dans l'ordre des octets, un nombre au plus court (`399.9`, `100`).
Bibliothèque standard seulement.
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE)
import read_releve_dcs  # noqa: E402  (lecture et contrôle du format du relevé)

RADIO_BLOCK = 'radio_block.py'
CPE_MODULE = os.path.join('modules', 'dcs_comm_plan_editor.html')

# Deux noms du jeu à la place de celui que la règle 3 donnerait : (type, poste) -> nom.
EXCEPTIONS = {
    ('MiG-21Bis', 1): 'R-832 (VHF/UHF)',
    ('UH-1H', 1): 'AN/ARC-51 (UHF)',
}
# Un type nouveau d'une famille connue reprend les noms de sa famille, poste par poste : type -> type de la famille.
FAMILLES = {
    'F-14A-95-GR': 'F-14B',
    'F-14BU': 'F-14B',
    'Ka-50': 'Ka-50_3',
}
EXCLUS = ('JF-17',)

TABLE_RE = re.compile(r'(TABLE = r""")(const RADIO_POSTES = \{.*?\n\};)(""")', re.DOTALL)
BANDES_RE = re.compile(r'const RADIO_BANDES = \{\n.*?\n\};', re.DOTALL)
POSTES_ENTRY_RE = re.compile(r'"([^"]+)":\s*\{([^{}]*)\}')
POSTE_RE = re.compile(r'(\d+):\s*("(?:[^"\\]|\\.)*")')
BANDES_ENTRY_RE = re.compile(r'"([^"]+)":\s*\{([^{}]*)\}')
BANDE_RE = re.compile(r'(\d+):\s*(\[(?:\s*\[[^\[\]]*\]\s*,?)*\s*\])')
PIECE_RE = re.compile(r'\[\s*([-+0-9.eE]+)\s*,\s*([-+0-9.eE]+)\s*\]')


def fail(msg):
    print('[ERREUR] ' + msg)
    sys.exit(1)


# ─── Entrées ────────────────────────────────────────────────────────────────────────────────────────

def scope_types(path):
    """Les types du périmètre : `epoque` autre que WWII, moins JF-17 (ordre du fichier)."""
    with open(path, encoding='utf-8-sig', newline='') as fh:
        rows = list(csv.DictReader(fh, delimiter=';'))
    if not rows or 'type_dcs' not in rows[0] or 'epoque' not in rows[0]:
        fail('%s : colonnes type_dcs et epoque attendues' % path)
    out = []
    for r in rows:
        t = r['type_dcs']
        if r['epoque'].strip() == 'WWII' or t in EXCLUS or t in out:
            continue
        out.append(t)
    return out


def pieces_of(rng):
    """Les morceaux d'un `range` du jeu (un {min, max} ou une liste), triés par `min`, chacun [min, max] ;
    None si le poste n'a pas de `range`."""
    if rng is None or rng == {} or rng == []:
        return None
    items = rng if isinstance(rng, list) else [rng]
    out = []
    for it in items:
        if not isinstance(it, dict):
            fail('un range du relevé n\'est ni un objet ni une liste d\'objets : %r' % (rng,))
        lo, hi = it.get('min'), it.get('max')
        for v in (lo, hi):
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                fail('un range du relevé a une borne qui n\'est pas un nombre : %r' % (it,))
        out.append([lo, hi])
    out.sort(key=lambda p: p[0])
    return out


def band_label(pieces):
    """La bande entre parenthèses d'un nom de poste, sur les morceaux : tous sous 2 MHz -> ADF ; tous sous 30 -> HF ;
    tous dans [30 ; 88] -> VHF FM ; tous dans [88 ; 225[ -> VHF ; tous dans [225 ; 400] -> UHF ; sinon V/UHF."""
    if all(hi < 2 for lo, hi in pieces):
        return 'ADF'
    if all(hi < 30 for lo, hi in pieces):
        return 'HF'
    if all(lo >= 30 and hi <= 88 for lo, hi in pieces):
        return 'VHF FM'
    if all(lo >= 88 and hi < 225 for lo, hi in pieces):
        return 'VHF'
    if all(lo >= 225 and hi <= 400 for lo, hi in pieces):
        return 'UHF'
    return 'V/UHF'


# ─── Les tables en place ────────────────────────────────────────────────────────────────────────────

def _num(tok):
    f = float(tok)
    return int(f) if f.is_integer() and '.' not in tok and 'e' not in tok.lower() else f


def parse_postes(table_text):
    """{type: {n: nom}} d'une table RADIO_POSTES (les commentaires `//` sont écartés)."""
    body = re.sub(r'(?m)^\s*//.*$', '', table_text)
    out = {}
    for m in POSTES_ENTRY_RE.finditer(body):
        out[m.group(1)] = {int(n): json.loads(s) for n, s in POSTE_RE.findall(m.group(2))}
    return out


def parse_bandes(obj_text):
    """{type: {n: [[min, max], …]}} d'un objet RADIO_BANDES."""
    out = {}
    for m in BANDES_ENTRY_RE.finditer(obj_text):
        out[m.group(1)] = {int(n): [[_num(a), _num(b)] for a, b in PIECE_RE.findall(lst)]
                           for n, lst in BANDE_RE.findall(m.group(2))}
    return out


def fmt_num(x):
    """Un nombre au plus court : 399.9, 87.975, 100 (jamais 100.0)."""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return repr(x)


def render_postes(postes):
    lines = ['const RADIO_POSTES = {']
    for t in sorted(postes):
        cells = ', '.join('%d: %s' % (n, json.dumps(postes[t][n], ensure_ascii=False)) for n in sorted(postes[t]))
        lines.append('  %s: { %s },' % (json.dumps(t, ensure_ascii=False), cells))
    lines.append('};')
    return '\n'.join(lines)


def render_bandes(bandes):
    lines = ['const RADIO_BANDES = {']
    rows = []
    for t in sorted(bandes):
        cells = ', '.join('%d: [%s]' % (n, ', '.join('[%s, %s]' % (fmt_num(a), fmt_num(b)) for a, b in bandes[t][n]))
                          for n in sorted(bandes[t]))
        rows.append('  %s: { %s }' % (json.dumps(t, ensure_ascii=False), cells))
    lines.append(',\n'.join(rows))
    lines.append('};')
    return '\n'.join(lines)


# ─── Le calcul ──────────────────────────────────────────────────────────────────────────────────────

def poste_name(typ, k, entry, existing, final):
    """Le nom du poste k (1-based) de `typ`, selon la règle 3 ; `entry` = l'entrée de panel_radio ; `existing` = les
    noms déjà en table pour ce type ; `final` = les noms déjà calculés des autres types (pour les familles)."""
    if (typ, k) in EXCEPTIONS:
        return EXCEPTIONS[(typ, k)]
    if k in existing:
        return existing[k]
    fam = FAMILLES.get(typ)
    if fam is not None and fam in final and k in final[fam]:
        return final[fam][k]
    game = entry.get('name')
    if not isinstance(game, str) or not game:
        fail('%s : le poste %d du relevé n\'a pas de nom' % (typ, k))
    pcs = pieces_of(entry.get('range'))
    return game if pcs is None else '%s (%s)' % (game, band_label(pcs))


def compute(releve, scope, postes_old, bandes_old):
    """Rend (postes, bandes, touched) : les deux tables nouvelles et la liste des types touchés."""
    aircraft = releve.get('aircraft') if isinstance(releve.get('aircraft'), dict) else {}
    touched = []
    for t in scope:
        panel = aircraft.get(t, {}).get('panel_radio') if isinstance(aircraft.get(t), dict) else None
        if isinstance(panel, list) and panel:
            touched.append(t)
    postes = {t: dict(v) for t, v in postes_old.items() if t not in touched}
    bandes = {t: {n: [list(p) for p in v] for n, v in m.items()} for t, m in bandes_old.items() if t not in touched}
    # Les types qui ont une famille passent après elle : leurs noms en dépendent.
    order = sorted(touched, key=lambda t: (t in FAMILLES, t))
    for t in order:
        panel = aircraft[t]['panel_radio']
        names, bands = {}, {}
        for k, entry in enumerate(panel, 1):
            if not isinstance(entry, dict):
                fail('%s : le poste %d du relevé n\'est pas un objet' % (t, k))
            names[k] = poste_name(t, k, entry, postes_old.get(t, {}), postes)
            pcs = pieces_of(entry.get('range'))
            if pcs is not None:
                bands[k] = pcs
        postes[t] = names
        if bands:
            bandes[t] = bands
    return postes, bandes, touched


# ─── Les fichiers ───────────────────────────────────────────────────────────────────────────────────

def load_block_module(path):
    """radio_block.py exécuté sans l'importer (aucun .pyc) : son espace de noms."""
    with open(path, encoding='utf-8') as fh:
        src = fh.read()
    ns = {'__name__': 'radio_block_gen'}
    exec(compile(src, path, 'exec'), ns)
    return ns


def run(releve_path, reference_path, root=ROOT):
    """Écrit les deux tables et le bloc ; rend (postes, bandes, touched)."""
    rb_path = os.path.join(root, RADIO_BLOCK)
    cpe_path = os.path.join(root, CPE_MODULE)
    try:
        releve = read_releve_dcs.read(releve_path)
    except ValueError as e:
        fail(str(e))
    scope = scope_types(reference_path)
    with open(rb_path, encoding='utf-8', newline='') as fh:
        rb_src = fh.read()
    with open(cpe_path, encoding='utf-8', newline='') as fh:
        cpe_src = fh.read()
    m = TABLE_RE.search(rb_src)
    if not m or len(TABLE_RE.findall(rb_src)) != 1:
        fail('la table RADIO_POSTES est introuvable (ou en double) dans ' + RADIO_BLOCK)
    mb = BANDES_RE.search(cpe_src)
    if not mb or len(BANDES_RE.findall(cpe_src)) != 1:
        fail('l\'objet RADIO_BANDES est introuvable (ou en double) dans ' + CPE_MODULE)
    postes, bandes, touched = compute(releve, scope, parse_postes(m.group(2)), parse_bandes(mb.group(0)))

    new_rb = rb_src[:m.start(2)] + render_postes(postes) + rb_src[m.end(2):]
    new_cpe = cpe_src[:mb.start()] + render_bandes(bandes) + cpe_src[mb.end():]

    with open(rb_path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(new_rb)
    ns = load_block_module(rb_path)
    begin, end, block = ns['BLOCK_BEGIN'], ns['BLOCK_END'], ns['build_block']()
    if new_cpe.count(begin) != 1 or new_cpe.count(end) != 1:
        fail('les marqueurs du bloc radio sont absents (ou en double) dans ' + CPE_MODULE)
    i = new_cpe.index(begin)
    j = new_cpe.index(end) + len(end)
    if new_cpe[j:j + 1] != '\n':
        fail('le bloc radio de %s ne se termine pas par un saut de ligne' % CPE_MODULE)
    new_cpe = new_cpe[:i] + block + new_cpe[j + 1:]
    with open(cpe_path, 'w', encoding='utf-8', newline='') as fh:
        fh.write(new_cpe)
    return postes, bandes, touched


def main(argv):
    if len(argv) != 3:
        print(__doc__.split('Usage :')[1].split('Entrées :')[0].rstrip(), file=sys.stderr)
        return 2
    postes, bandes, touched = run(argv[1], argv[2])
    print('%d types touchés ; %d types avec postes, %d types avec bandes -> %s, %s'
          % (len(touched), len(postes), len(bandes), RADIO_BLOCK, CPE_MODULE))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
