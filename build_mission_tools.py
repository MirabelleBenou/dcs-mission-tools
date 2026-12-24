#!/usr/bin/env python3
"""
build_mission_tools.py — DCS Mission Tools
Produit dcs_mission_tools.html (fichier autonome, single-file : le shell, les quatre modules et les tuiles en base64).
APP_VERSION, ci-dessous, est la seule source du numéro de version : les modules n'en portent aucun.
Le build s'arrête, en code 1, si un module en porte un ou si une copie de bloc commun ou de table de données diffère.

Usage : python3 build_mission_tools.py
Sorties : ./dist/dcs_mission_tools.html

Sources modules (dans ./modules/) :
  modules/dcs_comm_plan_editor.html
  modules/dcs_ground_unit_swapper.html
  modules/dcs_weather_editor.html
  modules/dcs_loadout_editor.html

Sources images (à placer dans ./tiles/) :
  tiles/cp.webp  tiles/gu.webp  tiles/wx.webp  tiles/le.webp
"""

import base64
import json
import os
import re
import sys

from radio_block import build_block
from listes_block import build_block as build_listes_block, BLOCK_BEGIN as LISTES_BEGIN, BLOCK_END as LISTES_END
from messages_block import build_block as build_messages_block, BLOCK_BEGIN as MESSAGES_BEGIN, BLOCK_END as MESSAGES_END
from mobile_block import build_block as build_mobile_block, BLOCK_BEGIN as MOBILE_BEGIN, BLOCK_END as MOBILE_END
from brand_block import build_block as build_brand_block, BLOCK_BEGIN as BRAND_BEGIN, BLOCK_END as BRAND_END
from camp_block import build_block as build_camp_block, BLOCK_BEGIN as CAMP_BEGIN, BLOCK_END as CAMP_END
from credits_block import build_block as build_credits_block, BLOCK_BEGIN as CREDITS_BEGIN, BLOCK_END as CREDITS_END
from travail_block import build_block as build_travail_block, BLOCK_BEGIN as TRAVAIL_BEGIN, BLOCK_END as TRAVAIL_END
from icones_block import build_block as build_icones_block, BLOCK_BEGIN as ICONES_BEGIN, BLOCK_END as ICONES_END
from parser_block import build_block as build_parser_block, BLOCK_BEGIN as PARSER_BEGIN, BLOCK_END as PARSER_END
from pays_block import build_block as build_pays_block, BLOCK_BEGIN as PAYS_BEGIN, BLOCK_END as PAYS_END
from shell_only_block import build_block as build_shell_only_block, BLOCK_BEGIN as SHELL_ONLY_BEGIN, BLOCK_END as SHELL_ONLY_END

# ── Configuration ──────────────────────────────────────────────────────────────
APP_VERSION = '3.0.0'
DEV_BUILD   = 1   # rang de ce build depuis la release APP_VERSION ; remis à 0 pour faire une release
OUT_FILE    = 'dist/dcs_mission_tools.html'

# Pièces de la marque « Squadron Ready Room family » (copies telles quelles des fichiers maîtres), intégrées en données.
BRAND_DIR = 'assets/brand'
BRAND_FILES = (
    ('insignia',  'insigne-mission-tools.svg', 'image/svg+xml'),
    ('picto',     'pictogramme.svg',           'image/svg+xml'),
    ('favicon',   'favicon.ico',               'image/x-icon'),
)

MODULES = [
    {'id': 'cp', 'src': 'modules/dcs_comm_plan_editor.html',   'tile': 'tiles/cp.webp'},
    {'id': 'gu', 'src': 'modules/dcs_ground_unit_swapper.html', 'tile': 'tiles/gu.webp'},
    {'id': 'wx', 'src': 'modules/dcs_weather_editor.html',      'tile': 'tiles/wx.webp'},
    {'id': 'le', 'src': 'modules/dcs_loadout_editor.html',     'tile': 'tiles/le.webp'},
]

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))


def encode_file_b64(path):
    abs_path = os.path.join(SCRIPT_DIR, path)
    if not os.path.exists(abs_path):
        return None
    with open(abs_path, 'rb') as f:
        return base64.b64encode(f.read()).decode('ascii')


def encode_module_b64(path):
    abs_path = os.path.join(SCRIPT_DIR, path)
    if not os.path.exists(abs_path):
        return None
    with open(abs_path, 'r', encoding='utf-8') as fh:
        html = fh.read()
    return base64.b64encode(html.encode('utf-8')).decode('ascii')


# Garde : les modules ne portent aucun numéro de version (celui de la suite est APP_VERSION, ci-dessus).
_MODULE_VERSION_RES = (
    ('APP_VERSION', re.compile(r'\bAPP_VERSION\b')),
    ('class="header-version"', re.compile(r'class="header-version"')),
)


def check_modules_unversioned(modules):
    """Arrête le build si une source de module porte un numéro de version.

    Une source illisible, ou qui contient APP_VERSION ou class="header-version",
    arrête le build (message sur stderr, code de sortie 1) avant toute écriture.
    """
    for mod in modules:
        abs_path = os.path.join(SCRIPT_DIR, mod['src'])
        try:
            with open(abs_path, 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Source illisible : {mod["src"]} ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        for label, rx in _MODULE_VERSION_RES:
            if rx.search(html):
                print(f'  [ERREUR] {mod["src"]} : {label} présent — les modules ne portent aucun numéro de version (celui de la suite est APP_VERSION du build) — build arrêté', file=sys.stderr)
                sys.exit(1)
        print(f'  [OK] Version {mod["id"]} — aucun numéro dans {mod["src"]}')


WEAPON_NAMES_JSON = 'data/weapon_names.json'
WEAPON_NAMES_MODULE = 'modules/dcs_loadout_editor.html'
AIRCRAFT_LIMITS_JSON = 'data/aircraft_limits.json'
AIRCRAFT_MASSES_JSON = 'data/aircraft_masses.json'
AIRCRAFT_PYLONS_JSON = 'data/aircraft_pylons.json'
AIRCRAFT_VIEWS_JSON = 'data/aircraft_views.json'
COUNTRY_TYPES_JSON = 'data/country_types.json'
COUNTRY_VEHICLES_JSON = 'data/country_vehicles.json'
COUNTRY_VEHICLES_MODULE = 'modules/dcs_ground_unit_swapper.html'
LOADOUT_RULES_JSON = 'data/loadout_rules.json'
AIRPORT_NAMES_JSON = 'data/airport_names.json'
WEAPON_CATEGORIES_JSON = 'data/weapon_categories.json'

# Tables de données copiées en ligne dans le Loadout Editor : (libellé, fichier de référence, constante, marqueur)
INLINE_TABLES = (
    ('table des armes', WEAPON_NAMES_JSON, 'WEAPON_NAMES', 'WEAPON_NAMES'),
    ('table des limites des appareils', AIRCRAFT_LIMITS_JSON, 'AIRCRAFT_LIMITS', 'AIRCRAFT_LIMITS'),
    ('table des masses des appareils', AIRCRAFT_MASSES_JSON, 'AIRCRAFT_MASSES', 'AIRCRAFT_MASSES'),
    ('table des pylônes des appareils', AIRCRAFT_PYLONS_JSON, 'AIRCRAFT_PYLONS', 'AIRCRAFT_PYLONS'),
    ('table des vues des appareils', AIRCRAFT_VIEWS_JSON, 'AIRCRAFT_VIEWS', 'AIRCRAFT_VIEWS'),
    ('table des pays et de leurs types', COUNTRY_TYPES_JSON, 'COUNTRY_TYPES', 'COUNTRY_TYPES'),
    ('table des règles d\'emport du jeu', LOADOUT_RULES_JSON, 'PAYLOAD_GAME_RULES', 'PAYLOAD_GAME_RULES'),
    ('table des noms d\'aérodromes', AIRPORT_NAMES_JSON, 'AIRPORT_NAMES', 'AIRPORT_NAMES'),
    ('table des catégories d\'armes', WEAPON_CATEGORIES_JSON, 'WEAPON_CATEGORIES', 'WEAPON_CATEGORIES'),
)


def check_inline_tables():
    """Garde d'identité : chaque table en ligne dans le Loadout Editor (entre ses marqueurs BEGIN / END)
    doit être identique à son fichier de data/. Sinon le build s'arrête."""
    try:
        with open(os.path.join(SCRIPT_DIR, WEAPON_NAMES_MODULE), 'r', encoding='utf-8') as fh:
            html = fh.read()
    except OSError as exc:
        print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
        sys.exit(1)
    for label, json_path, const, marker in INLINE_TABLES:
        for edge in ('BEGIN', 'END'):
            n = html.count('/* ' + marker + ':' + edge + ' */')
            if n != 1:
                print(f'  [ERREUR] Le marqueur {marker}:{edge} figure {n} fois dans {WEAPON_NAMES_MODULE} (attendu : une fois) — build arrêté', file=sys.stderr)
                sys.exit(1)
        try:
            with open(os.path.join(SCRIPT_DIR, json_path), 'r', encoding='utf-8') as fh:
                ref = fh.read().rstrip('\n')
        except OSError as exc:
            print(f'  [ERREUR] La {label} est illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        rx = re.compile(
            r'/\* ' + marker + r':BEGIN \*/\nconst ' + const + r' = (.*?);\n/\* ' + marker + r':END \*/',
            re.DOTALL,
        )
        m = rx.search(html)
        if not m:
            print(f'  [ERREUR] Marqueurs {marker} introuvables dans {WEAPON_NAMES_MODULE} — build arrêté', file=sys.stderr)
            sys.exit(1)
        if m.group(1) != ref:
            print(f'  [ERREUR] La {label} de {WEAPON_NAMES_MODULE} diffère de {json_path} — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] {label[0].upper() + label[1:]} identique à {json_path}')
    check_views_generated()
    check_country_vehicles()


def render_country_vehicles():
    """Le texte de la table COUNTRY_VEHICLES du Ground Unit Swapper : data/country_vehicles.json (`types`, `countries`) plus `names`, le nom
    de data/country_types.json pour chaque id de `countries`. Même sérialisation que les autres tables en ligne : un véhicule par ligne,
    puis un pays par ligne, puis un nom par ligne ; sans saut de ligne final. Arrête le build (code 1) si un fichier est illisible ou
    si un pays de `countries` n'a pas de nom."""
    try:
        with open(os.path.join(SCRIPT_DIR, COUNTRY_VEHICLES_JSON), 'r', encoding='utf-8') as fh:
            veh = json.load(fh)
        with open(os.path.join(SCRIPT_DIR, COUNTRY_TYPES_JSON), 'r', encoding='utf-8') as fh:
            names = {k: v['name'] for k, v in json.load(fh)['countries'].items()}
        missing = [k for k in veh['countries'] if k not in names]
    except (OSError, ValueError, KeyError) as exc:
        print(f'  [ERREUR] La table des pays et de leurs véhicules est illisible ({exc}) — build arrêté', file=sys.stderr)
        sys.exit(1)
    if missing:
        print(f'  [ERREUR] Pays de {COUNTRY_VEHICLES_JSON} sans nom dans {COUNTRY_TYPES_JSON} : {", ".join(missing[:5])} — build arrêté', file=sys.stderr)
        sys.exit(1)
    j = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':'))
    return ('{"types":[\n' + ',\n'.join(j(x) for x in veh['types']) + '],\n"countries":{\n' +
            ',\n'.join('%s:%s' % (j(k), j(v)) for k, v in veh['countries'].items()) + '},\n"names":{\n' +
            ',\n'.join('%s:%s' % (j(k), j(names[k])) for k in veh['countries']) + '}}')


def check_country_vehicles():
    """Garde d'identité : la table COUNTRY_VEHICLES du Ground Unit Swapper (entre ses marqueurs BEGIN / END) doit être identique à la
    composition de data/country_vehicles.json et des noms de data/country_types.json (render_country_vehicles). Sinon le build s'arrête."""
    try:
        with open(os.path.join(SCRIPT_DIR, COUNTRY_VEHICLES_MODULE), 'r', encoding='utf-8') as fh:
            html = fh.read()
    except OSError as exc:
        print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
        sys.exit(1)
    for edge in ('BEGIN', 'END'):
        n = html.count('/* COUNTRY_VEHICLES:' + edge + ' */')
        if n != 1:
            print(f'  [ERREUR] Le marqueur COUNTRY_VEHICLES:{edge} figure {n} fois dans {COUNTRY_VEHICLES_MODULE} (attendu : une fois) — build arrêté', file=sys.stderr)
            sys.exit(1)
    m = re.search(r'/\* COUNTRY_VEHICLES:BEGIN \*/\nconst COUNTRY_VEHICLES = (.*?);\n/\* COUNTRY_VEHICLES:END \*/', html, re.DOTALL)
    if not m:
        print(f'  [ERREUR] Marqueurs COUNTRY_VEHICLES introuvables dans {COUNTRY_VEHICLES_MODULE} — build arrêté', file=sys.stderr)
        sys.exit(1)
    if m.group(1) != render_country_vehicles():
        print(f'  [ERREUR] La table COUNTRY_VEHICLES de {COUNTRY_VEHICLES_MODULE} diffère de {COUNTRY_VEHICLES_JSON} et des noms de {COUNTRY_TYPES_JSON} — build arrêté', file=sys.stderr)
        sys.exit(1)
    print(f'  [OK] Table COUNTRY_VEHICLES identique à data/ ({COUNTRY_VEHICLES_MODULE})')


def check_views_generated():
    """Garde de la table des vues : data/aircraft_views.json doit être la sortie de tools/gen_aircraft_views.py
    sur data/views/ (les .svg et stations.json). Sinon le build s'arrête."""
    import importlib.util
    try:
        spec = importlib.util.spec_from_file_location('gen_aircraft_views', os.path.join(SCRIPT_DIR, 'tools', 'gen_aircraft_views.py'))
        gen = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gen)
        expected = gen.build()
        with open(os.path.join(SCRIPT_DIR, AIRCRAFT_VIEWS_JSON), 'r', encoding='utf-8', newline='') as fh:
            actual = fh.read()
    except (OSError, SystemExit, ValueError) as exc:
        print(f'  [ERREUR] Table des vues : générateur ou fichier illisible ({exc}) — build arrêté', file=sys.stderr)
        sys.exit(1)
    if actual != expected:
        print(f'  [ERREUR] {AIRCRAFT_VIEWS_JSON} diffère de la sortie de tools/gen_aircraft_views.py sur data/views/ — build arrêté', file=sys.stderr)
        sys.exit(1)
    print(f'  [OK] {AIRCRAFT_VIEWS_JSON} identique à la sortie de tools/gen_aircraft_views.py')


RADIO_BLOCK_MODULE = 'modules/dcs_comm_plan_editor.html'


def check_radio_block():
    """Garde d'identité : le bloc des postes radio (radio_block.build_block()) doit figurer exactement une fois,
    tel quel, dans le Comm Plan Editor. Sinon le build s'arrête avant toute écriture."""
    try:
        with open(os.path.join(SCRIPT_DIR, RADIO_BLOCK_MODULE), 'r', encoding='utf-8') as fh:
            html = fh.read()
    except OSError as exc:
        print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
        sys.exit(1)
    if html.count(build_block()) != 1:
        print(f'  [ERREUR] Le bloc des postes radio de {RADIO_BLOCK_MODULE} diffère de radio_block.py '
              f'(attendu : une fois, à l\'identique) — build arrêté', file=sys.stderr)
        sys.exit(1)
    print(f'  [OK] Bloc des postes radio identique à radio_block.py ({RADIO_BLOCK_MODULE})')


# Définitions interdites hors du bloc : function tbm…/initListes, const|let|var|class TBM…/tbm…, affectation à TBM…/tbm…/initListes
LISTES_DEF_RE = re.compile(
    r'\bfunction\s*\*?\s*(?:tbm\w*|initListes)\b'
    r'|\b(?:const|let|var|class)\s+(?:TBM\w*|tbm\w*|initListes)\b'
    r'|(?<![.\w])(?:window\.)?(?:TBM\w*|tbm[A-Z]\w*|initListes)\s*=(?![=>])')


def check_listes_block():
    """Garde d'identité : le bloc des listes déroulantes (listes_block.build_block()) doit figurer exactement une fois,
    tel quel, dans chacun des quatre modules. Sinon le build s'arrête avant toute écriture."""
    block = build_listes_block()
    for mod in MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, mod['src']), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        if html.count(block) != 1:
            print(f'  [ERREUR] Le bloc des listes déroulantes de {mod["src"]} diffère de listes_block.py '
                  f'(attendu : une fois, à l\'identique) — build arrêté', file=sys.stderr)
            sys.exit(1)
        # Hors des marqueurs : chaque marqueur n'apparaît qu'une fois, et rien du bloc n'est (re)défini
        outside = html.replace(block, '', 1)
        if html.count(LISTES_BEGIN) != 1 or html.count(LISTES_END) != 1:
            print(f'  [ERREUR] Un marqueur du bloc des listes déroulantes figure plusieurs fois dans {mod["src"]} '
                  f'— build arrêté', file=sys.stderr)
            sys.exit(1)
        redef = LISTES_DEF_RE.search(outside)
        if redef:
            print(f'  [ERREUR] {mod["src"]} définit « {redef.group(0).strip()} » hors des marqueurs du bloc des listes '
                  f'déroulantes — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Bloc des listes déroulantes identique à listes_block.py ({mod["src"]})')


# Définitions interdites hors du bloc : function mtb…, const|let|var|class MTB…/mtb…, affectation à MTB…/mtb…
MESSAGES_DEF_RE = re.compile(
    r'\bfunction\s*\*?\s*(?:mtb|MTB)\w*'
    r'|\b(?:const|let|var|class)\s+(?:MTB|mtb)\w*'
    r'|(?<![.\w-])(?:window\.)?(?:MTB|mtb)\w*\s*=(?![=>])')


def check_messages_text(text, label):
    """Le bloc des messages (messages_block.build_block()) doit figurer exactement une fois, tel quel, dans `text`, et
    rien de mtb…/MTB… ne doit être défini hors de ses marqueurs. Rend le message d'erreur, ou None."""
    block = build_messages_block()
    if text.count(block) != 1:
        return (f'Le bloc des messages de {label} diffère de messages_block.py '
                f'(attendu : une fois, à l\'identique)')
    if text.count(MESSAGES_BEGIN) != 1 or text.count(MESSAGES_END) != 1:
        return f'Un marqueur du bloc des messages figure plusieurs fois dans {label}'
    # Les blocs de la pastille de camp (camp_block.py, window.mtbCampBadge) et des icônes (icones_block.py, window.mtbIcon et
    # window.mtbIconFill) ont chacun leur garde (check_camp_block, check_icones_block).
    redef = MESSAGES_DEF_RE.search(text.replace(block, '', 1).replace(build_camp_block(), '', 1).replace(build_icones_block(), '', 1))
    if redef:
        return f'{label} définit « {redef.group(0).strip()} » hors des marqueurs du bloc des messages'
    return None


def check_messages_block():
    """Garde d'identité : le bloc des messages doit figurer exactement une fois, tel quel, dans chacun des quatre
    modules. Sinon le build s'arrête avant toute écriture."""
    for mod in MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, mod['src']), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        err = check_messages_text(html, mod['src'])
        if err:
            print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Bloc des messages identique à messages_block.py ({mod["src"]})')


# Définitions interdites hors du bloc du téléphone : function mph…, const|let|var|class MPH…/mph…, affectation à MPH…/mph…
MOBILE_DEF_RE = re.compile(
    r'\bfunction\s*\*?\s*(?:mph|MPH)\w*'
    r'|\b(?:const|let|var|class)\s+(?:MPH|mph)\w*'
    r'|(?<![.\w-])(?:window\.)?(?:MPH|mph)\w*\s*=(?![=>])')


def check_mobile_text(text, label):
    """Le bloc du téléphone (mobile_block.build_block()) doit figurer exactement une fois, tel quel, dans `text`, et
    rien de mph…/MPH… ne doit être défini hors de ses marqueurs. Rend le message d'erreur, ou None."""
    block = build_mobile_block()
    if text.count(block) != 1:
        return (f'Le bloc du téléphone de {label} diffère de mobile_block.py '
                f'(attendu : une fois, à l\'identique)')
    if text.count(MOBILE_BEGIN) != 1 or text.count(MOBILE_END) != 1:
        return f'Un marqueur du bloc du téléphone figure plusieurs fois dans {label}'
    redef = MOBILE_DEF_RE.search(text.replace(block, '', 1))
    if redef:
        return f'{label} définit « {redef.group(0).strip()} » hors des marqueurs du bloc du téléphone'
    return None


def check_mobile_block():
    """Garde d'identité : le bloc du téléphone doit figurer exactement une fois, tel quel, dans chacun des quatre modules.
    Sinon le build s'arrête avant toute écriture."""
    for mod in MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, mod['src']), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        err = check_mobile_text(html, mod['src'])
        if err:
            print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Bloc du téléphone identique à mobile_block.py ({mod["src"]})')


def check_brand_text(text, label):
    """Le bloc de la marque (brand_block.build_block()) doit figurer exactement une fois, tel quel, dans `text`.
    Rend le message d'erreur, ou None."""
    try:
        block = build_brand_block()
    except Exception as exc:
        return f'Le bloc de la marque ne se construit pas ({exc})'
    if text.count(block) != 1 or text.count(BRAND_BEGIN) != 1 or text.count(BRAND_END) != 1:
        return (f'Le bloc de la marque de {label} diffère de brand_block.py '
                f'(attendu : une fois, à l\'identique)')
    return None


def check_brand_block():
    """Garde d'identité : le bloc de la marque doit figurer exactement une fois, tel quel, dans chacun des quatre modules.
    Sinon le build s'arrête avant toute écriture."""
    for mod in MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, mod['src']), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        err = check_brand_text(html, mod['src'])
        if err:
            print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Bloc de la marque identique à brand_block.py ({mod["src"]})')


def check_credits_text(text, label):
    """Le bloc des crédits (credits_block.build_block()) doit figurer exactement une fois, tel quel, dans `text`.
    Rend le message d'erreur, ou None."""
    block = build_credits_block()
    if text.count(block) != 1 or text.count(CREDITS_BEGIN) != 1 or text.count(CREDITS_END) != 1:
        return (f'Le bloc des crédits de {label} diffère de credits_block.py '
                f'(attendu : une fois, à l\'identique)')
    return None


def check_credits_block():
    """Garde d'identité : le bloc des crédits doit figurer exactement une fois, tel quel, dans chacun des quatre modules.
    Sinon le build s'arrête avant toute écriture."""
    for mod in MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, mod['src']), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        err = check_credits_text(html, mod['src'])
        if err:
            print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Bloc des crédits identique à credits_block.py ({mod["src"]})')


# Les modules qui portent le bloc de la pastille de camp (camp_block.py).
CAMP_BLOCK_MODULES = ('modules/dcs_comm_plan_editor.html', 'modules/dcs_ground_unit_swapper.html',
                      'modules/dcs_loadout_editor.html')


def check_camp_text(text, label):
    """Le bloc de la pastille de camp (camp_block.build_block()) doit figurer exactement une fois, tel quel, dans `text`.
    Rend le message d'erreur, ou None."""
    try:
        block = build_camp_block()
    except Exception as exc:
        return f'Le bloc de la pastille de camp ne se construit pas ({exc})'
    if text.count(block) != 1 or text.count(CAMP_BEGIN) != 1 or text.count(CAMP_END) != 1:
        return (f'Le bloc de la pastille de camp de {label} diffère de camp_block.py '
                f'(attendu : une fois, à l\'identique)')
    return None


def check_camp_block():
    """Garde d'identité : le bloc de la pastille de camp doit figurer exactement une fois, tel quel, dans chacun des trois modules
    qui montrent un camp. Sinon le build s'arrête avant toute écriture."""
    for src in CAMP_BLOCK_MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, src), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        err = check_camp_text(html, src)
        if err:
            print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Bloc de la pastille de camp identique à camp_block.py ({src})')


# Les modules qui portent le bloc de la mission de travail (travail_block.py) : les quatre outils, pas le shell.
TRAVAIL_BLOCK_MODULES = ('modules/dcs_comm_plan_editor.html', 'modules/dcs_ground_unit_swapper.html',
                         'modules/dcs_loadout_editor.html', 'modules/dcs_weather_editor.html')


def check_travail_block():
    """Garde d'identité : le bloc de la mission de travail doit figurer exactement une fois, tel quel, dans chacun des quatre
    modules. Sinon le build s'arrête avant toute écriture."""
    block = build_travail_block()
    for src in TRAVAIL_BLOCK_MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, src), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        if html.count(block) != 1 or html.count(TRAVAIL_BEGIN) != 1 or html.count(TRAVAIL_END) != 1:
            print(f'  [ERREUR] Le bloc de la mission de travail de {src} diffère de travail_block.py '
                  f'(attendu : une fois, à l\'identique) — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Bloc de la mission de travail identique à travail_block.py ({src})')


# Les modules qui portent le bloc des icônes (icones_block.py) ; le shell construit le porte aussi (check_icones_text dans main()).
ICONES_BLOCK_MODULES = ('modules/dcs_comm_plan_editor.html', 'modules/dcs_ground_unit_swapper.html',
                        'modules/dcs_loadout_editor.html', 'modules/dcs_weather_editor.html')


def check_icones_text(text, label):
    """Le bloc des icônes (icones_block.build_block()) doit figurer exactement une fois, tel quel, dans `text`, dans un <script>
    à lui, juste avant le <script> qui porte le bloc des messages. Rend le message d'erreur, ou None."""
    try:
        block = build_icones_block()
    except Exception as exc:
        return f'Le bloc des icônes ne se construit pas ({exc})'
    if text.count(block) != 1 or text.count(ICONES_BEGIN) != 1 or text.count(ICONES_END) != 1:
        return (f'Le bloc des icônes de {label} diffère de icones_block.py '
                f'(attendu : une fois, à l\'identique)')
    at = text.index(block)
    if not text[:at].endswith('<script>\n') or not text[at + len(block):].startswith('</script>'):
        return f'Le bloc des icônes de {label} n\'est pas dans un <script> à lui'
    if MESSAGES_BEGIN in text and text.index(MESSAGES_BEGIN) < at:
        return f'Le bloc des icônes de {label} doit précéder le bloc des messages'
    return None


def check_icones_block():
    """Garde d'identité : le bloc des icônes doit figurer exactement une fois, tel quel, dans chacun des quatre modules.
    Sinon le build s'arrête avant toute écriture."""
    for src in ICONES_BLOCK_MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, src), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        err = check_icones_text(html, src)
        if err:
            print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Bloc des icônes identique à icones_block.py ({src})')


# Définitions interdites hors du bloc : function retokenizeSafety, const|let|var retokenizeSafety, affectation à retokenizeSafety
# (retokenizeSafety = …, window.|globalThis.|self.retokenizeSafety = …, et les affectations composées +=, ||=, &&=, ??= …),
# const|let|var|class DCS_PARSER, affectation à DCS_PARSER, et toute propriété de DCS_PARSER réaffectée (DCS_PARSER.parse = …,
# DCS_PARSER['parse'] = …, DCS_PARSER.parse ||= …, Object.assign / Object.defineProperty / Object.defineProperties sur DCS_PARSER).
# Une lecture ou un appel (DCS_PARSER.parse(…), x === DCS_PARSER.parse) reste permis.
_GLOBAL_NAME = r'(?:window|globalThis|self)'
_GLOBAL = r'(?:' + _GLOBAL_NAME + r'\s*\.\s*)'
_ASSIGN = r'\s*(?:\*\*|<<|>>>|>>|\|\||&&|\?\?|[-+*/%&|^])?=(?![=>])'
PARSER_DEF_RE = re.compile(
    r'\bfunction\s*\*?\s*retokenizeSafety\b'
    r'|\b(?:const|let|var)\s+retokenizeSafety\b'
    r'|(?<![.\w])' + _GLOBAL + r'?retokenizeSafety' + _ASSIGN +
    r'|\b(?:const|let|var|class)\s+DCS_PARSER\b'
    r'|(?<![.\w])' + _GLOBAL + r'?DCS_PARSER' + _ASSIGN +
    r'|\bDCS_PARSER\s*\.\s*\w+' + _ASSIGN +
    r'|\bDCS_PARSER\s*\[[^\]\n]*\]' + _ASSIGN +
    r'|\bObject\s*\.\s*assign\s*\(\s*' + _GLOBAL + r'?DCS_PARSER\b'
    r'|\bObject\s*\.\s*define(?:Property|Properties)\s*\(\s*' + _GLOBAL + r'?DCS_PARSER\b'
    r'|\bObject\s*\.\s*define(?:Property|Properties)\s*\(\s*' + _GLOBAL_NAME + r'\s*,\s*[\'"`](?:DCS_PARSER|retokenizeSafety)\b')


_KEY_LANG_RE = re.compile(r"^const KEY_LANG = '([0-9A-Za-z_]+)'", re.MULTILINE)


def check_shell_only_block():
    """Garde d'identité : la garde du module seul (shell_only_block.build_block()) doit figurer exactement une fois, telle quelle,
    dans chacun des quatre modules, dans une balise <script data-lang-key="<KEY_LANG du module>">, premier élément du <body> (la page seule
    est peinte : posée dans le <head>, la garde arrêtait l'analyse avant le <body>, et rien ne se peignait). Sinon le build s'arrête avant toute écriture, en nommant le module."""
    block = build_shell_only_block()
    for mod in MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, mod['src']), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        if html.count(block) != 1:
            print(f'  [ERREUR] La garde du module seul de {mod["src"]} diffère de shell_only_block.py '
                  f'(attendu : une fois, à l\'identique) — build arrêté', file=sys.stderr)
            sys.exit(1)
        if html.count(SHELL_ONLY_BEGIN) != 1 or html.count(SHELL_ONLY_END) != 1:
            print(f'  [ERREUR] Un marqueur de la garde du module seul figure plusieurs fois dans {mod["src"]} '
                  f'— build arrêté', file=sys.stderr)
            sys.exit(1)
        key = _KEY_LANG_RE.search(html)
        if not key:
            print(f'  [ERREUR] KEY_LANG introuvable dans {mod["src"]} — build arrêté', file=sys.stderr)
            sys.exit(1)
        tag = f'<script data-lang-key="{key.group(1)}">\n{block}</script>'
        if html.count(tag) != 1:
            print(f'  [ERREUR] {mod["src"]} : la garde du module seul n\'est pas posée dans une balise '
                  f'<script data-lang-key="{key.group(1)}"> — build arrêté', file=sys.stderr)
            sys.exit(1)
        at = html.index(tag)
        head, head_end = html.find('<head>'), html.find('</head>')
        body = re.search(r'<body[^>]*>\s*', html)
        if head < 0 or head_end < head or '<script' in html[head:head_end]:
            print(f'  [ERREUR] {mod["src"]} : le <head> porte un script — build arrêté', file=sys.stderr)
            sys.exit(1)
        if not body or body.start() < head_end or body.end() != at:
            print(f'  [ERREUR] {mod["src"]} : la garde du module seul n\'est pas le premier élément du <body> '
                  f'— build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Garde du module seul identique à shell_only_block.py ({mod["src"]})')


def check_parser_block():
    """Garde d'identité : le bloc du parseur (parser_block.build_block()) doit figurer exactement une fois, tel quel, dans
    chacun des quatre modules, et ni DCS_PARSER (ni aucune de ses propriétés) ni retokenizeSafety ne doivent être définis ou
    réaffectés hors de ses marqueurs. Sinon le build s'arrête avant toute écriture, en nommant le module et la ligne."""
    block = build_parser_block()
    for mod in MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, mod['src']), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        if html.count(block) != 1:
            print(f'  [ERREUR] Le bloc du parseur de {mod["src"]} diffère de parser_block.py '
                  f'(attendu : une fois, à l\'identique) — build arrêté', file=sys.stderr)
            sys.exit(1)
        if html.count(PARSER_BEGIN) != 1 or html.count(PARSER_END) != 1:
            print(f'  [ERREUR] Un marqueur du bloc du parseur figure plusieurs fois dans {mod["src"]} '
                  f'— build arrêté', file=sys.stderr)
            sys.exit(1)
        start = html.index(block)
        outside = html[:start] + html[start + len(block):]
        redef = PARSER_DEF_RE.search(outside)
        if redef:
            # la ligne du module (le bloc retiré compte pour ses propres lignes)
            at = redef.start()
            line = outside.count('\n', 0, at) + 1 + (block.count('\n') if at >= start else 0)
            print(f'  [ERREUR] {mod["src"]}, ligne {line} : « {redef.group(0).strip()} » hors des marqueurs du bloc du parseur '
                  f'— build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Bloc du parseur identique à parser_block.py ({mod["src"]})')


# Les modules qui portent le bloc du déplacement de pays (pays_block.py).
PAYS_BLOCK_MODULES = ('modules/dcs_loadout_editor.html', 'modules/dcs_ground_unit_swapper.html')
# Les fonctions que le bloc définit : aucune ne doit être définie, ni réaffectée, hors de ses marqueurs.
PAYS_FUNCTIONS = tuple(re.findall(r'^function\s+(\w+)\(', build_pays_block(), re.M))
_PAYS_NAMES = '(?:' + '|'.join(re.escape(n) for n in PAYS_FUNCTIONS) + ')'
# Définitions interdites hors du bloc, pour chaque fonction du bloc : function <nom>, const|let|var|class <nom>, déstructuration
# (const|let|var suivi de { ou [ dont le motif nomme la fonction), affectation (<nom> = …, window.|globalThis.|self.<nom> = …,
# window|globalThis|self["<nom>"] = …, et les affectations composées +=, ||=, &&=, ??= …). Une lecture ou un appel reste permis.
PAYS_DEF_RE = re.compile(
    r'\bfunction\s*\*?\s*' + _PAYS_NAMES + r'\b'
    r'|\b(?:const|let|var|class)\s+' + _PAYS_NAMES + r'\b'
    r'|\b(?:const|let|var)\s*[{\[][^}\]]*?(?<![.\w])' + _PAYS_NAMES + r'\b'
    r'|(?<![.\w-])' + _GLOBAL + r'?' + _PAYS_NAMES + _ASSIGN +
    r'|(?<![.\w])' + _GLOBAL_NAME + r'\s*\[\s*[\'"`]' + _PAYS_NAMES + r'[\'"`]\s*\]' + _ASSIGN)


def check_pays_block():
    """Garde d'identité : le bloc du déplacement de pays (pays_block.build_block()) doit figurer exactement une fois, tel quel, dans
    chacun des modules de PAYS_BLOCK_MODULES, et aucune de ses fonctions ne doit être définie hors de ses marqueurs. Sinon le build
    s'arrête avant toute écriture, en nommant le module et la ligne."""
    block = build_pays_block()
    for src in PAYS_BLOCK_MODULES:
        try:
            with open(os.path.join(SCRIPT_DIR, src), 'r', encoding='utf-8') as fh:
                html = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Module illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        if html.count(block) != 1:
            print(f'  [ERREUR] Le bloc du déplacement de pays de {src} diffère de pays_block.py '
                  f'(attendu : une fois, à l\'identique) — build arrêté', file=sys.stderr)
            sys.exit(1)
        if html.count(PAYS_BEGIN) != 1 or html.count(PAYS_END) != 1:
            print(f'  [ERREUR] Un marqueur du bloc du déplacement de pays figure plusieurs fois dans {src} '
                  f'— build arrêté', file=sys.stderr)
            sys.exit(1)
        start = html.index(block)
        outside = html[:start] + html[start + len(block):]
        redef = PAYS_DEF_RE.search(outside)
        if redef:
            at = redef.start()
            line = outside.count('\n', 0, at) + 1 + (block.count('\n') if at >= start else 0)
            print(f'  [ERREUR] {src}, ligne {line} : « {redef.group(0).strip()} » hors des marqueurs du bloc du déplacement de pays '
                  f'— build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Bloc du déplacement de pays identique à pays_block.py ({src})')


# ── Les paliers de largeur (I1) ──────────────────────────────────────────────────────────────────────────────────────────
# Quatre paliers pour toute la suite : compact (< 720 px), intermédiaire (720 à 1 023 px ; en portrait jusqu'à 1 079 px), large (1 024 à
# 1 599 px), grand écran (≥ 1 600 px). Une largeur de requête ne peut donc valoir que 719, 720, 1023, 1079 ou 1600 px.
# Seule exception, les conditions `@container canaux (…)` : le nombre de colonnes suit la largeur de la carte, ce n'est pas un palier d'écran.
PALIERS_PX = (719, 720, 1023, 1079, 1600)
PALIERS_WIDTH_RE = re.compile(r'\(\s*(?:max|min)-width\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*px\s*\)')
PALIERS_CANAUX_RE = re.compile(r'@container\s+canaux\s+(?:\(\s*(?:max|min)-width\s*:\s*[0-9]+(?:\.[0-9]+)?\s*px\s*\)(?:\s*\b(?:and|or)\b\s*)?)+')
PALIERS_INNERWIDTH_RE = re.compile(r'(?:\binnerWidth\s*[<>]=?\s*-?[0-9][0-9.]*)|(?:[0-9][0-9.]*\s*[<>]=?\s*(?:window\.)?\binnerWidth\b)')


def check_paliers_text(text, label, skip=None):
    """Chaque `(max-width: Npx)` ou `(min-width: Npx)` de `text` (requête @media ou chaîne de matchMedia) doit valoir 719, 720, 1023,
    1079 ou 1600 ; aucune comparaison de innerWidth à un nombre (les égalités `=== m.w0` des listes restent). `skip` : (début, fin) d'un
    passage à ne pas lire (les modules encodés du shell). Rend le message d'erreur (fichier et ligne), ou None."""
    def line_of(i):
        return text.count('\n', 0, i) + 1
    def skipped(i):
        return skip is not None and skip[0] <= i < skip[1]
    canaux = [m.span() for m in PALIERS_CANAUX_RE.finditer(text)]
    for m in PALIERS_WIDTH_RE.finditer(text):
        if skipped(m.start()) or any(a <= m.start() < b for a, b in canaux):
            continue
        if float(m.group(1)) not in PALIERS_PX:
            return (f'{label}, ligne {line_of(m.start())} : « {m.group(0)} » n\'est pas une largeur de palier '
                    f'(seuls 719, 720, 1023, 1079 et 1600 px sont permis)')
    for m in PALIERS_INNERWIDTH_RE.finditer(text):
        if skipped(m.start()):
            continue
        return (f'{label}, ligne {line_of(m.start())} : « {m.group(0)} » compare innerWidth à un nombre '
                f'(une largeur se lit par matchMedia, sur un palier)')
    return None


def check_paliers():
    """Garde des paliers : les quatre modules et les blocs communs (*_block.py) ne portent que les largeurs des quatre paliers
    (le shell construit est gardé de même dans main()). Sinon le build s'arrête avant toute écriture."""
    files = [mod['src'] for mod in MODULES] + sorted(f for f in os.listdir(SCRIPT_DIR) if f.endswith('_block.py'))
    for name in files:
        try:
            with open(os.path.join(SCRIPT_DIR, name), 'r', encoding='utf-8') as fh:
                text = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] {name} illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        err = check_paliers_text(text, name)
        if err:
            print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Largeurs de requête : les quatre paliers seulement ({name})')


# ── La typographie (I3, I4) ──────────────────────────────────────────────────────────────────────────────────────────────
# Sept tailles pour toute la suite, par jetons ; aucune italique (aucune n'est embarquée) ; Oswald et Roboto Mono, jamais la police du
# système. Le module seul (shell_only_block.py et ses copies) n'a aucun style : il est hors de la garde.
TYPO_JETONS = '--fs-xs: 12px; --fs-sm: 13px; --fs-md: 14px; --fs-base: 16px; --fs-lg: 18px; --fs-xl: 24px; --fs-xxl: 40px;'
TYPO_REFUS = (
    (re.compile(r'(?<![\w-])font(?:-size)?\s*:\s*[^;\'"{}\n]*?(?<![\w.])[0-9]*\.?[0-9]+px'),
     'est une taille en dur (une taille prend un jeton --fs-…)'),
    (re.compile(r'font-style\s*:\s*italic'), 'est une italique (aucune italique n\'est embarquée)'),
    (re.compile(r'system-ui'), 'est la police du système (Oswald ou Roboto Mono seulement)'),
)
TYPO_JETON_RE = re.compile(r'--fs-[a-z]+\s*:')


def check_typo_text(text, label, first_line=1, root=False):
    """Refuse dans `text` une taille de police en px, une italique, system-ui, et toute ligne qui définit un jeton --fs-… sans être
    celle des sept jetons ; avec `root`, le premier :root doit porter cette ligne. Les copies du module seul ne sont pas lues.
    `first_line` : rang de la première ligne de `text` dans son fichier. Rend le message d'erreur (fichier et ligne), ou None."""
    start, end = text.find(SHELL_ONLY_BEGIN), text.find(SHELL_ONLY_END)
    if start >= 0 and end > start:
        text = text[:start] + '\n' * text.count('\n', start, end) + text[end:]
    def line_of(i):
        return first_line + text.count('\n', 0, i)
    for regex, why in TYPO_REFUS:
        m = regex.search(text)
        if m:
            return f'{label}, ligne {line_of(m.start())} : « {m.group(0)} » {why}'
    for m in TYPO_JETON_RE.finditer(text):
        a, b = text.rfind('\n', 0, m.start()) + 1, text.find('\n', m.start())
        if text[a:b if b >= 0 else len(text)].strip() != TYPO_JETONS:
            return f'{label}, ligne {line_of(m.start())} : la ligne des sept jetons de taille n\'est pas celle de la suite'
    if root:
        at = text.find(':root')
        close = text.find('}', text.find('{', at) + 1) if at >= 0 else -1
        # Dans le gabarit du shell (f-string), les accolades du CSS sont doublées : le premier « } » ferme bien le :root.
        lines = text[at:close].split('\n') if at >= 0 and close >= 0 else []
        if TYPO_JETONS not in [line.strip() for line in lines]:
            return f'{label}, ligne {line_of(max(at, 0))} : le :root ne porte pas la ligne des sept jetons de taille'
    return None


def check_typo():
    """Garde de la typographie : les quatre modules, les blocs communs (sauf shell_only_block.py) et le CSS du shell (le corps de
    build_html). Sinon le build s'arrête avant toute écriture."""
    modules = [mod['src'] for mod in MODULES]
    blocks = sorted(f for f in os.listdir(SCRIPT_DIR) if f.endswith('_block.py') and f != 'shell_only_block.py')
    for name in modules + blocks + [os.path.basename(__file__)]:
        try:
            with open(os.path.join(SCRIPT_DIR, name), 'r', encoding='utf-8') as fh:
                text = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] {name} illisible ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        label, first_line = name, 1
        if name == os.path.basename(__file__):
            start = text.index('\ndef build_html(') + 1
            label, first_line = f'{name} (le shell)', text.count('\n', 0, start) + 1
            text = text[start:text.index('\ndef ', start)]
        err = check_typo_text(text, label, first_line, root=name not in blocks)
        if err:
            print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
            sys.exit(1)
        print(f'  [OK] Typographie : l\'échelle, aucune italique, aucune police du système ({label})')


def build_module_html_js(modules):
    lines = ['const MODULE_HTML = {']
    for i, mod in enumerate(modules):
        b64 = encode_module_b64(mod['src'])
        if b64 is None:
            print(f'  [WARN] Source introuvable : {mod["src"]} — module {mod["id"]} désactivé', file=sys.stderr)
            b64 = ''
        comma = ',' if i < len(modules) - 1 else ''
        lines.append(f'  {mod["id"]}: "{b64}"{comma}')
        print(f'  [OK] Module {mod["id"]} — {len(b64)//1024} Ko base64 (UTF-8)')
    lines.append('};')
    return '\n'.join(lines)


def build_brand_uris():
    """Les trois pièces de la marque en URL data: ; une pièce absente ou illisible arrête le build (code 1), avant toute écriture."""
    uris = {}
    for key, name, mime in BRAND_FILES:
        rel = f'{BRAND_DIR}/{name}'
        try:
            with open(os.path.join(SCRIPT_DIR, rel), 'rb') as fh:
                raw = fh.read()
        except OSError as exc:
            print(f'  [ERREUR] Pièce de la marque illisible : {rel} ({exc}) — build arrêté', file=sys.stderr)
            sys.exit(1)
        if not raw:
            print(f'  [ERREUR] Pièce de la marque vide : {rel} — build arrêté', file=sys.stderr)
            sys.exit(1)
        uris[key] = f'data:{mime};base64,{base64.b64encode(raw).decode("ascii")}'
        print(f'  [OK] Marque {name} — {len(raw)} octets')
    return uris


def build_tile_uris(modules):
    uris = {}
    for mod in modules:
        b64 = encode_file_b64(mod['tile'])
        if b64 is None:
            print(f'  [WARN] Image tuile introuvable : {mod["tile"]} — placeholder utilisé', file=sys.stderr)
            uris[mod['id']] = ''
        else:
            uris[mod['id']] = f'data:image/webp;base64,{b64}'
            print(f'  [OK] Tuile {mod["id"]} — {len(b64)//1024} Ko base64')
    return uris


def build_html(module_html_js, tile_uris, brand_uris):

    brand_insignia = brand_uris['insignia']
    brand_picto = brand_uris['picto']
    brand_favicon = brand_uris['favicon']

    tile_cp = tile_uris.get('cp', '')
    tile_gu = tile_uris.get('gu', '')
    tile_wx = tile_uris.get('wx', '')
    tile_le = tile_uris.get('le', '')

    messages_block = build_messages_block()
    icones_block = build_icones_block()
    credits_block = build_credits_block()

    return f'''<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>DCS Mission Tools</title>
  <link rel="icon" type="image/x-icon" sizes="16x16 32x32 48x48" href="{brand_favicon}">
  <link rel="icon" type="image/svg+xml" href="{brand_picto}">
  <style>
    /* ── Palette Mission Suite (DESIGN_DCS_Mission_Suite.md §2) ── */
    :root {{
      --bg:           #1A1A1A;
      --surface:      #272727;
      --surface-2:    #2A2A2A;
      --surface-3:    #303030;
      --border:       #3C3C3C;
      --text:         #E6E3DA;
      --text-2:       #CACACA;
      --text-dim:     #9E9E9E;

      --amber:        #FFB000;
      --amber-dim:    rgba(255,176,0,0.15);
      --amber-glow:   rgba(255,176,0,0.25);
      --olive:        #9CAE5A;
      --olive-dim:    #6B7A3F;
      --olive-glow:   rgba(156,174,90,0.25);
      --cyan:         #5AB8C9;
      --cyan-dim:     rgba(90,184,201,0.15);
      --cyan-glow:    rgba(90,184,201,0.25);

      --warn:         #FF8C00;
      --error:        #FF8A7A;
      --success:      #4CAF50;

      --fam-armor:    #C9A66B;
      --fam-arti:     #B87C5A;
      --fam-sam:      #7D9CB8;
      --fam-radar:    #9C7DB8;
      --fam-aaa:      #B85A7D;
      --fam-logi:     #7DB89C;
      --fam-inf:      #B8B05A;
      --fam-infra:    #8A8A8A;
      --fam-unknown:  #5A5A5A;

      --font-ui:   "Oswald", "Arial Narrow", sans-serif;
      --fs-xs: 12px; --fs-sm: 13px; --fs-md: 14px; --fs-base: 16px; --fs-lg: 18px; --fs-xl: 24px; --fs-xxl: 40px;
      --font-mono: "Roboto Mono", "Courier New", monospace;

      /* Accent shell M·T */
      --accent:        #C9A64A;
      --mt-accent:     #C9A64A;
      --mt-accent-dim: rgba(201,166,74,0.15);
      --mt-accent-glow:rgba(201,166,74,0.25);

      /* ── Hauteur wf-bar (compense le recouvrement fixed) ── */
      --wf-bar-h: 64px;
    }}

    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html {{ scroll-behavior: smooth; height: 100%; }}
    body {{
      background: var(--bg);
      color: var(--text);
      font-family: var(--font-ui);
      font-size: var(--fs-base);
      line-height: 1.5;
      height: 100%;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}

    /* ── Header ── */
    #app-header {{
      background: var(--surface);
      border-bottom: 2px solid var(--mt-accent);
      padding: 10px 20px;
      display: flex;
      align-items: center;
      gap: 16px;
      position: sticky;
      top: 0;
      z-index: 100;
      flex-shrink: 0;
    }}
    .header-logo {{
      font-family: var(--font-mono);
      font-size: var(--fs-base);
      font-weight: 700;
      color: var(--mt-accent);
      letter-spacing: 0.05em;
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    .header-picto {{ flex: 0 0 auto; }}
    .header-title {{
      font-size: var(--fs-base);
      font-weight: 600;
      color: var(--text);
    }}
    .header-right {{
      margin-left: auto;
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    #btn-lang {{
      background: transparent;
      border: 1px solid var(--border);
      border-radius: 3px;
      padding: 3px 7px;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 5px;
      font-family: var(--font-mono);
      font-size: var(--fs-xs);
      color: var(--text-dim);
      transition: border-color 0.15s, color 0.15s;
    }}
    #btn-lang:hover {{
      border-color: var(--mt-accent);
      color: var(--mt-accent);
    }}
    #btn-lang svg {{ width: 18px; height: 12px; border-radius: 1px; display: block; }}

    /* En vue module : header shell masqué entièrement */
    #app-header.module-active {{ display: none; }}

    /* ── Shell main ── */
    #shell-main {{
      flex: 1;
      min-height: 0;
      display: flex;
      flex-direction: column;
      overflow: hidden;
      position: relative;
    }}

    /* ══ LANDING ══ */
    #landing {{
      flex: 1;
      min-height: 0;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      padding: 40px 24px;
      /* Compenser le recouvrement de #wf-bar (fixed, hors flux) */
      padding-bottom: calc(40px + var(--wf-bar-h));
      gap: 0;
      position: relative;
      background:
        repeating-linear-gradient(
          -35deg,
          transparent,
          transparent 40px,
          rgba(255,255,255,0.012) 40px,
          rgba(255,255,255,0.012) 41px
        ),
        var(--bg);
    }}
    #landing::after {{
      content: '';
      position: fixed;
      inset: 0;
      background: radial-gradient(ellipse at center, transparent 60%, rgba(0,0,0,0.18));
      pointer-events: none;
      z-index: 0;
    }}
    #landing > * {{ position: relative; z-index: 1; }}

    /* Overlay drag-over */
    #landing.drag-over::before {{
      content: '';
      position: fixed;
      inset: 0;
      border: 3px dashed var(--mt-accent);
      background: rgba(201,166,74,0.07);
      z-index: 200;
      pointer-events: none;
    }}

    /* Wrapper centré */
    .landing-inner {{
      max-width: 1300px;
      margin: 0 auto;
      width: 100%;
      display: flex;
      flex-direction: column;
      gap: 28px;
    }}
    /* Grand écran : l'accueil s'élargit à 1 760 px (quatre outils de front) */
    @media (min-width: 1600px) {{
      .landing-inner {{ max-width: 1760px; }}
    }}

    #landing-insignia {{
      display: block;
      margin: 0 auto 18px;
      width: 128px;
      height: 128px;
      object-fit: contain;
      filter: drop-shadow(0 4px 10px rgba(0,0,0,.5));
    }}
    .landing-tagline {{
      text-align: center;
      color: #BFBFBF;
      font-family: var(--font-ui);
      font-size: var(--fs-md);
      letter-spacing: 0.15em;
      text-transform: uppercase;
    }}
    #credits {{
      margin-top: -4px;
      max-width: 100%;
      text-align: center;
      font-size: var(--fs-sm);
      color: var(--text-dim);
      overflow-wrap: anywhere;
    }}
    #credits .credits-signature {{
      text-align: center;
      font: 500 var(--fs-sm) var(--font-ui);
      letter-spacing: 2.5px;
      text-transform: uppercase;
      color: #C9A64A;
      margin: 0 0 10px;
    }}
    #credits .credits-signature img {{ vertical-align: -4px; margin-right: 8px; }}
    .section-title {{
      font-family: var(--font-ui);
      font-size: var(--fs-md);
      letter-spacing: 0.2em;
      text-transform: uppercase;
      color: #CFCFCF;
      border-bottom: 1px solid #3C3C3C;
      padding-bottom: 6px;
      margin-bottom: 0;
    }}

    /* ── Grille cartes ── */
    #cards-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      justify-content: center;
      gap: 20px;
      perspective: 1500px;
    }}

    /* ── Carte module ── */
    .module-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 4px;
      padding: 0;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      position: relative;
      overflow: hidden;
      transform-style: preserve-3d;
      transform: rotateX(9deg) rotateY(-13deg);
      transition: transform .32s cubic-bezier(.2,.75,.2,1),
                  box-shadow .32s,
                  border-color .32s;
      outline: none;
      box-shadow: inset 0 1px 0 rgba(255,255,255,0.05);
    }}
    .module-card:focus-visible {{
      outline: 2px solid var(--mt-accent);
      outline-offset: 2px;
    }}
    .module-card:hover {{
      transform: rotateX(0) rotateY(0) translateY(-12px) scale(1.06);
      border-color: var(--card-accent);
      box-shadow: 0 18px 50px var(--card-glow);
      z-index: 5;
    }}

    /* Crochets HUD */
    .br {{
      position: absolute;
      width: 13px;
      height: 13px;
      border-color: var(--card-accent);
      opacity: .22;
      transition: opacity .32s;
      z-index: 2;
    }}
    .module-card:hover .br {{ opacity: 1; }}
    .br.tl  {{ top:7px;    left:7px;  border-top:2px solid; border-left:2px solid; }}
    .br.tr  {{ top:7px;    right:7px; border-top:2px solid; border-right:2px solid; }}
    .br.bl  {{ bottom:7px; left:7px;  border-bottom:2px solid; border-left:2px solid; }}
    .br.brr {{ bottom:7px; right:7px; border-bottom:2px solid; border-right:2px solid; }}

    /* Tuile image */
    .card-tile {{
      height: 148px;
      overflow: hidden;
      border-bottom: 1px solid var(--border);
      flex-shrink: 0;
      position: relative;
    }}
    .card-tile img {{
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
      transition: transform .32s cubic-bezier(.2,.75,.2,1), filter .32s;
    }}
    .module-card:hover .card-tile img {{
      transform: scale(1.05);
      filter: brightness(1.08);
    }}
    .card-tile.no-img {{
      background: var(--surface-2);
      display: flex;
      align-items: center;
      justify-content: center;
      font-family: var(--font-mono);
      font-size: var(--fs-xl);
      font-weight: 700;
      color: var(--card-accent, var(--text-dim));
      opacity: 0.4;
    }}

    /* Corps de carte */
    .card-body {{
      padding: 14px 16px 16px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }}
    .card-header-row {{
      display: flex;
      align-items: center;
      gap: 10px;
    }}
    .card-logo {{
      font-family: var(--font-mono);
      font-size: var(--fs-md);
      font-weight: 700;
      color: var(--card-accent, var(--text-dim));
      letter-spacing: 0.05em;
      flex-shrink: 0;
      background: var(--card-accent-dim, var(--surface-2));
      padding: 3px 6px;
      border-radius: 3px;
    }}
    .card-name {{
      font-size: var(--fs-lg);
      font-weight: 600;
      color: #F2F2F2;
    }}
    .card-descriptor {{
      font-size: var(--fs-md);
      color: var(--text-2);
      line-height: 1.5;
    }}
    .card-launch-hint {{
      display: flex;
      align-items: center;
      gap: 6px;
      font-family: var(--font-ui);
      font-size: var(--fs-sm);
      color: var(--card-accent, var(--text-dim));
      letter-spacing: 0.1em;
      text-transform: uppercase;
      opacity: 0;
      transition: opacity .15s;
    }}
    .module-card:hover .card-launch-hint {{ opacity: 1; }}
    .module-card:focus-visible .card-launch-hint {{ opacity: 1; }}

    /* ── Cartes fantômes ── */
    .module-card.ghost {{
      opacity: 0.42;
      cursor: default;
      pointer-events: none;
      border-style: dashed;
      transform: rotateX(9deg) rotateY(-13deg);
    }}
    .ghost-badge {{
      position: absolute;
      top: 10px;
      right: 10px;
      font-family: var(--font-ui);
      font-size: var(--fs-sm);
      letter-spacing: 0.1em;
      text-transform: uppercase;
      color: var(--text-dim);
      background: var(--surface-3);
      padding: 2px 6px;
      border-radius: 2px;
      border: 1px solid var(--border);
      z-index: 3;
    }}
    #ghost-grid {{
      display: grid;
      /* mêmes pistes (280 px minimum) que #cards-grid, en auto-fill : une carte fantôme garde la largeur d'une carte active */
      grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
      justify-content: center;
      gap: 20px;
      perspective: 1500px;
    }}

    /* ══ VUE MODULE ══ */
    #module-view {{
      display: none;
      flex: 1;
      min-height: 0;
      position: relative;
    }}
    #module-view.active {{
      display: flex;
      flex-direction: column;
    }}
    #module-view iframe {{
      flex: 1;
      min-height: 0;
      width: 100%;
      border: none;
      display: block;
    }}
    #module-loading {{
      position: absolute;
      inset: 0;
      display: flex;
      align-items: center;
      justify-content: center;
      background: var(--bg);
      font-family: var(--font-ui);
      font-size: var(--fs-sm);
      color: var(--text-dim);
      letter-spacing: 0.1em;
      pointer-events: none;
      z-index: 10;
    }}
    #module-loading.hidden {{ display: none; }}

    /* ══ BARRE FICHIER DE TRAVAIL ══
       Position fixed hors flux — zéro impact sur le layout landing/titre.
       Visible en landing uniquement (#wf-bar.in-module masqué). */
    #wf-bar {{
      position: fixed;
      left: 0; right: 0; bottom: 0;
      height: var(--wf-bar-h);
      z-index: 50;
      background: var(--surface);
      border-top: 1px solid var(--border);
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 0 20px;
    }}
    /* Masquer la wf-bar en vue module (le module gère sa propre barre de save) */
    #wf-bar.in-module {{ display: none; }}

    #wf-bar .wf-name {{ flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }}
    #wf-bar .wf-name-line {{ display: flex; align-items: baseline; gap: 12px; min-width: 0; }}
    #wf-bar .wf-label {{
      font-family: var(--font-ui);
      font-size: var(--fs-sm);
      letter-spacing: 0.12em;
      text-transform: uppercase;
      color: var(--text-dim);
      flex-shrink: 0;
    }}
    #wf-bar .wf-filename {{
      font-family: var(--font-mono);
      font-size: var(--fs-xs);
      color: var(--mt-accent);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      flex: 1;
      min-width: 0;
    }}
    #wf-bar .wf-filename.empty {{ color: var(--text-dim); }}
    #wf-recap {{ font-family: var(--font-ui); font-size: var(--fs-sm); color: var(--text-dim); line-height: 1.35; }}
    #wf-recap:empty {{ margin-top: -2px; }}   /* vide, il reste rendu (sa première annonce est lue) sans prendre de place */
    #wf-recap b {{ color: var(--mt-accent); font-weight: 600; }}
    #wf-bar > .wf-btn, #wf-btn-more {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      background: transparent;
      border: 1px solid var(--border);
      border-radius: 3px;
      padding: 4px 12px;
      font-family: var(--font-ui);
      font-size: var(--fs-sm);
      letter-spacing: 0.05em;
      color: var(--text-dim);
      cursor: pointer;
      flex-shrink: 0;
      transition: border-color 0.15s, color 0.15s;
      min-height: 44px;
    }}
    #wf-bar > .wf-btn:hover, #wf-btn-more:hover {{ border-color: var(--mt-accent); color: var(--mt-accent); }}
    #wf-bar > .wf-btn.primary {{ border-color: var(--mt-accent); color: var(--mt-accent); }}
    #wf-bar > .wf-btn.primary:hover {{ background: var(--mt-accent-dim); }}
    /* « Sauvegarder » : le seul bouton plein de l'écran (C-16) */
    #wf-bar > #wf-btn-save:not(:disabled) {{ background: var(--mt-accent); border-color: var(--mt-accent); color: #1A1A1A; font-weight: 600; }}
    #wf-bar > .wf-btn:disabled {{ opacity: 0.4; cursor: default; pointer-events: none; }}
    #wf-more {{ flex-shrink: 0; }}
    #wf-more[hidden] {{ display: none; }}
    #wf-btn-more {{ width: 44px; height: 44px; padding: 0; }}
    #wf-btn-more.mtb-menu-btn::after {{ content: none; }}
    #wf-more .mtb-menu > button {{ gap: 6px; }}

    /* ── Barre du fichier de travail sur deux rangées au palier compact : le nom passe à la ligne au lieu d'être coupé,
       les boutons sont sur leur propre rangée, à droite. Sa hauteur réelle est reportée dans --wf-bar-h (script). ── */
    @media (max-width: 719px) {{
      #wf-bar {{
        height: auto;
        flex-wrap: wrap;
        padding: 8px 12px;
        gap: 6px 12px;
      }}
      #wf-bar .wf-name {{ flex: 0 0 100%; }}
      #wf-bar .wf-filename {{
        flex: 1 1 0;
        overflow: visible;
        text-overflow: clip;
        white-space: normal;
        overflow-wrap: anywhere;
      }}
      #wf-bar > #wf-btn-save {{ margin-left: auto; }}
    }}

    /* ── Paliers : intermédiaire et compact (cartes à plat, sans perspective) ── */
    @media (max-width: 1023px), (orientation: portrait) and (max-width: 1079px) {{
      #cards-grid, #ghost-grid {{ perspective: none; }}
      .module-card, .module-card.ghost {{ transform: none; }}
    }}
    /* Palier intermédiaire : les outils (et les cartes de la feuille de route) deux par deux ; le compact garde ses lignes (plus bas). */
    @media (min-width: 720px) and (max-width: 1023px), (orientation: portrait) and (min-width: 720px) and (max-width: 1079px) {{
      #cards-grid, #ghost-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
    }}
    /* ── Palier compact ── */
    @media (max-width: 719px) {{
      #landing {{ padding: 20px 14px calc(20px + var(--wf-bar-h)); }}
      .landing-inner {{ gap: 20px; }}
      #landing-insignia {{ width: 96px; height: 96px; }}
      #credits {{ margin-top: 4px; }}
      /* Accueil compact : chaque outil (et chaque carte de la feuille de route) est une ligne — la vignette à gauche (76 px), puis le
         sigle et le nom, et la description sur deux lignes au plus ; l'indice de lancement ne s'affiche pas. */
      #cards-grid, #ghost-grid {{ grid-template-columns: 1fr; gap: 8px; }}
      .module-card {{ flex-direction: row; align-items: stretch; min-height: 76px; }}
      .module-card .card-tile {{ flex: 0 0 76px; width: 76px; height: auto; min-height: 76px; border-bottom: 0; border-right: 1px solid var(--border); }}
      .module-card .card-body {{ min-width: 0; justify-content: center; gap: 4px; padding: 10px 12px; }}
      .module-card .card-name {{ font-size: var(--fs-base); }}
      .module-card .card-descriptor {{ display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; font-size: var(--fs-sm); line-height: 1.35; }}
      .module-card .card-launch-hint {{ display: none; }}
    }}
    @media (hover: none) {{
      .module-card:hover {{ transform: none; }}
    }}
    /* Au doigt : les cartes à plat (perspective et inclinaison retirées), l'action « Ouvrir le module » toujours visible. */
    @media (hover: none), (pointer: coarse) {{
      #cards-grid {{ perspective: none; }}
      .module-card, .module-card.ghost, .module-card:hover {{ transform: none; }}
      .module-card:hover .card-tile img {{ transform: none; filter: none; }}
      .card-launch-hint {{ opacity: 1; }}
    }}
    #btn-lang {{ min-height: 44px; min-width: 44px; }}
  </style>
</head>
<body>

  <!-- HEADER -->
  <header id="app-header">
    <div class="header-logo"><img class="header-picto" src="{brand_picto}" alt="" width="26" height="26">M·T</div>
    <div class="header-title">DCS Mission Tools</div>
    <div class="header-right">
      <button id="btn-lang" onclick="toggleLang()" title="Switch language / Changer de langue" aria-label="Changer la langue">
        <!-- drapeau injecté par JS -->
      </button>
    </div>
  </header>

  <!-- ZONE PRINCIPALE -->
  <div id="shell-main">

    <div id="landing">
      <div class="landing-inner">
        <img id="landing-insignia" data-source="mt" src="{brand_insignia}" alt="Mission Tools" width="128" height="128">
        <div class="landing-tagline" data-i18n="tagline">DCS World · Mission Suite</div>

        <div>
          <div class="section-title" data-i18n="sectionModules">Outils disponibles</div>
        </div>
        <div id="cards-grid"></div>

        <div id="roadmap-section">
          <div>
            <div class="section-title" data-i18n="sectionRoadmap">Roadmap</div>
          </div>
          <div id="ghost-grid"></div>
        </div>

        <div id="credits">
          <div class="credits-signature" data-mtc><img src="{brand_picto}" alt="" width="18" height="18">Squadron Ready Room family</div>{version_credits_line()}
        </div>
      </div>
    </div>

    <div id="module-view">
      <div id="module-loading">CHARGEMENT…</div>
    </div>

  </div>

  <!-- BARRE FICHIER DE TRAVAIL (fixed, hors flux) -->
  <div id="wf-bar">
    <div class="wf-name">
      <div class="wf-name-line">
        <span class="wf-label" data-i18n="wf.label">Fichier de travail</span>
        <span class="wf-filename empty" id="wf-filename" data-i18n-empty="wf.none">Aucun fichier chargé</span>
      </div>
      <div id="wf-recap" aria-live="polite"></div>
    </div>
    <button class="wf-btn primary" id="wf-btn-load" data-i18n="wf.load">Charger .miz</button>
    <div class="mtb-menu-wrap" id="wf-more" hidden>
      <button type="button" class="mtb-menu-btn" id="wf-btn-more" aria-haspopup="menu" aria-expanded="false">⋯</button>
      <div class="mtb-menu" role="menu" hidden></div>
    </div>
    <button class="wf-btn" id="wf-btn-revert" disabled><span aria-hidden="true">↺</span><span data-i18n="wf.revert">Revenir à la mission d'origine</span></button>
    <button class="wf-btn" id="wf-btn-clear" disabled data-i18n="wf.clear">Vider</button>
    <button class="wf-btn" id="wf-btn-save" disabled><span class="mti-slot" data-mti="save"></span><span data-i18n="wf.save">Sauvegarder</span></button>
    <input type="file" id="wf-file-input" accept=".miz" style="display:none">
  </div>

  <script>
{icones_block}</script>

  <script>
{credits_block}</script>

  <script>
    /* ═══════════════════════════════════════════
       DCS MISSION TOOLS — Shell v{APP_VERSION}
       Build : build_mission_tools.py
    ═══════════════════════════════════════════ */
    const APP_VERSION = '{APP_VERSION}';

    /* ── Modules embarqués en base64 (injectés par build) ── */
    {module_html_js}

    /* ── Décodage UTF-8 correct (correctif mojibake) ───────── */
    function decodeModule(b64) {{
      var bin = atob(b64);
      var bytes = new Uint8Array(bin.length);
      for (var i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
      return new TextDecoder('utf-8').decode(bytes);
    }}

    /* ── Messages de la suite (messages_block.py, identique dans les quatre modules) ── */
    {messages_block}
    /* ── i18n FR/EN ────────────────────────────────────────── */
    const I18N = {{
      fr: {{
        tagline:        'DCS World · Mission Suite',
        landingEmblemAlt: 'Emblème de l\\'escadre',
        sectionModules: 'Outils disponibles',
        sectionRoadmap: 'Roadmap',
        back:           'Mission Tools',
        loading:        'CHARGEMENT',
        soon:           'À venir',
        launch:         'Ouvrir le module',
        'desc.cp': 'Éditeur de plan de communication — import/export .miz DCS.',
        'desc.gu': 'Remplacement de véhicules terrestres dans les missions .miz DCS.',
        'desc.wx': 'Édition des conditions météo dans les missions .miz DCS.',
        'desc.le': "Application en masse des emports et livrées d\'appareils (IA ou joueurs).",

        /* Fichier de travail */
        'wf.label': 'Fichier de travail',
        'wf.none':  'Aucun fichier chargé',
        'wf.load':  'Charger .miz',
        'wf.clear': 'Vider',

        /* Barre du fichier de travail et sauvegarde de la mission */
        'wf.save': 'Sauvegarder',
        'wf.revert': "Revenir à la mission d'origine",
        'wf.more': 'Plus d’actions',
        'wf.toSave.one': '{{n}} modification à sauvegarder',
        'wf.toSave.other': '{{n}} modifications à sauvegarder',
        'wf.inMission.one': '{{n}} déjà dans la mission',
        'wf.inMission.other': '{{n}} déjà dans la mission',
        'wf.saved.one': '{{file}} sauvegardé — {{n}} modification ({{recap}})',
        'wf.saved.other': '{{file}} sauvegardé — {{n}} modifications ({{recap}})',
        'wf.saveError': "La sauvegarde a échoué : rien n'a été téléchargé, vos modifications sont gardées.",
        'spinner.save': 'Préparation du fichier…',
        /* Questions avant de perdre des modifications à sauvegarder */
        'confirm.lost.one': '{{n}} modification non sauvegardée sera perdue.',
        'confirm.lost.other': '{{n}} modifications non sauvegardées seront perdues.',
        'confirm.lost.cancel': 'Garder',
        'confirm.load.title': 'Charger un autre .miz ?',
        'confirm.load.ok': 'Charger',
        'confirm.clear.title': 'Vider le fichier de travail ?',
        'confirm.clear.ok': 'Vider',
        'confirm.revert.title': "Revenir à la mission d'origine ?",
        'confirm.revert.ok': 'Revenir',
        /* Départ d'un outil avec une saisie refusée */
        'confirm.refused.title.one': 'Quitter sans cette valeur ?',
        'confirm.refused.title.other': 'Quitter sans ces {{n}} valeurs ?',
        'confirm.refused.text': '{{reason}} Vos autres modifications sont gardées dans la mission.',
        'confirm.refused.ok.one': 'Quitter sans elle',
        'confirm.refused.ok.other': 'Quitter sans elles',
        'confirm.refused.cancel': 'Rester',
        /* Fichier refusé (pas un .miz) ; nom du bouton de langue pour les lecteurs d'écran */
        'wf.notMiz': "Ce fichier n'est pas une mission DCS lisible (.miz). Choisissez un fichier enregistré par l'éditeur de mission.",
        'lang.aria': "Changer la langue",
      }},
      en: {{
        tagline:        'DCS World · Mission Suite',
        landingEmblemAlt: 'Wing emblem',
        sectionModules: 'Available tools',
        sectionRoadmap: 'Roadmap',
        back:           'Mission Tools',
        loading:        'LOADING',
        soon:           'Soon',
        launch:         'Open module',
        'desc.cp': 'Communication plan editor — .miz import/export for DCS.',
        'desc.gu': 'Ground vehicle replacement in DCS .miz missions.',
        'desc.wx': 'Weather conditions editor for DCS .miz missions.',
        'desc.le': 'Bulk-apply aircraft loadouts and liveries (AI or player).',

        /* Working file */
        'wf.label': 'Working file',
        'wf.none':  'No file loaded',
        'wf.load':  'Load .miz',
        'wf.clear': 'Clear',

        /* Working file bar and mission save */
        'wf.save': 'Save',
        'wf.revert': 'Back to the original mission',
        'wf.more': 'More actions',
        'wf.toSave.one': '{{n}} change to save',
        'wf.toSave.other': '{{n}} changes to save',
        'wf.inMission.one': '{{n}} already in the mission',
        'wf.inMission.other': '{{n}} already in the mission',
        'wf.saved.one': '{{file}} saved — {{n}} change ({{recap}})',
        'wf.saved.other': '{{file}} saved — {{n}} changes ({{recap}})',
        'wf.saveError': 'Saving failed: nothing was downloaded, your changes are kept.',
        'spinner.save': 'Preparing the file…',
        /* Questions before losing changes to save */
        'confirm.lost.one': '{{n}} unsaved change will be lost.',
        'confirm.lost.other': '{{n}} unsaved changes will be lost.',
        'confirm.lost.cancel': 'Keep',
        'confirm.load.title': 'Load another .miz?',
        'confirm.load.ok': 'Load',
        'confirm.clear.title': 'Clear the working file?',
        'confirm.clear.ok': 'Clear',
        'confirm.revert.title': 'Back to the original mission?',
        'confirm.revert.ok': 'Go back',
        /* Leaving a tool with a refused entry */
        'confirm.refused.title.one': 'Leave without this value?',
        'confirm.refused.title.other': 'Leave without these {{n}} values?',
        'confirm.refused.text': '{{reason}} Your other changes are kept in the mission.',
        'confirm.refused.ok.one': 'Leave without it',
        'confirm.refused.ok.other': 'Leave without them',
        'confirm.refused.cancel': 'Stay',
        /* Refused file (not a .miz); language button name for screen readers */
        'wf.notMiz': "This file is not a readable DCS mission (.miz). Pick a file saved by the Mission Editor.",
        'lang.aria': "Change language",
      }}
    }};

    const KEY_LANG = 'lang_v1';
    /* Une seule langue pour toute la suite : le shell et les trois modules écrivent
       ces cinq clés à chaque changement et se suivent par l\'évènement storage
       (les iframes srcdoc partagent l\'origine du shell). */
    const LANG_KEYS = ['lang_v1', 'cpe_lang_v1', 'gus_lang_v1', 'wx_lang_v1', 'le_lang_v1'];
    let CURRENT_LANG = 'fr';

    function persistLang(lang) {{
      LANG_KEYS.forEach(function(k) {{
        try {{ localStorage.setItem(k, lang); }} catch(e) {{}}
      }});
    }}

    function t(key) {{
      const d = I18N[CURRENT_LANG] || I18N.fr;
      if (key in d) return d[key];
      if (key in I18N.fr) return I18N.fr[key];
      return key;
    }}

    function initLang() {{
      try {{
        const stored = localStorage.getItem(KEY_LANG);
        if (stored === 'fr' || stored === 'en') {{ CURRENT_LANG = stored; return; }}
      }} catch(e) {{}}
      const nav = (navigator.language || 'fr').toLowerCase();
      CURRENT_LANG = nav.startsWith('fr') ? 'fr' : 'en';
    }}

    const FLAG_FR = '<svg viewBox="0 0 18 12" xmlns="http://www.w3.org/2000/svg"><rect width="6" height="12" fill="#002395"/><rect x="6" width="6" height="12" fill="#fff"/><rect x="12" width="6" height="12" fill="#ED2939"/></svg>';
    const FLAG_GB = '<svg viewBox="0 0 18 12" xmlns="http://www.w3.org/2000/svg"><rect width="18" height="12" fill="#012169"/><path d="M0,0 L18,12 M18,0 L0,12" stroke="#fff" stroke-width="2.4"/><path d="M0,0 L18,12 M18,0 L0,12" stroke="#C8102E" stroke-width="1.2"/><path d="M9,0 V12 M0,6 H18" stroke="#fff" stroke-width="3"/><path d="M9,0 V12 M0,6 H18" stroke="#C8102E" stroke-width="1.8"/></svg>';

    function updateFlagButton() {{
      const btn = document.getElementById('btn-lang');
      if (!btn) return;
      if (CURRENT_LANG === 'fr') {{
        btn.innerHTML = FLAG_GB;
        btn.title = 'Switch to English';
      }} else {{
        btn.innerHTML = FLAG_FR;
        btn.title = 'Passer en français';
      }}
    }}

    /* ── Insigne de l'accueil : celui de Mission Tools, ou l'emblème d'une escadre fourni par la config wing_config_v1 ──
       Lecture unique de wing_config_v1 au démarrage ; aucune écriture, aucun écouteur storage. */
    var emblemAltFallback = false;
    function refreshEmblemAlt() {{
      var img = document.getElementById('landing-insignia');
      if (img && emblemAltFallback && img.getAttribute('data-source') === 'wing') img.alt = t('landingEmblemAlt');
    }}
    function initEmblem() {{
      var img = document.getElementById('landing-insignia');
      if (!img) return;
      try {{
        var raw = localStorage.getItem('wing_config_v1');
        if (typeof raw !== 'string') return;
        var cfg = JSON.parse(raw);
        var wing = cfg && typeof cfg === 'object' ? cfg.wing : null;
        var logo = wing && typeof wing === 'object' ? wing.logo : null;
        if (typeof logo !== 'string' || !/^data:image\\/(png|jpeg|webp|gif|svg\\+xml)[;,]/.test(logo)) return;
        var mtSrc = img.getAttribute('src');
        var mtAlt = img.getAttribute('alt');
        img.addEventListener('error', function() {{
          emblemAltFallback = false;
          img.setAttribute('data-source', 'mt');
          img.setAttribute('src', mtSrc);
          img.alt = mtAlt;
        }}, {{ once: true }});
        img.setAttribute('data-source', 'wing');
        if (typeof wing.fullName === 'string' && wing.fullName !== '') img.alt = wing.fullName;
        else if (typeof wing.shortName === 'string' && wing.shortName !== '') img.alt = wing.shortName;
        else {{ emblemAltFallback = true; img.alt = t('landingEmblemAlt'); }}
        img.setAttribute('src', logo);
      }} catch(e) {{}}
    }}

    function applyI18nStatic() {{
      document.querySelectorAll('[data-i18n]').forEach(function(el) {{
        const key = el.getAttribute('data-i18n');
        const val = t(key);
        if (val !== key) el.textContent = val;
      }});
      document.documentElement.lang = CURRENT_LANG;
      refreshEmblemAlt();
      const langBtn = document.getElementById('btn-lang');
      if (langBtn) langBtn.setAttribute('aria-label', t('lang.aria'));
      /* wf-filename : texte "aucun" si pas de fichier */
      updateWfBar();
    }}

    /* fromStorage : changement venu d\'un autre document, déjà écrit dans les
       cinq clés — on l\'applique sans le réécrire (pas d\'écho, pas de boucle). */
    function setLang(lang, fromStorage) {{
      if (lang !== 'fr' && lang !== 'en') return;
      if (lang === CURRENT_LANG) return;
      CURRENT_LANG = lang;
      if (!fromStorage) persistLang(lang);
      applyI18nStatic();
      updateFlagButton();
      renderCards();
      renderGhosts();
    }}

    window.addEventListener('storage', function(e) {{
      if (LANG_KEYS.indexOf(e.key) === -1) return;
      if (e.newValue === 'fr' || e.newValue === 'en') setLang(e.newValue, true);
    }});

    function toggleLang() {{
      setLang(CURRENT_LANG === 'fr' ? 'en' : 'fr');
    }}

    /* ── Manifest modules ─────────────────────────────────── */
    const MODULES = [
      {{
        id:         'cp',
        logo:       'C·P',
        name:       'Comm Plan Editor',
        accent:     '#FFB000',
        accentDim:  'rgba(255,176,0,0.15)',
        accentGlow: 'rgba(255,176,0,0.25)',
        descKey:    'desc.cp',
        tile:       '{tile_cp}',
      }},
      {{
        id:         'gu',
        logo:       'G·U',
        name:       'Ground Unit Swapper',
        accent:     '#9CAE5A',
        accentDim:  'rgba(156,174,90,0.15)',
        accentGlow: 'rgba(156,174,90,0.25)',
        descKey:    'desc.gu',
        tile:       '{tile_gu}',
      }},
      {{
        id:         'wx',
        logo:       'W·X',
        name:       'Weather Editor',
        accent:     '#5AB8C9',
        accentDim:  'rgba(90,184,201,0.15)',
        accentGlow: 'rgba(90,184,201,0.25)',
        descKey:    'desc.wx',
        tile:       '{tile_wx}',
      }},
      {{
        id:         'le',
        logo:       'L·E',
        name:       'Loadout Editor',
        accent:     '#D46A4C',
        accentDim:  'rgba(212,106,76,0.15)',
        accentGlow: 'rgba(212,106,76,0.25)',
        descKey:    'desc.le',
        tile:       '{tile_le}',
      }},
    ];

    /* Outils annoncés (carte fantôme). Vide : la section Roadmap n\'est pas affichée. */
    const COMING_SOON = [];

    /* ── State ───────────────────────────────────────────── */
    const iframes = {{}};
    let activeModule = null;

    /* ══ FICHIER DE TRAVAIL — state ══
       origin  : la mission d'origine, le .miz choisi tel qu'il a été chargé : {{ name, bytes }}, ou null.
       mission : la mission de travail, l'origine plus tout ce que les outils ont écrit : {{ name, bytes }}, ou null. Un objet neuf
                 à chaque changement : un outil n'est relu que s'il n'a pas lu celui-là (readByTool) ou s'il n'a rien d'ouvert.
                 Des octets, jamais le File choisi ; le nom reste celui de l'origine.
       toSave  : par outil, les clés des modifications écrites dans la mission depuis le chargement ou le dernier téléchargement. */
    let origin = null;
    let mission = null;
    const readByTool = {{}};
    const toSave = {{}};
    let downloading = false;

    function toolOf(id) {{ try {{ return iframes[id].contentWindow.MT_TOOL || null; }} catch(e) {{ return null; }} }}
    function openTools() {{ return Object.keys(iframes).map(toolOf).filter(Boolean); }}
    function pendingChanges() {{ return openTools().some(function(tool) {{ return tool.keys().length > 0; }}); }}
    function savedCount() {{ return Object.keys(toSave).reduce(function(n, id) {{ return n + toSave[id].size; }}, 0); }}
    function forgetToSave() {{ Object.keys(toSave).forEach(function(id) {{ delete toSave[id]; }}); }}
    /* Texte à un nombre : <clé>.one pour n <= 1, <clé>.other au-delà. */
    function tn(key, n) {{ return t(key + (n > 1 ? '.other' : '.one')).replace('{{n}}', function() {{ return n; }}); }}
    function recapText() {{
      return MODULES.filter(function(m) {{ return toSave[m.id] && toSave[m.id].size; }})
        .map(function(m) {{ return m.logo + ' ' + toSave[m.id].size; }}).join(' · ');
    }}

    /* ── Ce que les outils appellent (bloc « mission de travail », travail_block.py) ── */
    window.MT_SHELL = {{
      /* La mission de travail du moment, à comparer à l'identique : elle change à chaque changement de mission. */
      stamp: function() {{ return mission; }},
      /* total : les modifications à sauvegarder de tous les outils, plus celles en cours dans `id` (sans double compte) ;
         inMission : celles déjà dans la mission ; note : le texte qui le dit, dans la langue courante. */
      state: function(id) {{
        var inMission = savedCount();
        var total = inMission;
        var tool = toolOf(id);
        if (tool) tool.keys().forEach(function(k) {{ if (!(toSave[id] && toSave[id].has(String(k)))) total++; }});
        return {{ total: total, inMission: inMission, note: inMission ? tn('wf.inMission', inMission) : '' }};
      }},
      /* Le .miz écrit par un outil devient la mission de travail. Faux, sans rien changer, si l'outil n'a pas lu la mission de
         travail actuelle ou si le blob ne se lit pas. */
      commit: async function(id, blob, keys) {{
        try {{
          var read = mission;
          if (!read || readByTool[id] !== read) return false;
          var bytes = new Uint8Array(await blob.arrayBuffer());
          if (mission !== read || readByTool[id] !== read || !wfHasMissionEntry(bytes)) return false;
          mission = {{ name: read.name, bytes: bytes }};
          readByTool[id] = mission;
          var set = toSave[id] || (toSave[id] = new Set());
          keys.forEach(function(k) {{ set.add(String(k)); }});
        }} catch(e) {{
          console.error('[M·T] Écriture dans la mission de travail :', e);
          return false;
        }}
        updateWfBar();
        return true;
      }},
      /* Un .miz choisi par la personne dans un outil, et chargé : il devient l'origine et la mission de travail. */
      adopt: async function(id, nom, octets) {{
        setMission(String(nom), new Uint8Array(octets));
        readByTool[id] = mission;
      }},
      download: downloadMission
    }};

    /* La mission entière, recompressée par un outil ouvert (un changement vient toujours d'un outil ouvert ; le shell n'a pas
       de bibliothèque zip), puis téléchargée. Un seul téléchargement par geste. Rend {{ ok, message }} (message vide : rien à dire). */
    async function downloadMission() {{
      var n = savedCount();
      if (downloading || !mission || !n) return {{ ok: false, message: '' }};
      downloading = true;
      var shown = activeModule ? iframes[activeModule].contentWindow : window;
      var recap = recapText();
      shown.mtbSpinner(t('spinner.save'));
      try {{
        await new Promise(function(r) {{ setTimeout(r, 0); }});
        var win = iframes[Object.keys(iframes).find(toolOf)].contentWindow;
        var blob = await win.MT_TOOL.repack(new win.Uint8Array(mission.bytes));
        var name = window.mtbOutName(mission.name, 'MT', '.miz');
        var url = URL.createObjectURL(new Blob([await blob.arrayBuffer()], {{ type: 'application/octet-stream' }}));
        var a = document.createElement('a');
        a.href = url;
        a.download = name;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(function() {{ URL.revokeObjectURL(url); }}, 5000);
        forgetToSave();
        updateWfBar();
        return {{ ok: true, message: tn('wf.saved', n).replace('{{file}}', function() {{ return name; }}).replace('{{recap}}', recap) }};
      }} catch(e) {{
        console.error('[M·T] Sauvegarde :', e);
        return {{ ok: false, message: t('wf.saveError') }};
      }} finally {{
        shown.mtbSpinnerHide();
        downloading = false;
      }}
    }}

    /* L'outil affiché lit la mission de travail s'il n'a pas lu celle-là, ou s'il n'a aucune mission ouverte. */
    async function readMission(id) {{
      var tool = toolOf(id);
      if (!tool) return;
      var win = iframes[id].contentWindow;
      var wanted = mission;
      if (!wanted || (readByTool[id] === wanted && win.UI_STATE.model)) {{ tool.refresh(); return; }}
      readByTool[id] = wanted;
      try {{
        var file = new win.File([wanted.bytes], wanted.name, {{ type: 'application/octet-stream' }});
        if (!(await tool.open(file)) && readByTool[id] === wanted) delete readByTool[id];
      }} catch(e) {{
        console.error('[M·T] Lecture de la mission de travail :', e);
        delete readByTool[id];
      }}
    }}

    function renderRecap(n) {{
      var el = document.getElementById('wf-recap');
      el.textContent = '';
      if (!n) return;
      var head = document.createElement('b');
      head.textContent = tn('wf.toSave', n);
      el.appendChild(head);
      MODULES.forEach(function(m) {{
        var count = toSave[m.id] && toSave[m.id].size;
        if (!count) return;
        var sigil = document.createElement('span');
        sigil.setAttribute('role', 'img');
        sigil.setAttribute('aria-label', m.name);
        sigil.title = m.name;
        sigil.textContent = m.logo;
        el.append(' · ', sigil, ' ' + count);
      }});
    }}

    function updateWfBar() {{
      var fnEl = document.getElementById('wf-filename');
      if (!fnEl) return;
      var n = savedCount();
      var name = mission ? mission.name : t('wf.none');
      fnEl.textContent = name;
      fnEl.title = name;
      fnEl.classList.toggle('empty', !mission);
      document.querySelector('#wf-bar .wf-label').hidden = !!mission;
      document.getElementById('wf-btn-load').classList.toggle('primary', !mission);
      document.getElementById('wf-btn-clear').disabled = !mission;
      document.getElementById('wf-btn-revert').disabled = !mission || mission.bytes === origin.bytes;
      document.getElementById('wf-btn-save').disabled = !n;
      var more = document.getElementById('wf-btn-more');
      more.title = t('wf.more');
      more.setAttribute('aria-label', t('wf.more'));
      renderRecap(n);
      openTools().forEach(function(tool) {{
        try {{ tool.refresh(); }} catch(e) {{ console.error('[M·T] Rafraîchissement d\\'un outil :', e); }}
      }});
    }}

    function setMission(name, bytes) {{
      origin = {{ name: name, bytes: bytes }};
      mission = {{ name: name, bytes: bytes }};
      forgetToSave();
      updateWfBar();
    }}

    /* La question avant de perdre des modifications à sauvegarder (kind : load, clear, revert). Vrai : on continue. */
    async function confirmLost(kind) {{
      var n = savedCount();
      if (!n) return true;
      return await mtbConfirm({{
        title:  t('confirm.' + kind + '.title'),
        text:   tn('confirm.lost', n),
        ok:     t('confirm.' + kind + '.ok'),
        cancel: t('confirm.lost.cancel'),
        focus:  'cancel'
      }});
    }}

    /* Une question ouverte depuis le menu ⋯ et refusée rend le focus à son bouton (le menu, refermé, ne peut pas le reprendre). */
    function focusWfMore() {{
      if (!document.getElementById('wf-more').hidden) document.getElementById('wf-btn-more').focus();
    }}

    async function clearWorkingFile() {{
      if (!(await confirmLost('clear'))) {{ focusWfMore(); return; }}
      origin = mission = null;
      forgetToSave();
      openTools().forEach(function(tool) {{ tool.close(); }});
      updateWfBar();
    }}

    async function revertToOrigin() {{
      if (!(await confirmLost('revert'))) {{ focusWfMore(); return; }}
      mission = {{ name: origin.name, bytes: origin.bytes }};
      forgetToSave();
      updateWfBar();
    }}

    async function saveFromHome() {{
      var res = await downloadMission();
      if (res.message) mtbToast(res.message, res.ok ? 'success' : 'error');
    }}

    /* Aux paliers intermédiaire et compact, « Revenir à la mission d'origine » et « Vider » sont dans le menu ⋯ : déplacés,
       jamais recopiés. */
    function initWfMenu() {{
      var narrow = window.matchMedia('(max-width: 1023px), (orientation: portrait) and (max-width: 1079px)');
      var wrap = document.getElementById('wf-more');
      var menu = wrap.querySelector('.mtb-menu');
      var save = document.getElementById('wf-btn-save');
      var moved = [document.getElementById('wf-btn-revert'), document.getElementById('wf-btn-clear')];
      function place() {{
        wrap.hidden = !narrow.matches;
        menu.hidden = true;
        document.getElementById('wf-btn-more').setAttribute('aria-expanded', 'false');
        moved.forEach(function(btn) {{
          if (narrow.matches) {{ btn.setAttribute('role', 'menuitem'); menu.appendChild(btn); }}
          else {{ btn.removeAttribute('role'); save.parentNode.insertBefore(btn, save); }}
        }});
      }}
      narrow.addEventListener('change', place);
      place();
    }}

    /* Vrai si l'archive zip (octets) a une entrée nommée exactement « mission » à la racine. Lit le répertoire central
       sans bibliothèque ; toute lecture hors des bornes ou toute signature manquante rend faux, sans exception. Pas de zip64. */
    function wfHasMissionEntry(bytes) {{
      try {{
        var n = bytes.length;
        if (n < 22) return false;
        var u16 = function(o) {{ return bytes[o] | (bytes[o + 1] << 8); }};
        var u32 = function(o) {{ return (bytes[o] | (bytes[o + 1] << 8) | (bytes[o + 2] << 16) | (bytes[o + 3] << 24)) >>> 0; }};
        var eocd = -1;
        var lowest = Math.max(0, n - 22 - 65535);
        for (var i = n - 22; i >= lowest; i--) {{
          if (bytes[i] === 0x50 && bytes[i + 1] === 0x4B && bytes[i + 2] === 0x05 && bytes[i + 3] === 0x06) {{ eocd = i; break; }}
        }}
        if (eocd < 0) return false;
        var count = u16(eocd + 10);
        var cdSize = u32(eocd + 12);
        var pos = u32(eocd + 16);
        if (pos + cdSize > n) return false;
        for (var k = 0; k < count; k++) {{
          if (pos + 46 > n) return false;
          if (bytes[pos] !== 0x50 || bytes[pos + 1] !== 0x4B || bytes[pos + 2] !== 0x01 || bytes[pos + 3] !== 0x02) return false;
          var nameLen = u16(pos + 28), extraLen = u16(pos + 30), commentLen = u16(pos + 32);
          var end = pos + 46 + nameLen + extraLen + commentLen;
          if (end > n) return false;
          if (nameLen === 7) {{
            var name = '';
            for (var j = 0; j < nameLen; j++) name += String.fromCharCode(bytes[pos + 46 + j]);
            if (name === 'mission') return true;
          }}
          pos = end;
        }}
        return false;
      }} catch (e) {{
        return false;
      }}
    }}

    /* Un fichier n'est gardé comme fichier de travail que si son nom finit par .miz (casse indifférente), que ses
       quatre premiers octets sont la signature d'une archive zip (50 4B 03 04) et que l'archive porte une entrée « mission ».
       Sinon : toast, fichier de travail inchangé.
       file == null : aucun fichier au nom en .miz n'a été déposé. */
    async function acceptWorkingFile(file) {{
      var ok = false;
      var bytes = null;
      if (file && file.name.toLowerCase().endsWith('.miz')) {{
        try {{
          var head = new Uint8Array(await file.slice(0, 4).arrayBuffer());
          ok = head.length === 4 && head[0] === 0x50 && head[1] === 0x4B && head[2] === 0x03 && head[3] === 0x04;
          if (ok) {{
            bytes = new Uint8Array(await file.arrayBuffer());
            ok = wfHasMissionEntry(bytes);
          }}
        }} catch(e) {{
          console.error('[M·T] acceptWorkingFile — lecture impossible :', e);
        }}
      }}
      if (!ok) {{ mtbToast(t('wf.notMiz'), 'error'); return; }}
      if (await confirmLost('load')) setMission(file.name, bytes);
    }}

    /* ── Handlers boutons wf-bar ── */
    document.addEventListener('DOMContentLoaded', function() {{
      document.getElementById('wf-btn-load').addEventListener('click', function() {{
        document.getElementById('wf-file-input').click();
      }});
      document.getElementById('wf-btn-clear').addEventListener('click', clearWorkingFile);
      document.getElementById('wf-btn-revert').addEventListener('click', revertToOrigin);
      document.getElementById('wf-btn-save').addEventListener('click', saveFromHome);
      document.getElementById('wf-file-input').addEventListener('change', function(e) {{
        var f = e.target.files && e.target.files[0];
        if (f) acceptWorkingFile(f);
        /* reset input pour permettre re-sélection du même fichier */
        e.target.value = '';
      }});
    }});

    /* ── Drag & drop .miz sur #landing ── */
    document.addEventListener('DOMContentLoaded', function() {{
      var landing = document.getElementById('landing');

      landing.addEventListener('dragover', function(e) {{
        e.preventDefault();
        e.dataTransfer.dropEffect = 'copy';
        landing.classList.add('drag-over');
      }});
      landing.addEventListener('dragleave', function(e) {{
        /* Ne retirer le class que si on quitte vraiment #landing */
        if (!landing.contains(e.relatedTarget)) {{
          landing.classList.remove('drag-over');
        }}
      }});
      landing.addEventListener('drop', function(e) {{
        e.preventDefault();
        landing.classList.remove('drag-over');
        var files = e.dataTransfer.files;
        if (!files || files.length === 0) return;
        var first = null;
        for (var i = 0; i < files.length; i++) {{
          if (files[i].name.toLowerCase().endsWith('.miz')) {{
            first = files[i];
            break;
          }}
        }}
        acceptWorkingFile(first);
      }});
    }});

    /* ── Rendu cartes ────────────────────────────────────── */
    function renderCards() {{
      const grid = document.getElementById('cards-grid');
      grid.innerHTML = '';

      MODULES.forEach(function(mod) {{
        const card = document.createElement('div');
        card.className = 'module-card';
        card.tabIndex = 0;
        card.setAttribute('role', 'button');
        card.setAttribute('aria-label', mod.name);

        card.style.setProperty('--card-accent',     mod.accent);
        card.style.setProperty('--card-accent-dim', mod.accentDim);
        card.style.setProperty('--card-glow',       mod.accentGlow);

        const tileHtml = mod.tile
          ? '<div class="card-tile"><img src="' + mod.tile + '" alt="" loading="lazy"></div>'
          : '<div class="card-tile no-img">' + mod.logo + '</div>';

        card.innerHTML =
          '<span class="br tl"></span><span class="br tr"></span>' +
          '<span class="br bl"></span><span class="br brr"></span>' +
          tileHtml +
          '<div class="card-body">' +
            '<div class="card-header-row">' +
              '<div class="card-logo">' + mod.logo + '</div>' +
              '<div class="card-name">' + mod.name + '</div>' +
            '</div>' +
            '<div class="card-descriptor">' + t(mod.descKey) + '</div>' +
            '<div class="card-launch-hint"><span>' + t('launch') + '</span>' + mtbIcon('next') + '</div>' +
          '</div>';

        card.addEventListener('click', function() {{ openModule(mod.id); }});
        card.addEventListener('keydown', function(e) {{
          if (e.key === 'Enter' || e.key === ' ') {{ e.preventDefault(); openModule(mod.id); }}
        }});

        grid.appendChild(card);
      }});
    }}

    function renderGhosts() {{
      const section = document.getElementById('roadmap-section');
      if (!section) return;
      if (COMING_SOON.length === 0) {{ section.remove(); return; }}
      const grid = document.getElementById('ghost-grid');
      grid.innerHTML = '';

      COMING_SOON.forEach(function(cs) {{
        const card = document.createElement('div');
        card.className = 'module-card ghost';
        card.setAttribute('aria-hidden', 'true');
        card.innerHTML =
          '<div class="ghost-badge">' + t('soon') + '</div>' +
          '<div class="card-tile no-img" style="font-size:var(--fs-xl);opacity:0.2">' + cs.logo + '</div>' +
          '<div class="card-body">' +
            '<div class="card-header-row">' +
              '<div class="card-logo" style="color:var(--text-dim);background:var(--surface-3)">' + cs.logo + '</div>' +
              '<div class="card-name">' + cs.name + '</div>' +
            '</div>' +
            '<div class="card-descriptor">' + t(cs.descKey) + '</div>' +
          '</div>';
        grid.appendChild(card);
      }});
    }}

    /* ── Navigation ──────────────────────────────────────── */
    function openModule(id) {{
      const mod = MODULES.find(function(m) {{ return m.id === id; }});
      if (!mod) return;
      if (!MODULE_HTML[id]) {{
        console.warn('[M·T] Module ' + id + ' : base64 vide, abandon');
        return;
      }}

      /* Une entrée d'historique (même adresse) par ouverture depuis l'accueil : le retour du navigateur la consomme. */
      if (!onToolEntry()) pushToolEntry();

      document.getElementById('landing').style.display = 'none';
      const moduleView = document.getElementById('module-view');
      moduleView.classList.add('active');

      document.getElementById('app-header').classList.add('module-active');
      /* Masquer wf-bar en vue module */
      document.getElementById('wf-bar').classList.add('in-module');

      Object.keys(iframes).forEach(function(iid) {{ iframes[iid].style.display = 'none'; }});

      if (!iframes[id]) {{
        const loading = document.getElementById('module-loading');
        loading.classList.remove('hidden');
        loading.textContent = t('loading') + ' ' + mod.name.toUpperCase() + '…';

        /* Le module lit sa propre clé à son démarrage : l\'aligner sur la langue de la suite. */
        persistLang(CURRENT_LANG);

        const iframe = document.createElement('iframe');
        iframe.id = 'iframe-' + id;
        iframe.title = mod.name;
        iframe.srcdoc = decodeModule(MODULE_HTML[id]);

        iframe.addEventListener('load', function() {{
          loading.classList.add('hidden');
          var doc = iframe.contentDocument;
          var hdr = doc && doc.getElementById('app-header');
          if (hdr && !hdr.querySelector('.mt-back-injected')) {{
            var back = doc.createElement('button');
            back.className = 'mt-back-injected';
            back.innerHTML = '<span class="mti-slot">' + window.mtbIcon('back') + '</span><span>Mission Tools</span>';
            back.style.cssText = 'display:inline-flex;align-items:center;font-family:"Oswald","Arial Narrow",sans-serif;font-size:var(--fs-sm);cursor:pointer;color:#C9A64A;'
              + 'background:transparent;border:1px solid #C9A64A;border-radius:3px;padding:4px 10px;'
              + 'margin-right:12px;letter-spacing:.03em;min-height:44px;flex-shrink:0;';
            back.addEventListener('click', goHub);
            hdr.insertBefore(back, hdr.firstChild);
            var lang = hdr.querySelector('#btn-lang');
            if (lang) hdr.appendChild(lang);
          }}
          /* ── Lecture de la mission de travail (cross-realm) ── */
          readMission(id);
        }});

        moduleView.appendChild(iframe);
        iframes[id] = iframe;
      }} else {{
        iframes[id].style.display = 'block';
        document.getElementById('module-loading').classList.add('hidden');
      }}

      activeModule = id;
      readMission(id);
    }}

    /* Quitter l'outil affiché écrit ses modifications dans la mission de travail, sans question ni téléchargement ; une saisie
       refusée, elle, se demande. Vrai : on peut partir. */
    async function leaveTool() {{
      const tool = toolOf(activeModule);
      if (!tool) return true;
      if (downloading || tool.busy()) return false;   // ni sous un téléchargement, ni pendant une lecture
      const iframe = iframes[activeModule];
      const doc = iframe.contentDocument;
      /* Une question de l'outil est ouverte : le départ vaut son bouton qui renonce, et on reste. */
      const asked = doc.querySelector('#mtb-modal.open .mtb-cancel');
      if (asked) {{ asked.click(); return false; }}
      /* Une saisie pas encore validée (retour du navigateur) l'est avant de lire les refus et les modifications. */
      if (doc.activeElement && doc.activeElement !== doc.body) doc.activeElement.blur();
      const refused = tool.refused();
      if (refused.length) {{
        const n = refused.length;
        const reason = /[.!?]$/.test(refused[0]) ? refused[0] : refused[0] + '.';
        /* L'entrée de l'outil est remise avant la question : un second retour arrive ici, et vaut « Rester ». */
        if (!onToolEntry()) pushToolEntry();
        const leave = await mtbConfirm({{
          title:  tn('confirm.refused.title', n),
          text:   t('confirm.refused.text').replace('{{reason}}', function() {{ return reason; }}),
          ok:     tn('confirm.refused.ok', n),
          cancel: t('confirm.refused.cancel'),
          focus:  'cancel'
        }});
        if (!leave) {{
          const bad = doc.querySelector('.mtb-field-err');
          if (bad) {{ iframe.focus(); bad.focus(); }}
          return false;
        }}
        tool.dropRefused();
      }}
      return !tool.keys().length || await tool.write();
    }}

    /* Retour à l'accueil : l'outil reste en mémoire (ses modifications aussi), seul l'affichage change. */
    function showHome() {{
      Object.keys(iframes).forEach(function(iid) {{ iframes[iid].style.display = 'none'; }});
      document.getElementById('module-view').classList.remove('active');
      document.getElementById('landing').style.display = 'flex';
      document.getElementById('app-header').classList.remove('module-active');
      /* Réafficher wf-bar au retour landing */
      document.getElementById('wf-bar').classList.remove('in-module');
      activeModule = null;
      /* Filet : si un évènement storage a été manqué, la landing se réaligne au retour. */
      try {{
        var storedLang = localStorage.getItem(KEY_LANG);
        if (storedLang === 'fr' || storedLang === 'en') setLang(storedLang, true);
      }} catch(e) {{}}
    }}

    /* « Mission Tools » (précédé du chevron) et le retour du navigateur : les modifications sont écrites (leaveTool), puis
       l'accueil, affiché une fois revenu sur l'entrée d'historique de l'accueil ; l'entrée de l'outil est consommée (le popstate
       qu'il provoque est ignoré). Un second départ pendant le premier est ignoré ; si la question du shell est ouverte, il la
       ferme comme « Rester ». */
    let leaving = false;
    async function goHub() {{
      if (leaving) {{
        const stay = document.querySelector('#mtb-modal.open .mtb-cancel');
        if (stay) stay.click();
        return;
      }}
      leaving = true;
      try {{
        let left = false;
        try {{ left = await leaveTool(); }} catch(e) {{ console.error('[M·T] Départ de l\\'outil :', e); }}
        if (!left) {{ if (!onToolEntry()) pushToolEntry(); return; }}
        if (onToolEntry()) await historyBack();
        showHome();
      }} finally {{
        leaving = false;
      }}
    }}

    /* ── La page retenue : historique, question du navigateur ─────────────────────────────────────────── */
    var HISTORY_HOME = {{ mt: 'home' }};
    var HISTORY_TOOL = {{ mt: 'tool' }};
    var ignorePops = 0;
    function onToolEntry() {{ var st = history.state; return !!(st && st.mt === 'tool'); }}
    function pushToolEntry() {{ try {{ history.pushState(HISTORY_TOOL, ''); }} catch(e) {{}} }}

    /* Un pas en arrière dont le popstate n'est pas traité comme un geste de l'utilisateur ; rend la main quand il est arrivé
       (ou après une seconde s'il n'arrive pas). */
    function historyBack() {{
      return new Promise(function(resolve) {{
        var done = false;
        function fin() {{ if (done) return; done = true; window.removeEventListener('popstate', fin); resolve(); }}
        ignorePops++;
        window.addEventListener('popstate', fin);
        setTimeout(function() {{ if (!done) {{ ignorePops = Math.max(0, ignorePops - 1); fin(); }} }}, 1000);
        history.back();
      }});
    }}

    /* Règle, quel que soit le chemin : l'entrée courante est celle d'un outil si et seulement si un outil est affiché, et il
       n'y a jamais plus d'une entrée au-dessus de l'accueil. Le retour du navigateur (geste, bouton, history.back())
       depuis un outil fait ce que fait « Mission Tools » (le bouton retour) : on est déjà revenu à l'entrée de l'accueil ; si
       l'on reste (saisie refusée gardée, écriture en échec), l'entrée de l'outil est remise si elle manque.
       Arriver sur une entrée d'outil sans outil affiché (Avancer) : on revient en arrière en silence. */
    window.addEventListener('popstate', async function() {{
      if (ignorePops > 0) {{ ignorePops--; return; }}
      if (!activeModule) {{
        if (onToolEntry()) {{ await historyBack(); }}
        return;
      }}
      if (onToolEntry()) return;
      await goHub();
    }});

    /* Tant qu'une modification est en cours dans un outil ou reste à sauvegarder, le navigateur pose sa question avant de
       fermer ou de recharger la page. */
    window.addEventListener('beforeunload', function(e) {{
      if (!savedCount() && !pendingChanges()) return;
      e.preventDefault();
      e.returnValue = '';
    }});

    /* Au palier compact la barre du fichier de travail fait deux rangées (ou plus) : sa hauteur réelle compense le bas de l'accueil. */
    function syncWfBarHeight() {{
      var root = document.documentElement;
      if (!window.matchMedia('(max-width: 719px)').matches) {{ root.style.removeProperty('--wf-bar-h'); return; }}
      var h = document.getElementById('wf-bar').offsetHeight;
      if (h > 0) root.style.setProperty('--wf-bar-h', h + 'px');
    }}

    /* ── Init ────────────────────────────────────────────── */
    function init() {{
      /* Rechargée sur l'entrée d'un outil : on revient à l'entrée de l'accueil au lieu de la réécrire en accueil. */
      try {{
        if (onToolEntry()) {{
          history.back();
          setTimeout(function() {{ if (onToolEntry() && !activeModule) history.replaceState(HISTORY_HOME, ''); }}, 600);
        }} else {{
          history.replaceState(HISTORY_HOME, '');
        }}
      }} catch(e) {{}}
      initLang();
      initEmblem();
      applyI18nStatic();
      updateFlagButton();
      renderCards();
      renderGhosts();
      initWfMenu();
      if (typeof ResizeObserver === 'function') new ResizeObserver(syncWfBarHeight).observe(document.getElementById('wf-bar'));
      window.addEventListener('resize', syncWfBarHeight);
      syncWfBarHeight();
    }}

    document.addEventListener('DOMContentLoaded', init);
  </script>
</body>
</html>'''


def check_dev_build():
    """DEV_BUILD : un entier (pas un booléen) >= 0 ; sinon le build s'arrête avant d'écrire quoi que ce soit."""
    if isinstance(DEV_BUILD, bool) or not isinstance(DEV_BUILD, int) or DEV_BUILD < 0:
        print(f'  [ERREUR] DEV_BUILD doit être un entier >= 0 (reçu : {DEV_BUILD!r}) — build arrêté', file=sys.stderr)
        sys.exit(1)


def version_credits_line():
    """La ligne de la version, dernier enfant de #credits, seul endroit où la version s'affiche :
    MT-V<APP_VERSION> (data-version) pour une release (DEV_BUILD = 0), MT-V<APP_VERSION>+<DEV_BUILD>
    (data-version data-dev-build) entre deux releases."""
    if DEV_BUILD > 0:
        return f'\n          <div class="credits-line" data-version data-dev-build>MT-V{APP_VERSION}+{DEV_BUILD}</div>'
    return f'\n          <div class="credits-line" data-version>MT-V{APP_VERSION}</div>'


def main():
    check_dev_build()
    version_build = f'{APP_VERSION}+{DEV_BUILD}' if DEV_BUILD > 0 else APP_VERSION
    print(f'=== build_mission_tools.py — DCS Mission Tools v{version_build} ===')
    brand_uris = build_brand_uris()

    print('\n[1/4] Contrôle des sources des modules…')
    check_modules_unversioned(MODULES)
    check_inline_tables()
    check_radio_block()
    check_listes_block()
    check_camp_block()
    check_travail_block()
    check_icones_block()
    check_messages_block()
    check_mobile_block()
    check_brand_block()
    check_credits_block()
    check_parser_block()
    check_pays_block()
    check_shell_only_block()
    check_paliers()
    check_typo()

    print('\n[2/4] Encodage modules HTML…')
    module_html_js = build_module_html_js(MODULES)

    print('\n[3/4] Encodage images tuiles…')
    tile_uris = build_tile_uris(MODULES)

    print(f'\n[4/4] Génération {OUT_FILE}…')
    html = build_html(module_html_js, tile_uris, brand_uris)
    err = check_messages_text(html.replace(module_html_js, '', 1), 'le shell construit')
    if err:
        print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
        sys.exit(1)
    print('  [OK] Bloc des messages identique à messages_block.py (shell construit)')
    err = check_icones_text(html.replace(module_html_js, '', 1), 'le shell construit')
    if err:
        print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
        sys.exit(1)
    print('  [OK] Bloc des icônes identique à icones_block.py (shell construit)')
    err = check_credits_text(html.replace(module_html_js, '', 1), 'le shell construit')
    if err:
        print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
        sys.exit(1)
    print('  [OK] Bloc des crédits identique à credits_block.py (shell construit)')
    start = html.find(module_html_js)
    err = check_paliers_text(html, f'{OUT_FILE} (le shell construit)', (start, start + len(module_html_js)))
    if err:
        print(f'  [ERREUR] {err} — build arrêté', file=sys.stderr)
        sys.exit(1)
    print(f'  [OK] Largeurs de requête : les quatre paliers seulement (le shell construit)')
    shell_text = html.replace(module_html_js, '', 1)
    shell_only_body = build_shell_only_block().replace(SHELL_ONLY_BEGIN, '').replace(SHELL_ONLY_END, '').strip()
    for what, found in (('son marqueur de début', SHELL_ONLY_BEGIN in shell_text), ('son marqueur de fin', SHELL_ONLY_END in shell_text),
                        ('le corps du bloc', shell_only_body in shell_text), ('la balise data-lang-key', 'data-lang-key' in shell_text)):
        if found:
            print(f'  [ERREUR] La garde du module seul figure dans le shell lui-même ({what}) — build arrêté', file=sys.stderr)
            sys.exit(1)
    print('  [OK] Garde du module seul absente du shell lui-même')

    os.makedirs(os.path.dirname(os.path.join(SCRIPT_DIR, OUT_FILE)), exist_ok=True)
    out_path = os.path.join(SCRIPT_DIR, OUT_FILE)
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(html)

    size_kb = os.path.getsize(out_path) // 1024
    print(f'\n✓ Fichier généré : {out_path}')
    print(f'  Taille : {size_kb} Ko')
    print('\n=== Build terminé ===')


if __name__ == '__main__':
    main()
