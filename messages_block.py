#!/usr/bin/env python3
"""Bloc « MESSAGES DE LA SUITE » — une seule source pour les quatre outils et le shell de Mission Tools.

Rend le texte JavaScript du bloc : le toast, la fenêtre de confirmation et le sablier de la suite, le CSS du bandeau, la
police Roboto Mono (@font-face en tête de la chaîne CSS, woff2 en base64, les mêmes octets que Mission Plan), et
deux gestes communs : le signe de repli (.mtb-chev) et le menu des actions rares de la barre du bas (.mtb-menu-wrap).
Huit points d'entrée, et rien d'autre de public :
  - mtbToast(msg, type)                       type : success, info (défaut), warn, error ; l'icône vient de window.mtbIcon (bloc des
                                              icônes : success, info, warn, error), au filet de la couleur du type ; durées : success
                                              2 s, info 3 s, warn 5 s, error 6 s ; une erreur ou un avertissement se ferme d'un
                                              toucher (pointer-events: auto), success et info ne couvrent jamais un geste (none) ;
  - mtbConfirm({ title, text, ok, cancel })   rend une Promise<boolean> ;
  - mtbSpinner(msg) / mtbSpinnerHide() ;
  - mtbOutName(original, token, ext)          le nom d'un fichier écrit, <nom>_<jeton>_AAAAMMJJ-HHMMSS<ext>, sans empiler les
                                              suffixes d'un outil à l'autre ; le jeton des .miz est MT, le même pour les quatre outils ;
  - mtbFieldError(champ, texte)               l'erreur d'une saisie, sous son champ (I8) ; texte est une chaîne, ou une fonction qui rend le
                                              texte (le bloc la garde, avec le message, pour mtbFieldRelabel) : pose aria-invalid="true" et la classe
                                              mtb-field-err sur le champ, écrit juste après lui (après son enveloppe .input-wrap ou
                                              .combobox, ou la rangée flex (en ligne) qui le porte avec d'autres éléments ; dans la cellule d'un
                                              tableau qui le porte seul) un <div class="mtb-field-msg"
                                              role="alert" id="…"> (l'icône error, puis le texte), relie le champ par aria-describedby,
                                              ne touche pas à la valeur, donne le focus au champ et le fait défiler à l'écran ; un second
                                              appel sur le même champ remplace le message ;
  - mtbFieldClear(champ)                      retire la marque, le message et le lien ; le bloc l'appelle de lui-même à la première
                                              frappe (input) dans le champ marqué (un simple toucher ne la retire pas) ; la page l'appelle
                                              quand l'outil réécrit lui-même la valeur du champ (↺) ;
  - mtbFieldClearAll(racine)                  appelle mtbFieldClear sur chaque champ marqué de racine (défaut : document) ; la page
                                              l'appelle quand l'outil remplace le contenu d'un écran (Tout annuler, chargement d'un
                                              fichier, remise à zéro, nouveau rendu) ;
  - mtbFieldRelabel()                         réécrit le texte de chaque message de champ (.mtb-field-msg) encore à l'écran dont le texte a
                                              été passé en fonction, par cette fonction rappelée (la langue courante) ; sans focus ni
                                              défilement ; un texte passé en chaîne reste tel quel. Chaque setLang de la page l'appelle en dernier.
Le bloc ne dépend d'aucune fonction de la page : les textes lui sont passés déjà traduits. Il se sert de window.mtbIcon (bloc des
icônes, placé avant lui). Il pose aussi la règle commune du focus au clavier : :focus-visible, contour de 2 px à l'accent,
décalé de 2 px (I12). Le CSS est dans le bloc
(chaîne injectée en tête du <head>) ; les éléments #mtb-toast, #mtb-modal et #mtb-spinner sont créés par le bloc en fin de
<body>. L'accent est la variable --accent, que chaque page pose dans son :root. Le bandeau (.mtb-banner.warn / .info) n'est
que du CSS : la page y pose ses propres éléments. Le signe de repli est lui aussi du CSS seul : la page pose un
<span class="mtb-chev" aria-hidden="true"></span> en premier enfant de l'élément qui porte aria-expanded (ou du <summary>
d'un <details>). Le menu est un comportement délégué, sans point d'entrée : un clic sur button.mtb-menu-btn bascule la
.mtb-menu qui le suit dans son .mtb-menu-wrap ; un clic sur un bouton du menu (qui garde son propre gestionnaire), un clic
hors du .mtb-menu-wrap ou Échap le ferment.
Le bloc est identique à l'octet dans les quatre modules et dans le shell construit : build_mission_tools.py le garde
(build en code 1 sinon).

Usage (par le build) : from messages_block import build_block ; texte = build_block()
"""

BLOCK_BEGIN = '/* ===== MESSAGES DE LA SUITE ===== */'
BLOCK_END = '/* ===== FIN DES MESSAGES ===== */'

_JS = r"""
/* Toast, fenêtre de confirmation, sablier : un seul jeu de boîtes pour toute la suite. Réglage de la page : variable
   --accent dans :root. Les textes arrivent déjà traduits. */
(function () {
  const MTB_CSS = `
@font-face { font-family: 'Roboto Mono'; font-weight: 400; font-display: swap; src: url('data:font/woff2;base64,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') format('woff2'); }
/* ── toast de suite ── */
#mtb-toast { position: fixed; right: 16px; bottom: var(--mtb-bottom, 24px); z-index: 1500;
  max-width: 440px; display: flex; gap: 10px; align-items: flex-start;
  background: var(--surface); color: var(--text); border: 1px solid var(--border);
  border-left: 4px solid var(--mtb-c, var(--accent)); border-radius: 4px;
  padding: 10px 14px; font-size: var(--fs-md); line-height: 1.45; box-shadow: 0 4px 20px rgba(0,0,0,.5);
  opacity: 0; transform: translateY(8px); transition: opacity .2s, transform .2s; pointer-events: none; }
#mtb-toast.show { opacity: 1; transform: none; }
#mtb-toast.success { --mtb-c: var(--success); }
#mtb-toast.warn    { --mtb-c: var(--warn); }
#mtb-toast.error   { --mtb-c: var(--error); }
#mtb-toast .mtb-ico { flex-shrink: 0; display: flex; color: var(--mtb-c, var(--accent)); }
#mtb-toast.show.warn, #mtb-toast.show.error { pointer-events: auto; cursor: pointer; }
@media (max-width: 719px) { #mtb-toast { left: 12px; right: 12px; max-width: none; } }
/* ── erreur au champ ── */
.mtb-field-err { border-color: var(--error) !important; }
.mtb-field-msg { display: flex; gap: 6px; align-items: flex-start; margin-top: 4px; color: var(--error);
  font-size: var(--fs-sm); line-height: 1.35; }
.mtb-field-msg .mtb-ico { display: flex; flex: 0 0 auto; padding-top: 1px; }
/* ── focus au clavier : une règle pour toute la suite ── */
:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
/* ── fenêtre de confirmation ── */
#mtb-modal { position: fixed; inset: 0; z-index: 2500; background: rgba(0,0,0,.6);
  display: none; align-items: center; justify-content: center; padding: 16px; }
#mtb-modal.open { display: flex; }
#mtb-modal .mtb-box { background: var(--surface); border: 1px solid var(--border); border-top: 3px solid var(--accent);
  border-radius: 4px; width: 100%; max-width: 460px; padding: 20px 22px 16px; box-shadow: 0 8px 32px rgba(0,0,0,.6); }
#mtb-modal h2 { font-size: var(--fs-base); font-weight: 600; color: var(--text); margin: 0 0 10px; }
#mtb-modal p { font-size: var(--fs-md); line-height: 1.55; color: var(--text-2); margin: 0 0 6px; overflow-wrap: anywhere; }
#mtb-modal .mtb-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 18px; flex-wrap: wrap; }
#mtb-modal button { min-height: 44px; padding: 0 18px; border-radius: 4px; font: inherit; font-size: var(--fs-md); cursor: pointer; }
#mtb-modal .mtb-cancel { background: transparent; color: var(--text-dim); border: 1px solid var(--border); }
#mtb-modal .mtb-ok { background: var(--accent); color: #111; border: 1px solid var(--accent); font-weight: 600; }
#mtb-modal button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
/* ── bandeau ── */
.mtb-banner { display: flex; align-items: center; gap: 10px; padding: 6px 20px; font-size: var(--fs-sm); line-height: 1.4; flex-shrink: 0; }
.mtb-banner.warn { background: #2A2200; border-bottom: 1px solid #5A4400; color: #FFD54F; }
.mtb-banner.info { background: color-mix(in srgb, var(--accent) 12%, var(--surface)); border-bottom: 1px solid color-mix(in srgb, var(--accent) 45%, transparent); color: var(--text); }
/* ── sablier ── */
#mtb-spinner { position: fixed; inset: 0; z-index: 2000; background: rgba(0,0,0,.7); display: none; align-items: center; justify-content: center; }
#mtb-spinner.open { display: flex; }
#mtb-spinner .mtb-sbox { background: var(--surface); border: 1px solid var(--accent); border-radius: 10px; padding: 32px 48px; text-align: center; }
#mtb-spinner .mtb-anim { width: 36px; height: 36px; border: 3px solid var(--border); border-top-color: var(--accent); border-radius: 50%; animation: mtbspin .8s linear infinite; margin: 0 auto 16px; }
@keyframes mtbspin { to { transform: rotate(360deg); } }
#mtb-spinner .mtb-smsg { color: var(--text-dim); font-size: var(--fs-md); }
/* ── repli : un seul signe pour la suite ── */
.mtb-chev { display: inline-block; flex: 0 0 auto; width: 0; height: 0; margin: 0 2px;
  border-left: 7px solid var(--accent); border-top: 5px solid transparent; border-bottom: 5px solid transparent;
  transition: transform .15s; }
[aria-expanded="true"] > .mtb-chev, [aria-expanded="true"] > * > .mtb-chev,
details[open] > summary > .mtb-chev { transform: rotate(90deg); }
/* ── menu des actions rares de la barre du bas ── */
.mtb-menu-wrap { position: relative; display: inline-block; }
.mtb-menu-btn::after { content: ' \\25B4'; }
.mtb-menu { position: absolute; left: 0; bottom: calc(100% + 6px); z-index: 1400; min-width: 240px;
  display: flex; flex-direction: column; background: var(--surface); border: 1px solid var(--border);
  border-radius: 4px; box-shadow: 0 6px 18px rgba(0,0,0,.5); }
.mtb-menu[hidden] { display: none; }
.mtb-menu > button { all: unset; box-sizing: border-box; min-height: 44px; padding: 0 14px; display: flex;
  align-items: center; color: var(--text); font-size: var(--fs-md); cursor: pointer; }
.mtb-menu > button + button { border-top: 1px solid var(--border); }
.mtb-menu > button:hover, .mtb-menu > button:focus-visible { background: var(--surface-2, rgba(255,255,255,.04)); }
.mtb-menu > button:disabled { opacity: .4; cursor: default; }
/* ── largeur maximale d'un champ (I1) : aucun champ de saisie (hors cases, curseurs, fichiers), liste ou sélecteur ne dépasse 480 px,
   à aucun palier ; on montre plus de colonnes, on n'étire pas les champs. :where() : aucune force, une règle d'un outil l'emporte ── */
:where(input:not([type="checkbox"]):not([type="radio"]):not([type="hidden"]):not([type="range"]):not([type="file"]), select, .tbm-trigger, .combobox-display) { max-width: 480px; }
/* ── page retenue : pas de « tirer pour actualiser » ── */
html, body { overscroll-behavior-y: contain; }
/* ── au doigt : tout ce qui se touche fait au moins 44 px de haut et de large (cases à cocher, boutons radio et champs
   cachés exclus : la case a sa règle dans le bloc du téléphone, son étiquette est ici) ; !important, pour que la règle vaille sur une taille posée localement par un id ou une classe ── */
@media (pointer: coarse) {
  button, select, [role="button"], .tbm-trigger, .combobox-display, .combobox-cell, .chip,
  input:not([type="checkbox"]):not([type="radio"]):not([type="hidden"]) { min-height: 44px !important; min-width: 44px !important; }
  /* l'étiquette d'une case à cocher fait 44 px de haut au moins (toute la ligne se touche), la case et son texte centrés en hauteur */
  label:has(input[type="checkbox"]) { box-sizing: border-box; min-height: 44px !important; align-items: center; }
}
`;
  const MTB_MS = { success: 2000, info: 3000, warn: 5000, error: 6000 };
  let mtbTimer = null;
  let mtbClose = null;   /* ferme la fenêtre ouverte et rend son choix ; null si aucune n'est ouverte */
  let mtbToastEl = null, mtbModalEl = null, mtbSpinEl = null;

  function mtbMount() {
    const st = document.createElement('style');
    st.setAttribute('data-mtb', '');
    st.textContent = MTB_CSS;
    document.head.insertBefore(st, document.head.firstChild);
    const mk = html => { const d = document.createElement('div'); d.innerHTML = html.trim(); return d.firstChild; };
    mtbToastEl = document.body.appendChild(mk('<div id="mtb-toast" role="status" aria-live="polite"><span class="mtb-ico"></span><span class="mtb-txt"></span></div>'));
    /* Une erreur ou un avertissement se ferme d'un toucher ; success et info ont pointer-events: none (jamais touchés). */
    mtbToastEl.addEventListener('pointerdown', () => { clearTimeout(mtbTimer); mtbToastEl.className = ''; });
    mtbModalEl = document.body.appendChild(mk('<div id="mtb-modal" role="dialog" aria-modal="true" aria-labelledby="mtb-modal-title"><div class="mtb-box"><h2 id="mtb-modal-title"></h2><p></p><div class="mtb-actions"><button type="button" class="mtb-cancel"></button><button type="button" class="mtb-ok"></button></div></div></div>'));
    mtbSpinEl = document.body.appendChild(mk('<div id="mtb-spinner"><div class="mtb-sbox"><div class="mtb-anim"></div><div class="mtb-smsg"></div></div></div>'));
  }

  /* Un seul toast à la fois : le nouveau remplace l'ancien et relance la minuterie. Posé au-dessus de la barre du bas
     quand elle est affichée (#modifications-bar d'un outil, sinon #wf-bar de l'accueil du shell), à 24 px du bas sinon.
     Un saut de ligne du texte reste un saut de ligne. */
  function mtbShowToast(msg, type) {
    if (!Object.prototype.hasOwnProperty.call(MTB_MS, type)) type = 'info';
    const mod = document.getElementById('modifications-bar');
    const wf = document.getElementById('wf-bar');
    let bar = null;
    if (mod && !mod.classList.contains('hidden') && mod.offsetHeight > 0) bar = mod;
    else if (wf && !wf.classList.contains('in-module') && wf.offsetHeight > 0) bar = wf;
    mtbToastEl.style.setProperty('--mtb-bottom', (bar ? bar.offsetHeight + 12 : 24) + 'px');
    mtbToastEl.querySelector('.mtb-ico').innerHTML = typeof window.mtbIcon === 'function' ? window.mtbIcon(type) : '';
    const txt = mtbToastEl.querySelector('.mtb-txt');
    txt.textContent = '';
    String(msg == null ? '' : msg).split('\n').forEach((line, i) => {
      if (i) txt.appendChild(document.createElement('br'));
      txt.appendChild(document.createTextNode(line));
    });
    mtbToastEl.className = 'show ' + type;
    clearTimeout(mtbTimer);
    mtbTimer = setTimeout(() => { mtbToastEl.className = ''; }, MTB_MS[type]);
  }

  /* Annuler, Échap ou un toucher sur le fond rendent false ; l'action rend true. Une fenêtre déjà ouverte rend false. Un clic dont
     detail dépasse 1 est ignoré sur l'action et sur le fond. Option focus: 'cancel' : le focus initial va à Annuler (sinon à l'action). */
  function mtbShowConfirm(o) {
    if (mtbClose) mtbClose(false);
    o = o || {};
    return new Promise(resolve => {
      const bOk = mtbModalEl.querySelector('.mtb-ok'), bNo = mtbModalEl.querySelector('.mtb-cancel');
      const before = document.activeElement;
      mtbModalEl.querySelector('h2').textContent = o.title || '';
      mtbModalEl.querySelector('p').textContent = o.text || '';
      bOk.textContent = o.ok || '';
      bNo.textContent = o.cancel || '';
      const done = v => {
        if (mtbClose !== done) return;
        mtbClose = null;
        mtbModalEl.classList.remove('open');
        document.removeEventListener('keydown', key, true);
        bOk.onclick = bNo.onclick = mtbModalEl.onclick = null;
        if (before && before.focus && document.contains(before)) { try { before.focus({ preventScroll: true }); } catch (e) {} }
        resolve(v);
      };
      const key = e => {
        if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); done(false); return; }
        if (e.key === 'Tab') {   /* le focus reste entre les deux boutons */
          const a = document.activeElement;
          if (e.shiftKey && a === bNo) { e.preventDefault(); bOk.focus(); }
          else if (!e.shiftKey && a === bOk) { e.preventDefault(); bNo.focus(); }
          else if (a !== bOk && a !== bNo) { e.preventDefault(); bOk.focus(); }
        }
      };
      mtbClose = done;
      bOk.onclick = e => { if (e.detail > 1) return; done(true); };   /* le second clic d'un double clic ne répond jamais à une question */
      bNo.onclick = () => done(false);
      mtbModalEl.onclick = e => { if (e.target === mtbModalEl && !(e.detail > 1)) done(false); };
      document.addEventListener('keydown', key, true);
      mtbModalEl.classList.add('open');
      (o.focus === 'cancel' ? bNo : bOk).focus();
    });
  }

  function mtbShowSpinner(msg) {
    mtbSpinEl.querySelector('.mtb-smsg').textContent = msg || '';
    mtbSpinEl.classList.add('open');
  }
  function mtbHideSpinner() {
    mtbSpinEl.classList.remove('open');
  }

  /* À l'ouverture, le menu s'aligne à gauche de son bouton, sauf si son bord droit dépasserait la fenêtre moins 8 px : il
     s'aligne alors à droite du bouton ; si son bord gauche passait alors sous 8 px, il se pose à 8 px du bord de la fenêtre,
     sa largeur au plus la fenêtre moins 16 px. */
  function mtbMenuPlace(wrap, menu) {
    menu.style.left = ''; menu.style.right = ''; menu.style.maxWidth = '';
    const vw = window.innerWidth, wr = wrap.getBoundingClientRect();
    if (wr.left + menu.offsetWidth <= vw - 8) return;
    menu.style.left = 'auto'; menu.style.right = '0';
    if (wr.right - menu.offsetWidth >= 8) return;
    menu.style.maxWidth = (vw - 16) + 'px';
    menu.style.right = 'auto';
    menu.style.left = (8 - wr.left) + 'px';
  }
  /* Menu des actions rares : ouvre ou ferme la .mtb-menu qui suit le bouton dans son .mtb-menu-wrap. À l'ouverture, le
     focus va au premier bouton du menu qui n'est pas désactivé. */
  function mtbMenuSet(btn, open) {
    const wrap = btn.closest('.mtb-menu-wrap');
    const menu = wrap && wrap.querySelector(':scope > .mtb-menu');
    if (!menu) return;
    menu.hidden = !open;
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    if (open) {
      mtbMenuPlace(wrap, menu);
      const first = Array.prototype.find.call(menu.querySelectorAll(':scope > button'), b => !b.disabled);
      if (first) first.focus();
    }
  }
  function mtbMenuCloseAll(except) {
    document.querySelectorAll('button.mtb-menu-btn[aria-expanded="true"]').forEach(b => { if (b !== except) mtbMenuSet(b, false); });
  }
  /* Le clic sur un bouton du menu garde son propre gestionnaire : le bloc ne l'arrête pas. */
  document.addEventListener('click', e => {
    const tg = e.target && e.target.closest ? e.target : null;
    if (!tg) return;
    const btn = tg.closest('button.mtb-menu-btn');
    if (btn) {
      const open = btn.getAttribute('aria-expanded') !== 'true';
      mtbMenuCloseAll(btn);
      mtbMenuSet(btn, open);
      return;
    }
    const item = tg.closest('.mtb-menu > button');
    if (item) { const w = item.closest('.mtb-menu-wrap'); const b = w && w.querySelector(':scope > button.mtb-menu-btn'); if (b) mtbMenuSet(b, false); return; }
    if (!tg.closest('.mtb-menu-wrap')) mtbMenuCloseAll(null);
  });
  document.addEventListener('keydown', e => {
    if (e.key !== 'Escape') return;
    const b = document.querySelector('button.mtb-menu-btn[aria-expanded="true"]');
    if (!b) return;
    mtbMenuSet(b, false);
    b.focus();
  });

  /* Erreur au champ (I8). Le message s'écrit après l'enveloppe du champ (.input-wrap, .combobox, ou la rangée flex qui le porte
     avec d'autres éléments, un bouton ↺ par exemple), sinon juste après lui (dans la cellule d'un tableau qui le porte seul). La
     valeur tapée reste dans le champ. */
  const mtbDesc = new WeakMap();   /* champ → son aria-describedby d'origine (ou null) */
  const mtbMsgFn = new WeakMap();  /* message → { fn, txt } : la fonction qui rend son texte, et l'élément qui le porte (mtbFieldRelabel) */
  let mtbFieldSeq = 0;
  function mtbFieldMsgOf(field) {
    const id = field.getAttribute('data-mtb-msg');
    return id ? document.getElementById(id) : null;
  }
  function mtbFieldClear(field) {
    try {
      if (!field) return;
      const msg = mtbFieldMsgOf(field);
      if (msg) msg.remove();
      field.classList.remove('mtb-field-err');
      field.removeAttribute('aria-invalid');
      field.removeAttribute('data-mtb-msg');
      const d = mtbDesc.get(field);
      if (d) field.setAttribute('aria-describedby', d); else field.removeAttribute('aria-describedby');
      mtbDesc.delete(field);
    } catch (e) {}
  }
  function mtbFieldError(field, text) {
    try {
      if (!field) return;
      const again = field.classList.contains('mtb-field-err');
      const prev = again ? mtbDesc.get(field) : field.getAttribute('aria-describedby');
      mtbFieldClear(field);
      mtbDesc.set(field, prev || null);
      const msg = document.createElement('div');
      msg.className = 'mtb-field-msg';
      msg.setAttribute('role', 'alert');
      msg.id = 'mtb-fmsg-' + (++mtbFieldSeq);
      const ico = document.createElement('span');
      ico.className = 'mtb-ico';
      ico.innerHTML = typeof window.mtbIcon === 'function' ? window.mtbIcon('error') : '';
      const txt = document.createElement('span');
      const fn = typeof text === 'function' ? text : null;
      let shown = text;
      if (fn) { try { shown = fn(); } catch (e) { shown = ''; } }
      txt.textContent = String(shown == null ? '' : shown);
      if (fn) mtbMsgFn.set(msg, { fn, txt });
      msg.appendChild(ico); msg.appendChild(txt);
      let host = field.closest('.input-wrap, .combobox') || field;
      const par = host.parentNode;
      if (host === field && par && par.nodeType === 1 && par.children.length > 1) {
        const cs = getComputedStyle(par);
        if (/flex/.test(cs.display) && cs.flexDirection.indexOf('row') === 0) host = par;
      }
      host.parentNode.insertBefore(msg, host.nextSibling);
      field.classList.add('mtb-field-err');
      field.setAttribute('aria-invalid', 'true');
      field.setAttribute('data-mtb-msg', msg.id);
      field.setAttribute('aria-describedby', (prev ? prev + ' ' : '') + msg.id);
      field.focus();
      if (field.scrollIntoView) field.scrollIntoView({ block: 'nearest' });
    } catch (e) {}
  }
  /* La langue change : le texte de chaque message de champ encore à l'écran est réécrit par sa fonction ; ni focus ni défilement. */
  function mtbFieldRelabel() {
    try {
      document.querySelectorAll('.mtb-field-msg').forEach(msg => {
        const o = mtbMsgFn.get(msg);
        if (!o) return;
        let v = '';
        try { v = o.fn(); } catch (e) { return; }
        const s = String(v == null ? '' : v);
        if (o.txt.textContent !== s) o.txt.textContent = s;
      });
    } catch (e) {}
  }
  function mtbFieldClearAll(root) {
    try {
      const r = root && root.querySelectorAll ? root : document;
      r.querySelectorAll('.mtb-field-err').forEach(mtbFieldClear);
    } catch (e) {}
  }
  /* La première frappe dans le champ marqué retire la marque ; un toucher ou un Tab qui ne change rien la laisse. */
  document.addEventListener('input', e => {
    const f = e.target && e.target.closest ? e.target.closest('.mtb-field-err') : null;
    if (f) mtbFieldClear(f);
  }, true);

  /* Nom d'un fichier écrit par un outil : <nom d'origine>_<jeton>_AAAAMMJJ-HHMMSS<ext>, heure locale. Les suffixes de cette
     forme qui finissent le nom d'origine (jeton MT, et les anciens jetons radios, swapped, weather, loadout) sont retirés d'abord, tous : un fichier
     déjà sauvegardé par un outil ne voit pas son nom grandir d'un outil à l'autre. Un nom sans suffixe ne change pas. */
  const MTB_STAMPED = /(?:_(?:MT|radios|swapped|weather|loadout)_\d{8}-\d{6})+$/;
  function mtbOutName(original, token, ext, when) {
    const stem = String(original == null ? '' : original).replace(/\.miz$/i, '');
    const base = stem.replace(MTB_STAMPED, '') || stem;
    const d = when || new Date();
    const p2 = n => String(n).padStart(2, '0');
    const stamp = d.getFullYear() + p2(d.getMonth() + 1) + p2(d.getDate()) + '-' + p2(d.getHours()) + p2(d.getMinutes()) + p2(d.getSeconds());
    return base + '_' + token + '_' + stamp + ext;
  }

  if (document.body) mtbMount();
  else document.addEventListener('DOMContentLoaded', mtbMount);
  window.mtbToast = mtbShowToast;
  window.mtbConfirm = mtbShowConfirm;
  window.mtbSpinner = mtbShowSpinner;
  window.mtbSpinnerHide = mtbHideSpinner;
  window.mtbOutName = mtbOutName;
  window.mtbFieldError = mtbFieldError;
  window.mtbFieldClear = mtbFieldClear;
  window.mtbFieldClearAll = mtbFieldClearAll;
  window.mtbFieldRelabel = mtbFieldRelabel;
})();
"""


def build_block():
    """Le texte du bloc, délimité par ses deux commentaires, avec un saut de ligne final."""
    return BLOCK_BEGIN + _JS + BLOCK_END + '\n'
