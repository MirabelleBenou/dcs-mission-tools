#!/usr/bin/env python3
"""Bloc « PASTILLE DE CAMP » — une seule source pour les outils de Mission Tools qui montrent un camp (pas pour le shell).

Rend le texte JavaScript du bloc : la pastille de camp unique de la suite, la même dans le Comm Plan Editor, le Ground Unit
Swapper et le Loadout Editor. Le camp se lit par le mot (traduit par le module), par la couleur des coalitions de DCS et par la
forme : le bleu en carré, le rouge en losange, les neutres en cercle (jamais la couleur seule).
À son exécution, le bloc pose une seule fois (idempotent : rien de plus s'il a déjà posé) une feuille de style à lui
(<style data-mtb-camp> dans <head>) : .mtb-camp (le cadre, le mot en capitales par le CSS), .mtb-camp::before (la forme) et les
trois couleurs .mtb-camp-blue, .mtb-camp-red, .mtb-camp-neutrals (de 5,3:1 à 7,6:1 sur --bg, --surface, --surface-2 et --surface-3).
Un seul point d'entrée public :
  - window.mtbCampBadge(coalition, text)   rend la chaîne HTML <span class="mtb-camp mtb-camp-<c>" data-camp="<c>">texte</span>,
                                           où <c> est blue, red ou neutrals (toute autre valeur prend neutrals) et où le texte est
                                           échappé (& < > "). Pas de DOM, pas de texte traduit : le module passe le mot.
Aucune exception ne sort du bloc (la pose du style est dans un try/catch : il partage la page avec l'outil).
Le bloc est identique à l'octet dans les trois modules qui le portent : build_mission_tools.py le garde (build en code 1 sinon).

Usage (par le build) : from camp_block import build_block ; texte = build_block()
"""

BLOCK_BEGIN = '/* ===== PASTILLE DE CAMP ===== */'
BLOCK_END = '/* ===== FIN DE LA PASTILLE DE CAMP ===== */'

_JS = r"""
/* Pastille de camp : le mot, la couleur de la coalition et la forme (carré bleu, losange rouge, cercle neutre). */
(function () {
  const CSS = `
.mtb-camp { display: inline-flex; align-items: center; gap: 5px; padding: 1px 6px; border-radius: 2px;
  font: 600 var(--fs-sm) var(--font-ui); letter-spacing: 0.05em; text-transform: uppercase; white-space: nowrap;
  background: rgba(255,255,255,0.04); border: 1px solid currentColor; vertical-align: middle; }
.mtb-camp::before { content: ''; flex: 0 0 auto; width: 7px; height: 7px; background: currentColor; }
.mtb-camp-blue     { color: #7FB0DC; }
.mtb-camp-red      { color: #E39090; }
.mtb-camp-red::before { transform: rotate(45deg); width: 6px; height: 6px; margin: 0 1px; }
.mtb-camp-neutrals { color: #A8A85E; }
.mtb-camp-neutrals::before { border-radius: 50%; }
`;
  function mark() {
    if (!document.querySelector('style[data-mtb-camp]')) {
      const st = document.createElement('style');
      st.setAttribute('data-mtb-camp', '');
      st.textContent = CSS;
      (document.head || document.documentElement).appendChild(st);
    }
  }
  function safe() { try { mark(); } catch (e) {} }
  safe();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', safe);
  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  window.mtbCampBadge = function (coalition, text) {
    try {
      const c = coalition === 'blue' || coalition === 'red' ? coalition : 'neutrals';
      return '<span class="mtb-camp mtb-camp-' + c + '" data-camp="' + c + '">' + esc(text) + '</span>';
    } catch (e) { return ''; }
  };
})();
"""


def build_block():
    """Le texte du bloc, délimité par ses deux commentaires, avec un saut de ligne final."""
    return BLOCK_BEGIN + _JS + BLOCK_END + '\n'


if __name__ == '__main__':
    print(build_block(), end='')
