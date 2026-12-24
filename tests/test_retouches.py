"""Les champs à 16 px au téléphone, le bouton qui confirme une perte et le ↺ d'un canal « — mixte — » du Comm Plan Editor.

Passe par le shell construit (dist/dcs_mission_tools.html : le reconstruire avant), dans un Chromium, sur
tests/fixtures/demo_mission.miz : à 360 x 740 tactile pour les champs, à 1280 x 900 à la souris pour le reste.
Demande pytest, playwright, lupa et un Chromium pour Playwright.
"""
import json

import pytest

from test_une_sauvegarde import DEMO, DIST, Suite, ar, browser, suite, without_error  # noqa: F401  (fixtures)


class Phone(Suite):
    """La suite de test_une_sauvegarde sur un téléphone de 360 x 740."""

    def __init__(self, browser, out):
        self.errors, self.downloads, self.out = [], [], out
        self.ctx = browser.new_context(viewport={'width': 360, 'height': 740}, has_touch=True, is_mobile=True,
                                       accept_downloads=True, locale='fr-FR')
        self.page = self.ctx.new_page()
        self.page.set_default_timeout(120000)
        self.page.on('pageerror', lambda e: self.errors.append('pageerror ' + str(e)[:200]))
        self.page.on('console', lambda m: self.errors.append('console.error ' + m.text[:200]) if m.type == 'error' else None)
        self.page.add_init_script(ar.FR)
        self.page.goto(DIST.as_uri())
        self.page.set_input_files('#wf-file-input', str(DEMO))
        self.page.wait_for_function("!document.querySelector('#wf-filename').classList.contains('empty')")
        self.frame = None
        self.mod = None


@pytest.fixture
def phone(browser, tmp_path):
    s = Phone(browser, tmp_path)
    yield s
    s.close()


# Les champs de saisie visibles, et tout ce qui est champ ou liste et dépasse l'écran
FIELDS = """() => {
  const ctx = document.createElement('canvas').getContext('2d');
  const visible = e => e.checkVisibility() && e.getBoundingClientRect().width > 1;
  const fields = Array.from(document.querySelectorAll(
      'input:not([type=checkbox]):not([type=radio]):not([type=hidden]):not([type=file]):not([type=range]), textarea'))
    .filter(visible).map(e => {
      const s = getComputedStyle(e), r = e.getBoundingClientRect();
      const p = e.value ? s : getComputedStyle(e, '::placeholder');
      ctx.font = `${p.fontStyle} ${p.fontWeight} ${p.fontSize} ${p.fontFamily}`;
      return { id: e.id || e.className, size: parseFloat(s.fontSize), text: ctx.measureText(e.value || e.placeholder).width,
               room: r.width - parseFloat(s.borderLeftWidth) - parseFloat(s.borderRightWidth)
                     - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) };
    });
  const outside = Array.from(document.querySelectorAll('input, textarea, select, .tbm-trigger, #preset-popup, .set-field'))
    .filter(visible).filter(e => { const r = e.getBoundingClientRect(); return r.left < -0.5 || r.right > innerWidth + 0.5; })
    .map(e => e.id || e.className);
  const main = document.getElementById('main-ui');
  const sideways = [document.scrollingElement, main].filter(e => e.scrollWidth > e.clientWidth + 1).map(e => e.id || e.tagName);
  return { fields, outside, sideways };
}"""


def measure(s, *expected):
    """Les champs de l'écran affiché ; `expected` : des identifiants ou classes qui doivent être du nombre."""
    s.frame.evaluate('document.fonts.ready.then(() => true)')
    found = s.frame.evaluate(FIELDS)
    for name in expected:
        assert any(name in f['id'] for f in found['fields']), (s.mod, name, found['fields'])
    for field in found['fields']:
        assert field['size'] >= 16 and field['text'] <= field['room'] + 0.5, (s.mod, field)
    assert found['outside'] == [] and found['sideways'] == [], (s.mod, found['outside'], found['sideways'])


def unfold(s):
    for chip in s.frame.locator('#mph-chips > button.mph-chip').all():
        chip.click()


def test_on_a_360_px_phone_the_fields_are_16_px_and_stay_on_screen(phone):
    s = phone
    s.open('cp')
    unfold(s)
    s.frame.evaluate("""() => { UI_STATE.typeViews.forEach(v => UI_STATE.cardStates.set(v.type, { expanded: true }));
        renderCards(); }""")
    measure(s, 'search-input', 'freq-input')
    s.leave()
    s.open('gu')
    s.frame.evaluate("""() => { const fold = document.getElementById('filters-fold');
        if (fold.getAttribute('aria-expanded') !== 'true') fold.click(); }""")
    measure(s, 'filter-search')
    s.leave()
    s.open('wx')
    measure(s, 'f-date', 'f-time', 'f-base')
    s.frame.locator('#preset-trigger').click()
    s.frame.wait_for_selector('#preset-popup.open')
    measure(s, 'preset-search')
    s.leave()
    s.open('le')
    unfold(s)
    measure(s, 'filter-search')
    s.frame.locator('.type-chk').first.check()
    s.frame.locator('#tab-panel').click()
    s.frame.wait_for_selector('#set-flare')
    measure(s, 'set-fuel', 'set-flare', 'set-chaff')
    without_error(s)


def colour(frame, token):
    return frame.evaluate("""token => { const d = document.createElement('div'); d.style.background = `var(${token})`;
        document.body.appendChild(d); const c = getComputedStyle(d).backgroundColor; d.remove(); return c; }""", token)


def ask_and_cancel(s):
    """La question à l'écran dans l'outil : le fond de son bouton d'action, puis « Annuler »."""
    s.frame.wait_for_selector('#mtb-modal.open')
    background = s.frame.locator('#mtb-modal .mtb-ok').evaluate('e => getComputedStyle(e).backgroundColor')
    s.frame.locator('#mtb-modal .mtb-cancel').click()
    s.frame.wait_for_selector('#mtb-modal', state='hidden')
    return background


def test_the_button_that_confirms_a_loss_is_in_the_warning_colour(suite, tmp_path):
    s = suite
    s.open('cp')
    field = s.frame.locator('.freq-input[data-field="frequency"]:not([data-mixed])').first
    field.fill(f'{float(field.input_value()) + 0.5:.3f}')
    field.press('Tab')
    s.frame.locator('#btn-undo-all').click()
    assert ask_and_cancel(s) == colour(s.frame, '--warn') != colour(s.frame, '--accent')
    s.leave()
    s.open('gu')
    edits = tmp_path / 'edits.json'
    edits.write_text(json.dumps({'format': 'dcs-ground-unit-swapper-edits', 'mizFilename': 'another.miz', 'edits': []}))
    s.frame.locator('#json-file-input').set_input_files(str(edits))
    assert ask_and_cancel(s) == colour(s.frame, '--accent')   # l'import ne perd rien
    ar.pick(s.frame, s.frame.locator('.skill-sel').first, 'Excellent')
    s.frame.locator('#btn-revert-all').click()
    assert ask_and_cancel(s) == colour(s.frame, '--warn')
    without_error(s)


def test_undo_on_a_mixed_channel_shows_mixed_again(suite):
    s = suite
    s.open('cp')
    s.frame.evaluate("""() => { UI_STATE.typeViews.forEach(v => UI_STATE.cardStates.set(v.type, { expanded: true }));
        renderCards(); }""")
    field = s.frame.locator('.freq-input[data-divergent]').first
    cell = s.frame.locator('.radio-table .freq-cell:has(.freq-input[data-divergent])').first
    undo = cell.locator('.btn-undo-cell')
    at_rest = field.evaluate('e => getComputedStyle(e).borderBottomColor')
    assert at_rest == colour(s.frame, '--text-dim')

    def mixed_again(placeholder):
        assert field.input_value() == '' and field.get_attribute('placeholder') == placeholder
        assert field.get_attribute('data-mixed') is not None and not undo.is_visible()
        assert 'modified' not in field.get_attribute('class').split()
        assert s.counter().startswith('0 ')

    def type_a_frequency():
        field.fill(f"{float(field.get_attribute('data-orig')) + 0.5:.3f}")
        field.press('Tab')
        assert not s.counter().startswith('0 ')

    mixed_again('— mixte —')
    type_a_frequency()
    undo.click()
    mixed_again('— mixte —')
    type_a_frequency()
    s.frame.locator('#app-header .header-lang-btn').click()   # les cartes sont redessinées avec la valeur saisie
    s.frame.wait_for_function("document.documentElement.lang === 'en'")
    undo.click()
    mixed_again('— mixed —')
    without_error(s)
