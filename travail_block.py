#!/usr/bin/env python3
"""Bloc « MISSION DE TRAVAIL » — une seule source pour ce que les quatre outils de Mission Tools font avec le shell.

Le shell garde la mission d'origine, la mission de travail (l'origine plus tout ce que les outils ont écrit) et, par outil, les
modifications à sauvegarder. Un outil ne télécharge plus rien : il écrit ses modifications en cours dans la mission de travail
(window.MT_SHELL.commit), et « Sauvegarder » demande au shell de télécharger la mission entière (window.MT_SHELL.download).
Le bloc pose window.mtw, dont le module se sert :
  - mtw.tool(cfg)        définit window.MT_TOOL, ce que le shell appelle : open(file), close(), keys(), refused(), dropRefused(),
                         write(), repack(bytes), refresh(). cfg = {id, load(file) -> Promise<bool>, close(), keys() -> [],
                         dropRefused(), prepare() -> Promise<{blob, apply()}> (blob null : aucun changement effectif),
                         refresh() (le compteur du module, qui appelle mtw.paint), noChange (clé du toast, facultative)}.
  - mtw.paint()          après le compteur du module : la note « … déjà dans la mission » et le bouton « Sauvegarder ».
  - mtw.save()           le geste « Sauvegarder » de l'outil.
  - mtw.userLoad(file)   un .miz choisi par la personne dans l'outil ; mtw.loadAnother() : « Charger un autre .miz ».
  - mtw.zip(texte, autres) le .miz sans compression.
L'écriture est tout ou rien : texte patché, contrôles, relecture du modèle et archive réussissent d'abord, puis le commit ; alors
seulement l'outil prend le nouveau modèle. Le bloc attend du module les fonctions t et tn, JSZip et le bloc des messages ; il ne
les appelle qu'à l'usage, il peut donc précéder leur script.
Le bloc est identique à l'octet dans les quatre modules, et absent du shell : build_mission_tools.py le garde (build en code 1
sinon).

Usage (par le build) : from travail_block import build_block ; texte = build_block()
"""

BLOCK_BEGIN = '/* ===== MISSION DE TRAVAIL ===== */'
BLOCK_END = '/* ===== FIN DE LA MISSION DE TRAVAIL ===== */'

_JS = r"""
/* Écrire les modifications dans la mission de travail du shell, et demander son téléchargement. */
(function () {
  if (window.mtw) return;
  const CSS = '@media (max-width: 719px) { .mtw-note { display: none; } }';
  let cfg = null;
  let writing = null;     // l'écriture en cours (une seule à la fois)
  let saving = false;     // le geste « Sauvegarder » en cours
  let confirmed = false;  // la perte est déjà acceptée par « Charger un autre .miz »
  const sh = () => window.parent.MT_SHELL;
  const total = () => sh().state(cfg.id).total;

  function zip(mission, others) {
    const z = new JSZip();
    z.file('mission', mission);
    Object.entries(others || {}).forEach(([name, data]) => z.file(name, data, { createFolders: false }));
    return z.generateAsync({ type: 'blob', compression: 'STORE' });
  }

  function paint() {
    if (!cfg) return;
    const st = sh().state(cfg.id);
    const count = document.getElementById('mod-count');
    const old = count.querySelector('.mtw-note');
    if (old) old.remove();
    if (st.note) {
      const note = document.createElement('span');
      note.className = 'mtw-note';
      note.textContent = ' · ' + st.note;
      count.appendChild(note);
    }
    const btn = document.getElementById('btn-save');
    btn.disabled = saving || st.total === 0;
    btn.title = st.total ? tn('footer.save.titleEnabled', st.total) : t('footer.save.titleDisabled');
  }

  function refresh() { if (window.UI_STATE.model) cfg.refresh(); }

  function blur() { const a = document.activeElement; if (a && a !== document.body && a.blur) a.blur(); }

  function write() {
    if (writing) return writing;
    blur();   // une saisie pas encore validée l'est avant de lire les modifications
    const keys = cfg.keys();
    if (!keys.length) return Promise.resolve(true);
    mtbSpinner(t('spinner.patching'));
    writing = (async () => {
      try {
        await new Promise(r => setTimeout(r, 0));   // le sablier s'affiche avant le calcul
        const step = await cfg.prepare();
        if (step.blob && !(await sh().commit(cfg.id, step.blob, keys))) throw new Error('la mission de travail a refusé l\'écriture');
        step.apply();
        return true;
      } catch (e) {
        console.error('[M·T] Écriture :', e);
        mtbToast(t('toast.writeError'), 'error');
        return false;
      } finally {
        writing = null;
        mtbSpinnerHide();
        refresh();
      }
    })();
    return writing;
  }

  async function save() {
    if (saving) return;
    // Une saisie refusée attend sa correction : rien n'est écrit, le premier champ marqué reprend le focus (I8).
    const bad = document.querySelector('.mtb-field-err');
    if (bad) { bad.focus(); return; }
    saving = true;
    try {
      if (cfg.keys().length) {
        if (!(await write())) return;
        if (!total()) { if (cfg.noChange) mtbToast(t(cfg.noChange), 'info'); return; }
      }
      const res = await sh().download();
      if (res.message) mtbToast(res.message, res.ok ? 'success' : 'error');
    } finally {
      saving = false;
      refresh();
    }
  }

  function askLost() {
    return mtbConfirm({
      title:  t('confirm.pendingLost.title'),
      text:   t('confirm.pendingLost'),
      ok:     t('confirm.pendingLost.ok'),
      cancel: t('confirm.pendingLost.cancel')
    });
  }

  async function userLoad(file) {
    if (!confirmed && total() > 0 && !(await askLost())) return;
    if (!(await cfg.load(file))) return;
    confirmed = false;
    await sh().adopt(cfg.id, file.name, new Uint8Array(await file.arrayBuffer()));
    refresh();
  }

  async function loadAnother() {
    if (total() > 0) {
      if (!(await askLost())) return;
      confirmed = true;
    }
    cfg.close();
  }

  function tool(options) {
    cfg = options;
    const st = document.createElement('style');
    st.textContent = CSS;
    document.head.appendChild(st);
    window.MT_TOOL = {
      async open(file) {
        confirmed = false;
        const ok = await cfg.load(file);
        if (!ok) cfg.close();   // jamais un modèle d'une autre mission à l'écran
        refresh();
        return ok;
      },
      close() { confirmed = false; cfg.close(); },
      keys: () => cfg.keys(),
      refused: () => Array.from(document.querySelectorAll('.mtb-field-err'), el => {
        const msg = document.getElementById(el.getAttribute('data-mtb-msg'));
        return msg ? msg.lastChild.textContent : '';
      }),
      dropRefused: () => cfg.dropRefused(),
      // Pendant un « Sauvegarder », un départ de l'outil attend : rien n'est écrit deux fois.
      write: () => saving ? Promise.resolve(false) : write(),
      async repack(bytes) {
        const z = await JSZip.loadAsync(bytes);
        return z.generateAsync({ type: 'blob', compression: 'DEFLATE', compressionOptions: { level: 6 } });
      },
      refresh
    };
  }

  window.mtw = { tool, paint, save, userLoad, loadAnother, zip };
})();
"""


def build_block():
    """Le texte du bloc, délimité par ses deux commentaires, avec un saut de ligne final."""
    return BLOCK_BEGIN + _JS + BLOCK_END + '\n'


if __name__ == '__main__':
    print(build_block(), end='')
