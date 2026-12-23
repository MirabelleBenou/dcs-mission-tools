#!/usr/bin/env python3
"""Bloc « CRÉDITS » — une seule source pour les quatre outils et le shell de Mission Tools.

Rend le texte JavaScript du bloc : le petit « i » qui ouvre les crédits dans une bulle (I18). Le bloc porte ses propres textes, en
français et en anglais, lus d'après document.documentElement.lang : une seule copie des crédits pour toute la suite. La ligne
« D'après Mission Tools… » est imposée par la licence (LICENSE, dernier paragraphe) : ni coupée, ni abrégée.
À son exécution, le bloc pose une seule fois (idempotent : rien de plus s'il a déjà posé) :
  - une feuille de style à lui (<style data-mtc>) ;
  - le « i » à la fin de chaque ligne de signature présente (.mtb-signature dans un outil, [data-mtc] au shell), qui passe en
    display: flex, sur une ligne.
La bulle (role="dialog", non modale) n'existe qu'ouverte : elle suit son « i » dans le document (ses liens viennent au Tab juste
après lui), dans la couche du dessus du navigateur (popover), qu'aucun parent ne coupe. Elle se ferme par le « i », Échap (le
focus revient au « i »), un clic ou le focus ailleurs, un redimensionnement, un défilement de la page et un changement de langue.
Un seul point d'entrée public :
  - window.mtcButton(kind)   rend la chaîne HTML d'un « i » ; kind vaut 'art' (la ligne du dessin seule, au-dessous d'abord) ou
                             toute autre valeur (les cinq lignes, au-dessus d'abord).
Demande window.mtbIcon (icones_block.py), exécuté avant lui. Aucune exception ne sort du bloc.
Le bloc est identique à l'octet dans les quatre modules et dans le shell construit : build_mission_tools.py le garde
(build en code 1 sinon).

Usage (par le build) : from credits_block import build_block ; texte = build_block()
"""

BLOCK_BEGIN = '/* ===== CRÉDITS ===== */'
BLOCK_END = '/* ===== FIN DES CRÉDITS ===== */'

_JS = r"""
/* Crédits : un « i » qui ouvre une bulle. */
(function () {
  if (window.mtcButton) return;
  const REPO = 'https://github.com/MirabelleBenou/dcs-mission-tools';
  const link = (href, text) => '<a href="' + href + '" target="_blank" rel="noopener">' + text + '</a>';
  const key = text => '<span class="mtc-k">' + text + '</span>';
  const SOURCE = link(REPO, 'github.com/MirabelleBenou/dcs-mission-tools') + ' · ' + link(REPO + '/blob/main/LICENSE', 'AGPL-3.0-or-later');
  const PYDCS = link('https://github.com/pydcs/dcs', 'pydcs') + ' (LGPL-3.0-or-later)';
  const FONTS = 'Oswald (OFL 1.1), Roboto Mono (Apache 2.0, OFL 1.1)';
  const ICONS = link('https://lucide.dev', 'Lucide') + ' (ISC)';
  const TEXTS = {
    fr: {
      title: 'Crédits',
      all: [
        "D'après Mission Tools, de MirabelleBenou et de l'escadre virtuelle 4th VEAW — " + SOURCE,
        key('Données des appareils : ') + PYDCS,
        key('Vues de face : ') + 'Goldwolf, DCS Reference Guide, avec son accord',
        key('Polices : ') + FONTS,
        key('Icônes : ') + ICONS
      ],
      art: [key('Illustration : ') + 'Goldwolf, DCS Reference Guide, avec son accord']
    },
    en: {
      title: 'Credits',
      all: [
        'Based on Mission Tools by MirabelleBenou and the 4th VEAW virtual wing — ' + SOURCE,
        key('Aircraft data: ') + PYDCS,
        key('Front views: ') + 'Goldwolf, DCS Reference Guide, used with permission',
        key('Fonts: ') + FONTS,
        key('Icons: ') + ICONS
      ],
      art: [key('Illustration: ') + 'Goldwolf, DCS Reference Guide, used with permission']
    }
  };
  const CSS = `
.mtc-line { display: flex; justify-content: center; align-items: center; }
.mtc-line > img { flex: 0 0 auto; }
.mtc-line > .mtc-i { margin-left: 4px; }
.mtc-i { box-sizing: border-box; flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center;
  width: 32px; height: 32px; margin: 0; padding: 0; border: 0; border-radius: 4px; background: transparent; color: var(--text-dim); cursor: pointer; }
.mtc-i:hover, .mtc-i[aria-expanded="true"] { color: var(--text); }
.mtc-i svg { width: 18px; height: 18px; }
.mtc-pop { position: fixed; inset: auto; z-index: 2000; box-sizing: border-box; width: 440px; height: auto; margin: 0; padding: 14px 16px;
  overflow: auto; overscroll-behavior: contain; background: var(--surface); color: var(--text); border: 1px solid var(--border);
  border-radius: 6px; box-shadow: 0 6px 18px rgba(0,0,0,.5); font: 400 var(--fs-md) var(--font-ui); line-height: 1.45;
  letter-spacing: normal; text-transform: none; text-align: left; overflow-wrap: anywhere; cursor: auto; }
.mtc-pop.mtc-art { width: max-content; }
.mtc-t { margin: 0 0 8px; font: 600 var(--fs-base) var(--font-ui); color: var(--accent-text, var(--accent)); }
.mtc-pop p { margin: 0; }
.mtc-pop p + p { margin-top: 8px; }
.mtc-k { color: var(--text-dim); }
.mtc-pop a { color: inherit; text-decoration: underline; }
@media (pointer: coarse) {
  .mtc-i { width: 44px; height: 44px; }
  .mtc-pop a { display: inline-block; min-width: 44px; min-height: 44px; line-height: 44px; text-align: center; }
}
`;
  const texts = () => TEXTS[document.documentElement.lang === 'en' ? 'en' : 'fr'];
  let pop = null, opener = null, at = null;  /* at : la place du « i » à l'ouverture */

  window.mtcButton = function (kind) {
    try {
      const title = texts().title;
      return '<button type="button" class="mtc-i" data-mtc-kind="' + (kind === 'art' ? 'art' : 'all') + '" aria-expanded="false" title="' +
        title + '" aria-label="' + title + '">' + window.mtbIcon('info') + '</button>';
    } catch (e) { return ''; }
  };

  function close(refocus) {
    if (!pop) return;
    const p = pop, b = opener;
    pop = opener = null;
    p.remove();
    b.setAttribute('aria-expanded', 'false');
    if (refocus && b.isConnected) b.focus({ preventScroll: true });
  }

  /* Centrée sur le « i », à 6 px, à 8 px au moins des bords ; trop haute, elle défile en elle-même. */
  function place(b, art) {
    const vw = document.documentElement.clientWidth, vh = document.documentElement.clientHeight;
    pop.style.maxWidth = Math.min(440, vw - 16) + 'px';
    pop.style.maxHeight = (vh - 16) + 'px';
    const r = b.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
    const above = r.top - 6 - h, below = r.bottom + 6;
    const fitsAbove = above >= 8, fitsBelow = below + h <= vh - 8;
    const top = art ? (fitsBelow || !fitsAbove ? below : above) : (fitsAbove ? above : below);
    pop.style.left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, vw - 8 - w)) + 'px';
    pop.style.top = Math.max(8, Math.min(top, vh - 8 - h)) + 'px';
  }

  function open(b) {
    close(false);
    const art = b.getAttribute('data-mtc-kind') === 'art';
    const x = texts();
    const el = document.createElement('div');
    el.className = 'mtc-pop' + (art ? ' mtc-art' : '');
    el.setAttribute('role', 'dialog');
    el.setAttribute('aria-labelledby', 'mtc-title');
    el.setAttribute('popover', 'manual');
    el.tabIndex = -1;  /* un clic dans la bulle y laisse le focus, sans le rendre à une fenêtre autour (le composeur) */
    el.innerHTML = '<div class="mtc-t" id="mtc-title">' + x.title + '</div>' + x[art ? 'art' : 'all'].map(l => '<p>' + l + '</p>').join('');
    b.after(el);
    pop = el;
    opener = b;
    b.setAttribute('aria-expanded', 'true');
    if (el.showPopover) el.showPopover();
    place(b, art);
    at = b.getBoundingClientRect();
  }

  function listen() {
    document.addEventListener('click', e => {
      const t = e.target;
      const b = t && t.closest ? t.closest('.mtc-i') : null;
      if (b) { if (opener === b) close(false); else open(b); return; }
      if (pop && !pop.contains(t)) close(false);
    }, true);
    document.addEventListener('pointerdown', e => {
      if (pop && !pop.contains(e.target) && !opener.contains(e.target)) close(false);
    }, true);
    /* Avant les écoutes d'Échap de l'outil (le composeur) : la bulle se ferme seule. */
    window.addEventListener('keydown', e => {
      if (e.key !== 'Escape' || !pop) return;
      if (!opener.isConnected || !opener.getClientRects().length) { close(false); return; }
      e.preventDefault();
      e.stopImmediatePropagation();
      close(true);
    }, true);
    /* Le focus part ailleurs : la bulle se ferme, sans le reprendre. */
    document.addEventListener('focusin', e => { if (pop && !pop.contains(e.target) && e.target !== opener) close(false); }, true);
    window.addEventListener('resize', () => close(false));
    /* Seul un défilement qui déplace le « i » ferme la bulle : ni le sien, ni celui d'avant le clic, dont l'évènement arrive après. */
    document.addEventListener('scroll', () => {
      if (!pop) return;
      const r = opener.getBoundingClientRect();
      if (Math.abs(r.top - at.top) > 1 || Math.abs(r.left - at.left) > 1) close(false);
    }, true);
    new MutationObserver(() => {
      close(false);
      const title = texts().title;
      document.querySelectorAll('.mtc-i').forEach(b => { b.title = title; b.setAttribute('aria-label', title); });
    }).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  }

  function mark() {
    if (!document.querySelector('style[data-mtc]')) {
      const st = document.createElement('style');
      st.setAttribute('data-mtc', '');
      st.textContent = CSS;
      document.head.appendChild(st);
    }
    document.querySelectorAll('.mtb-signature, div[data-mtc]').forEach(host => {
      if (host.querySelector(':scope > .mtc-i')) return;
      host.classList.add('mtc-line');
      host.insertAdjacentHTML('beforeend', window.mtcButton('all'));
    });
  }
  function safe() { try { mark(); } catch (e) {} }
  try { listen(); } catch (e) {}
  if (document.body) safe(); else document.addEventListener('DOMContentLoaded', safe);
})();
"""


def build_block():
    """Le texte du bloc, délimité par ses deux commentaires, avec un saut de ligne final."""
    return BLOCK_BEGIN + _JS + BLOCK_END + '\n'


if __name__ == '__main__':
    print(build_block(), end='')
