"""Les canaux radio du Comm Plan Editor en grille, et l'exception de la garde des paliers pour les conditions `@container canaux`.

Passe par le shell construit (dist/dcs_mission_tools.html : le reconstruire avant), dans un Chromium, à 1024 x 768 tactile et
1280 x 900 à la souris, sur tests/fixtures/demo_mission.miz. Demande pytest, playwright, lupa et un Chromium pour Playwright.
"""
import importlib.util
import sys

import pytest

from test_une_sauvegarde import DEMO, DIST, ROOT, Suite, ar, browser, without_error  # noqa: F401  (fixtures)

sys.path.insert(0, str(ROOT))

SCREENS = {'touch': (1024, 768), 'mouse': (1280, 900)}

# Tous les types cassés en variantes, ceux dont les slots se ressemblent compris
SPLIT_ALL = """() => {
  UI_STATE.typeViews.forEach(v => {
    v.convention.isUniform = false;
    UI_STATE.cardStates.set(v.type, { expanded: true, splitIntoVariants: true });
  });
  renderCards();
  return document.fonts.ready.then(() => true);
}"""

GRIDS = """() => {
  const ctx = document.createElement('canvas').getContext('2d');
  return Array.from(document.querySelectorAll('.radio-table tbody')).map(tbody =>
    Array.from(tbody.querySelectorAll('.freq-input')).map(input => {
      const s = getComputedStyle(input), r = input.getBoundingClientRect();
      ctx.font = `${s.fontStyle} ${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
      return { x: r.left, y: r.top, value: input.value, text: ctx.measureText(input.value || input.placeholder).width,
               // La place entre les marges intérieures, d'après la boîte : clientWidth d'un champ de saisie les retire déjà dans Chromium
               room: r.width - parseFloat(s.borderLeftWidth) - parseFloat(s.borderRightWidth)
                     - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) };
    }));
}"""


class Screen(Suite):
    """La suite de test_une_sauvegarde, à la taille d'un écran donné, au doigt ou à la souris."""

    def __init__(self, browser, out, kind):
        width, height = SCREENS[kind]
        touch = kind == 'touch'
        self.errors, self.downloads, self.out = [], [], out
        self.ctx = browser.new_context(viewport={'width': width, 'height': height}, has_touch=touch, is_mobile=touch,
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


@pytest.fixture(params=list(SCREENS))
def screen(request, browser, tmp_path):
    s = Screen(browser, tmp_path, request.param)
    s.kind = request.param
    s.open('cp')
    assert s.frame.evaluate("matchMedia('(pointer: coarse)').matches") == (s.kind == 'touch')
    yield s
    s.close()


def test_every_type_split_into_variants_is_a_grid_read_down_then_across(screen):
    s = screen
    s.frame.evaluate(SPLIT_ALL)
    grids = s.frame.evaluate(GRIDS)
    assert len(grids) == 16  # 8 slots, 2 postes chacun
    for fields in grids:
        columns = sorted({round(f['x']) for f in fields})
        assert len(columns) >= 2, fields
        top = fields[0]['y']
        for f in fields:
            assert f['value'] and f['text'] <= f['room'], f
        for before, f in zip(fields, fields[1:]):
            below = round(f['x']) == round(before['x']) and f['y'] > before['y']
            next_column = columns.index(round(f['x'])) == columns.index(round(before['x'])) + 1 and abs(f['y'] - top) < 1
            assert below or next_column, (before, f)
    without_error(s)


def test_a_modified_frequency_is_marked_and_undone(screen):
    s = screen
    fields = s.frame.locator('.freq-input[data-field="frequency"]')
    field = fields.nth(0)
    cell = s.frame.locator('.radio-table .freq-cell').nth(0)
    undo = cell.locator('.btn-undo-cell')
    original = field.input_value()
    assert not undo.is_visible()
    field.fill(f'{float(original) + 0.5:.3f}')
    field.press('Tab')
    assert fields.nth(1).evaluate('e => e === document.activeElement')
    amber = s.frame.evaluate("""() => { const d = document.createElement('div'); d.style.background = 'var(--amber-dim)';
        document.body.appendChild(d); const c = getComputedStyle(d).backgroundColor; d.remove(); return c; }""")
    s.frame.wait_for_function("c => getComputedStyle(document.querySelector('.freq-input.modified')).backgroundColor === c", arg=amber)
    assert undo.is_visible()
    button, box = undo.bounding_box(), field.bounding_box()
    assert button['x'] + button['width'] <= box['x'] + 0.5 and abs(button['y'] - box['y']) < 0.5
    if s.kind == 'touch':
        assert round(button['width']) == 44 and round(button['height']) == 44 and round(box['height']) == 44
    undo.click()
    assert field.input_value() == original and not undo.is_visible()
    assert s.counter().startswith('0 ')
    without_error(s)


def test_only_the_container_queries_of_the_channels_escape_the_width_guard():
    spec = importlib.util.spec_from_file_location('build_mission_tools_g', ROOT / 'build_mission_tools.py')
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    assert build.check_paliers_text('@container canaux (min-width: 252px) { }', 'x') is None
    for refused in ('@container (min-width: 252px) { }', '@media (min-width: 252px) { }'):
        assert build.check_paliers_text(refused, 'x') is not None, refused
