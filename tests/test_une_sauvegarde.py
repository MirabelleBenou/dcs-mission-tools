"""Une mission, une sauvegarde : ce que les outils écrivent dans la mission de travail du shell, et le fichier téléchargé.

Passe par le shell construit (dist/dcs_mission_tools.html : le reconstruire avant), dans un Chromium, en français, à 1280 x 900,
sur tests/fixtures/demo_mission.miz (et pydcs.miz). Chaque valeur est relue dans le .miz écrit, par un interpréteur Lua indépendant.
Demande pytest, playwright, lupa et un Chromium pour Playwright.
"""
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'tests'))
import allers_retours as ar  # noqa: E402
import miz_diff  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

DIST = ROOT / 'dist' / 'dcs_mission_tools.html'
DEMO = ROOT / 'tests' / 'fixtures' / 'demo_mission.miz'
PYDCS = ROOT / 'tests' / 'fixtures' / 'pydcs.miz'


@pytest.fixture(scope='module')
def browser():
    assert DIST.is_file(), 'construire dist/ avant : python3 build_mission_tools.py'
    with sync_playwright() as pw:
        chromium = pw.chromium.launch(args=['--no-sandbox'])
        yield chromium
        chromium.close()


class Suite:
    """La page du shell, mission de démonstration chargée à l'accueil ; `frame` est l'outil affiché."""

    def __init__(self, browser, out):
        self.errors, self.downloads, self.out = [], [], out
        self.ctx, tool_page = ar.new_page(browser, self.errors)
        self.page = tool_page._page
        self.page.on('download', lambda d: self.downloads.append(d))
        self.page.goto(DIST.as_uri())
        self.page.set_input_files('#wf-file-input', str(DEMO))
        self.page.wait_for_function("!document.querySelector('#wf-filename').classList.contains('empty')")
        self.frame = None
        self.mod = None

    def open(self, mod, mission=True):
        self.page.locator(f'.module-card[aria-label="{ar.NAMES[mod]}"]').click()
        self.page.wait_for_selector(f'#iframe-{mod}', state='attached')
        self.frame = self.page.locator(f'#iframe-{mod}').element_handle().content_frame()
        self.frame.wait_for_function("document.readyState === 'complete' && !!window.MT_TOOL", timeout=60000)
        if mission:
            self.frame.wait_for_function('!!UI_STATE.model', timeout=60000)
        self.frame.wait_for_function(ar.SPINNER_DONE, timeout=60000)
        self.mod = mod

    def back(self):
        self.frame.locator('.mt-back-injected').click()

    def at_home(self):
        self.page.wait_for_selector('#landing', state='visible', timeout=60000)

    def leave(self):
        self.back()
        self.at_home()

    def value(self, selector):
        return self.frame.locator(selector).input_value()

    def type_in(self, selector, text):
        field = self.frame.locator(selector).first
        field.fill(text)
        field.press('Tab')

    def save(self, button):
        """Un clic sur « Sauvegarder » (de l'accueil ou de l'outil affiché) ; rend le chemin du fichier téléchargé."""
        with self.page.expect_download(timeout=60000) as info:
            button.click()
        path = self.out / f'saved_{len(self.downloads)}.miz'
        info.value.save_as(path)
        return path

    def save_home(self):
        return self.save(self.page.locator('#wf-btn-save'))

    def answer(self, button):
        """La fenêtre du shell : son titre, puis un clic sur '.mtb-ok' ou '.mtb-cancel'."""
        self.page.wait_for_selector('#mtb-modal.open')
        title = self.page.locator('#mtb-modal h2').inner_text()
        self.page.click('#mtb-modal ' + button)
        self.page.wait_for_selector('#mtb-modal', state='hidden')
        return title

    def counter(self):
        return ' '.join(self.frame.locator('#mod-count').inner_text().split())

    def recap(self):
        return ' '.join(self.page.locator('#wf-recap').inner_text().split())

    def close(self):
        self.ctx.close()


@pytest.fixture
def suite(browser, tmp_path):
    s = Suite(browser, tmp_path)
    yield s
    s.close()


def read(miz):
    """La table mission d'un .miz."""
    with zipfile.ZipFile(miz) as z:
        return miz_diff.lua_load(z.read('mission').decode('utf-8'), 'mission')


def values(node, key):
    """Toutes les valeurs rangées sous `key`, à toute profondeur."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k == key:
                yield v
            yield from values(v, key)


def frequencies(miz):
    """Les fréquences des postes radio de toutes les unités."""
    found = []
    for radios in values(read(miz), 'Radio'):
        for radio in radios.values():
            found.extend(radio.get('channels', {}).values())
    return found


def ground_speed(miz):
    return read(miz)['weather']['wind']['atGround']['speed']


def edit_radio(s):
    """CPE : le premier canal + 0,5 MHz ; rend la nouvelle fréquence."""
    field = s.frame.locator('.freq-input:not([disabled])').first
    new = float(field.input_value()) + 0.5
    s.type_in('.freq-input:not([disabled])', f'{new:.3f}')
    return new


def without_error(s):
    assert s.errors == []


def test_two_tools_left_then_one_save_at_home(suite):
    s = suite
    assert not s.page.locator('#wf-btn-save').is_enabled()
    s.open('cp')
    frequency = edit_radio(s)
    s.leave()
    s.open('wx')
    s.type_in('#f-wind-ground-speed', '7')
    s.leave()
    assert s.downloads == []
    assert s.recap() == '2 modifications à sauvegarder · C·P 1 · W·X 1'
    saved = s.save_home()
    assert len(s.downloads) == 1
    assert '_MT_' in s.downloads[0].suggested_filename
    assert frequency in frequencies(saved) and ground_speed(saved) == 7
    with zipfile.ZipFile(saved) as z, zipfile.ZipFile(DEMO) as origin:
        assert sorted(z.namelist()) == sorted(origin.namelist())
        assert all(z.read(n) == origin.read(n) for n in z.namelist() if n != 'mission')
        assert {i.compress_type for i in z.infolist()} == {zipfile.ZIP_DEFLATED}
    assert s.recap() == '' and not s.page.locator('#wf-btn-save').is_enabled()
    without_error(s)


def test_a_tool_reopened_loses_nothing_and_counts_a_value_once(suite):
    s = suite
    s.open('wx')
    s.type_in('#f-wind-ground-speed', '7')
    s.leave()
    s.open('wx')
    assert s.counter() == '0 modification · 1 déjà dans la mission'
    s.type_in('#f-wind-ground-speed', '9')
    s.type_in('#f-time', '14:45')
    assert s.counter() == '2 modifications · 1 déjà dans la mission'
    s.leave()
    s.open('cp')
    frequency = edit_radio(s)
    s.leave()
    assert s.recap() == '3 modifications à sauvegarder · C·P 1 · W·X 2'
    saved = s.save_home()
    assert ground_speed(saved) == 9 and read(saved)['start_time'] == 14 * 3600 + 45 * 60
    assert frequency in frequencies(saved)
    without_error(s)


def test_save_in_a_tool_with_nothing_pending(suite):
    s = suite
    s.open('cp')
    frequency = edit_radio(s)
    s.leave()
    s.open('wx')
    button = s.frame.locator('#btn-save')
    assert button.is_enabled() and button.get_attribute('title') == 'Sauvegarder 1 modification'
    assert s.counter() == '0 modification · 1 déjà dans la mission'
    saved = s.save(button)
    assert frequency in frequencies(saved)
    s.frame.wait_for_function("/show success/.test(document.getElementById('mtb-toast').className)")
    assert 'sauvegardé — 1 modification (C·P 1)' in s.frame.locator('#mtb-toast').inner_text()
    assert not button.is_enabled() and s.counter() == '0 modification'
    assert len(s.downloads) == 1
    without_error(s)


def test_a_failed_write_keeps_everything(suite):
    s = suite
    s.open('wx')
    s.type_in('#f-wind-ground-speed', '7')
    s.frame.evaluate("() => { window.__control = retokenizeSafety; window.retokenizeSafety = () => { throw new Error('essai'); }; }")
    s.back()
    s.frame.wait_for_function("/show error/.test(document.getElementById('mtb-toast').className)")
    assert s.page.locator('#module-view').is_visible() and not s.page.locator('#landing').is_visible()
    assert s.frame.evaluate('[UI_STATE.edits.windGroundSpeed, UI_STATE.model.weather.wind.atGround.speed.value !== 7]') == [7, True]
    assert s.page.evaluate("[MT_SHELL.state('wx').inMission, document.getElementById('wf-btn-revert').disabled]") == [0, True]
    assert s.downloads == []
    assert s.errors and all(e.startswith('console.error') for e in s.errors)
    s.frame.evaluate('() => { window.retokenizeSafety = window.__control; }')
    s.leave()
    assert s.recap() == '1 modification à sauvegarder · W·X 1'
    assert ground_speed(s.save_home()) == 7


@pytest.mark.parametrize('way', ['button', 'browser'])
def test_a_refused_value_asks_before_leaving(suite, way):
    s = suite
    depart = s.back if way == 'button' else (lambda: s.page.evaluate('history.back()'))
    s.open('wx')
    direction = s.value('#f-wind-2000-dir')
    s.type_in('#f-wind-ground-speed', '7')
    s.type_in('#f-wind-2000-dir', '999')
    depart()
    assert s.answer('.mtb-cancel') == 'Quitter sans cette valeur ?'
    assert s.page.locator('#module-view').is_visible()
    s.frame.wait_for_function("document.activeElement.id === 'f-wind-2000-dir'")
    assert s.value('#f-wind-2000-dir') == '999'
    assert s.page.evaluate("history.state.mt") == 'tool'
    depart()
    s.answer('.mtb-ok')
    s.at_home()
    assert s.page.evaluate("history.state.mt") == 'home'
    assert s.recap() == '1 modification à sauvegarder · W·X 1'
    s.open('wx')
    assert s.value('#f-wind-2000-dir') == direction
    assert s.frame.locator('.mtb-field-err').count() == 0
    s.leave()
    saved = s.save_home()
    assert ground_speed(saved) == 7
    assert str(int(read(saved)['weather']['wind']['at2000']['dir'])) == str(int(float(direction)))
    without_error(s)


def test_back_to_the_original_mission_then_clear(suite):
    s = suite
    revert, clear = s.page.locator('#wf-btn-revert'), s.page.locator('#wf-btn-clear')
    assert not revert.is_enabled()
    s.open('wx')
    speed = s.value('#f-wind-ground-speed')
    s.type_in('#f-wind-ground-speed', '7')
    s.leave()
    revert.click()
    assert s.answer('.mtb-cancel') == "Revenir à la mission d'origine ?"
    assert s.recap() == '1 modification à sauvegarder · W·X 1'
    revert.click()
    s.answer('.mtb-ok')
    assert s.recap() == '' and not revert.is_enabled()
    s.open('wx')
    assert s.value('#f-wind-ground-speed') == speed
    assert s.counter() == '0 modification'
    assert s.frame.locator('#main-ui .modified').count() == 0
    s.type_in('#f-wind-ground-speed', '9')
    s.leave()
    clear.click()
    assert s.answer('.mtb-ok') == 'Vider le fichier de travail ?'
    assert s.recap() == '' and not clear.is_enabled() and not revert.is_enabled()
    s.open('wx', mission=False)
    assert s.frame.locator('#drop-zone').is_visible()
    assert s.frame.evaluate('UI_STATE.model === null')
    without_error(s)


def load_at_home(s, path):
    s.page.set_input_files('#wf-file-input', str(path))
    s.page.wait_for_function(f"document.querySelector('#wf-filename').textContent === '{path.name}'")


def browser_back(s):
    s.page.evaluate('history.back()')


def test_opening_the_weather_tool_changes_nothing(suite, tmp_path):
    s = suite
    rain = tmp_path / 'rain.miz'
    with zipfile.ZipFile(PYDCS) as origin, zipfile.ZipFile(rain, 'w') as z:
        for name in origin.namelist():
            data = origin.read(name)
            if name == 'mission':
                assert b'["iprecptns"]=0,' in data
                data = data.replace(b'["iprecptns"]=0,', b'["iprecptns"]=1,')
            z.writestr(name, data)
    load_at_home(s, rain)
    s.open('wx')
    precip = s.frame.locator('#f-precip')
    assert precip.input_value() == '1' and not precip.is_enabled() and precip.get_attribute('title')
    assert s.frame.evaluate('MT_TOOL.keys()') == []
    s.leave()
    assert s.recap() == '' and not s.page.locator('#wf-btn-save').is_enabled()
    s.open('wx')
    s.type_in('#f-wind-ground-speed', '7')
    s.leave()
    assert s.recap() == '1 modification à sauvegarder · W·X 1'
    assert read(s.save_home())['weather']['clouds']['iprecptns'] == 1
    without_error(s)


def test_a_tool_is_not_left_while_it_reads(suite):
    s = suite
    s.open('wx')
    s.leave()
    load_at_home(s, PYDCS)
    s.frame.evaluate("() => { const load = JSZip.loadAsync.bind(JSZip); JSZip.loadAsync = (...a) => "
                     "new Promise(go => { window.__go = go; }).then(() => load(...a)); }")
    s.page.locator(f'.module-card[aria-label="{ar.NAMES["wx"]}"]').click()
    s.frame.wait_for_function('!!window.__go')
    browser_back(s)
    s.page.wait_for_function("history.state.mt === 'tool'")
    assert s.page.locator('#module-view').is_visible() and not s.page.locator('#landing').is_visible()
    s.frame.evaluate('() => window.__go()')
    s.frame.wait_for_function('!MT_TOOL.busy() && !!UI_STATE.model')
    s.leave()
    s.page.locator('#wf-btn-clear').click()
    s.open('wx', mission=False)
    assert s.frame.evaluate('UI_STATE.model === null')
    without_error(s)


def test_browser_back_answers_the_tool_question_with_no(suite):
    s = suite
    s.open('wx')
    s.type_in('#f-wind-ground-speed', '7')
    s.frame.locator('#btn-revert-all').click()
    s.frame.wait_for_selector('#mtb-modal.open')
    browser_back(s)
    s.frame.wait_for_selector('#mtb-modal', state='hidden')
    s.page.wait_for_function("history.state.mt === 'tool'")
    assert s.page.locator('#module-view').is_visible()
    assert s.frame.evaluate('UI_STATE.edits') == {'windGroundSpeed': 7}
    assert s.page.evaluate("MT_SHELL.state('wx').inMission") == 0
    without_error(s)


def test_a_file_picked_in_a_tool_is_read_once(suite):
    s = suite
    s.page.locator('#wf-btn-clear').click()
    s.open('wx', mission=False)
    s.frame.evaluate("() => { window.__reads = 0; document.getElementById('file-input').addEventListener('change', e => { "
                     "const file = e.target.files[0]; const bytes = file.arrayBuffer.bind(file); file.arrayBuffer = () => "
                     "++window.__reads > 1 ? Promise.reject(new Error('essai')) : bytes(); }, true); }")
    s.frame.locator('#file-input').set_input_files(str(DEMO))
    s.page.wait_for_function(f"document.querySelector('#wf-filename').textContent === '{DEMO.name}'")
    assert s.frame.evaluate('[window.__reads, !!UI_STATE.model]') == [1, True]
    without_error(s)
