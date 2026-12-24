#!/usr/bin/env python3
"""Bloc « ICÔNES DE LA SUITE » — une seule source pour les quatre outils et le shell de Mission Tools.

Rend le texte JavaScript du bloc : le jeu d'icônes au trait de la suite, le même sur tous les appareils (aucun émoji dans
l'interface, I13). Vingt-deux icônes de Lucide 1.94.0 (licence ISC, recopiée en tête du JavaScript du bloc, donc dans dist/),
et les sept signes de famille du Ground Unit Swapper (symbologie OTAN APP-6, dessinés pour la suite : un cadre commun et le
signe, sans couleur de camp). Aucune requête réseau : les tracés sont dans le bloc.
Noms : open, save, export, import, success, info, warn, error, plane, heli, radio, date, wind, cloud, weather, rain, storm,
remove, back, next, close, mirror ; fam-armor, fam-arti, fam-airdef, fam-radar, fam-unarmed, fam-inf, fam-unknown.
Chaque icône est rendue <svg class="mti mti-<nom>" viewBox="0 0 24 24" width="1em" height="1em" fill="none"
stroke="currentColor" stroke-width="1.75" …> : la taille du texte, la couleur du texte. À son exécution, le bloc pose une
seule fois (idempotent : rien de plus s'il a déjà posé) une feuille de style à lui (<style data-mti> dans <head>) : la règle .mti
(inline-block, sans rétrécissement, alignée sur la ligne de base du texte), et rien d'autre.
Deux points d'entrée publics, et rien d'autre :
  - window.mtbIcon(nom)          rend la chaîne SVG de l'icône ; un nom inconnu rend '' ;
  - window.mtbIconFill(racine)   remplace le contenu de chaque [data-mti] vide de `racine` (par défaut document) par l'icône
                                 de son attribut data-mti ; le bloc l'appelle une fois sur document dès que le DOM est prêt.
Un libellé traduit ne porte jamais d'icône : l'icône est un élément à part (<span class="mti-slot" data-mti="open"></span>) à
côté du <span data-i18n="…"> du texte, ou un appel à mtbIcon() dans un gabarit JavaScript.
Aucune exception ne sort du bloc (la pose du style est dans un try/catch : il partage la page avec l'outil).
Le bloc est identique à l'octet dans les quatre modules et dans le shell construit : build_mission_tools.py le garde
(build en code 1 sinon).

Usage (par le build) : from icones_block import build_block ; texte = build_block()
"""

BLOCK_BEGIN = '/* ===== ICÔNES DE LA SUITE ===== */'
BLOCK_END = '/* ===== FIN DES ICÔNES ===== */'

_JS = r"""
/* Icônes : Lucide 1.94.0 (https://lucide.dev), licence ISC ; familles du GUS : signes APP-6 dessinés pour la suite.
ISC License

Copyright (c) 2026 Lucide Icons and Contributors

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The following Lucide icons are derived from the Feather project:

airplay, alert-circle, alert-octagon, alert-triangle, aperture, arrow-down-circle, arrow-down-left, arrow-down-right, arrow-down, arrow-left-circle, arrow-left, arrow-right-circle, arrow-right, arrow-up-circle, arrow-up-left, arrow-up-right, arrow-up, at-sign, calendar, cast, check, chevron-down, chevron-left, chevron-right, chevron-up, chevrons-down, chevrons-left, chevrons-right, chevrons-up, circle, clipboard, clock, code, columns, command, compass, corner-down-left, corner-down-right, corner-left-down, corner-left-up, corner-right-down, corner-right-up, corner-up-left, corner-up-right, crosshair, database, divide-circle, divide-square, dollar-sign, download, external-link, feather, frown, hash, headphones, help-circle, info, italic, key, layout, life-buoy, link-2, link, loader, lock, log-in, log-out, maximize, meh, minimize, minimize-2, minus-circle, minus-square, minus, monitor, moon, more-horizontal, more-vertical, move, music, navigation-2, navigation, octagon, pause-circle, percent, plus-circle, plus-square, plus, power, radio, rss, search, server, share, shopping-bag, sidebar, smartphone, smile, square, table-2, tablet, target, terminal, trash-2, trash, triangle, tv, type, upload, x-circle, x-octagon, x-square, x, zoom-in, zoom-out

The MIT License (MIT) (for the icons listed above)

Copyright (c) 2013-present Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE. */
(function () {
  const FRAME = '<rect x="2.5" y="6" width="19" height="12.5" rx="2"/>';
  const PATHS = {
    open: '<path d="m6 14 1.5-2.9A2 2 0 0 1 9.24 10H20a2 2 0 0 1 1.94 2.5l-1.54 6a2 2 0 0 1-1.95 1.5H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h3.9a2 2 0 0 1 1.69.9l.81 1.2a2 2 0 0 0 1.67.9H18a2 2 0 0 1 2 2v2" />',
    save: '<path d="M15.2 3a2 2 0 0 1 1.4.6l3.8 3.8a2 2 0 0 1 .6 1.4V19a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2z" /><path d="M17 21v-7a1 1 0 0 0-1-1H8a1 1 0 0 0-1 1v7" /><path d="M7 3v4a1 1 0 0 0 1 1h7" />',
    export: '<path d="M12 3v12" /><path d="m17 8-5-5-5 5" /><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />',
    import: '<path d="M12 15V3" /><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" /><path d="m7 10 5 5 5-5" />',
    success: '<circle cx="12" cy="12" r="10" /><path d="m16 9-5.5 5.5L8 12" />',
    info: '<circle cx="12" cy="12" r="10" /><path d="M12 16v-4" /><path d="M12 8h.01" />',
    warn: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3" /><path d="M12 9v4" /><path d="M12 17h.01" />',
    error: '<circle cx="12" cy="12" r="10" /><path d="m15 9-6 6" /><path d="m9 9 6 6" />',
    plane: '<path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2" />',
    heli: '<path d="M11 17v4" /><path d="M14 3v8a2 2 0 0 0 2 2h5.865" /><path d="M17 17v4" /><path d="M18 17a4 4 0 0 0 4-4 8 6 0 0 0-8-6 6 5 0 0 0-6 5v3a2 2 0 0 0 2 2z" /><path d="M2 10v5" /><path d="M6 3h16" /><path d="M7 21h14" /><path d="M8 13H2" />',
    radio: '<path d="M4.9 16.1C1 12.2 1 5.8 4.9 1.9" /><path d="M7.8 4.7a6.14 6.14 0 0 0-.8 7.5" /><circle cx="12" cy="9" r="2" /><path d="M16.2 4.8c2 2 2.26 5.11.8 7.47" /><path d="M19.1 1.9a9.96 9.96 0 0 1 0 14.1" /><path d="M9.5 18h5" /><path d="m8 22 4-11 4 11" />',
    date: '<path d="M8 2v3" /><path d="M16 2v3" /><rect x="3" y="3" width="18" height="18" rx="2" /><path d="M3 9h18" />',
    wind: '<path d="M12.8 19.6A2 2 0 1 0 14 16H2" /><path d="M17.5 8a2.5 2.5 0 1 1 2 4H2" /><path d="M9.8 4.4A2 2 0 1 1 11 8H2" />',
    cloud: '<path d="M17.5 19H9a7 7 0 1 1 6.71-9h1.79a4.5 4.5 0 1 1 0 9" />',
    weather: '<path d="M12 2v2" /><path d="m4.93 4.93 1.41 1.41" /><path d="M20 12h2" /><path d="m19.07 4.93-1.41 1.41" /><path d="M15.947 12.65a4 4 0 0 0-5.925-4.128" /><path d="M13 22H7a5 5 0 1 1 4.9-6H13a3 3 0 0 1 0 6" />',
    rain: '<path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242" /><path d="M16 14v6" /><path d="M8 14v6" /><path d="M12 16v6" />',
    storm: '<path d="M6 16.326A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 .5 8.973" /><path d="m13 12-3 5h4l-3 5" />',
    remove: '<path d="M10 11v6" /><path d="M14 11v6" /><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6" /><path d="M3 6h18" /><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />',
    back: '<path d="m15 18-6-6 6-6" />',
    next: '<path d="m9 18 6-6-6-6" />',
    close: '<path d="M18 6 6 18" /><path d="m6 6 12 12" />',
    mirror: '<path d="m18 8 4 4-4 4" /><path d="M2 12h20" /><path d="m6 8-4 4 4 4" />',
    'fam-armor': FRAME + '<ellipse cx="12" cy="12.25" rx="6" ry="3"/>',
    'fam-arti': FRAME + '<circle cx="12" cy="12.25" r="2.1" fill="currentColor"/>',
    'fam-airdef': FRAME + '<path d="M5.5 18.5 A6.5 6.5 0 0 1 18.5 18.5"/>',
    'fam-radar': FRAME + '<path d="M7.5 15.5 L10.5 9 L13.5 15.5 L16.5 9"/>',
    'fam-unarmed': FRAME + '<path d="M2.5 15.5 H21.5"/>',
    'fam-inf': FRAME + '<path d="M2.5 6 L21.5 18.5 M2.5 18.5 L21.5 6"/>',
    'fam-unknown': FRAME + '<path d="M10 10.3a2.1 2.1 0 1 1 2.6 2c-.4.1-.6.5-.6.9v.3"/><circle cx="12" cy="16.2" r=".4" fill="currentColor"/>',
  };
  const CSS = '.mti { display: inline-block; flex: 0 0 auto; vertical-align: -0.15em; }';
  function mark() {
    if (!document.querySelector('style[data-mti]')) {
      const st = document.createElement('style');
      st.setAttribute('data-mti', '');
      st.textContent = CSS;
      (document.head || document.documentElement).appendChild(st);
    }
  }
  function safe() { try { mark(); } catch (e) {} }
  safe();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', safe);
  window.mtbIcon = function (name) {
    try {
      if (!Object.prototype.hasOwnProperty.call(PATHS, name)) return '';
      return '<svg class="mti mti-' + name + '" viewBox="0 0 24 24" width="1em" height="1em" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + PATHS[name] + '</svg>';
    } catch (e) { return ''; }
  };
  window.mtbIconFill = function (root) {
    try {
      const r = root || document;
      const slots = Array.prototype.slice.call(r.querySelectorAll('[data-mti]:not(style)'));
      if (r.matches && r.matches('[data-mti]:not(style)')) slots.unshift(r);
      slots.forEach(el => { if (!el.firstChild) el.innerHTML = window.mtbIcon(el.getAttribute('data-mti')); });
    } catch (e) {}
  };
  const fill = () => window.mtbIconFill(document);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', fill);
  else fill();
})();
"""


def build_block():
    """Le texte du bloc, délimité par ses deux commentaires, avec un saut de ligne final."""
    return BLOCK_BEGIN + _JS + BLOCK_END + '\n'


if __name__ == '__main__':
    print(build_block(), end='')
