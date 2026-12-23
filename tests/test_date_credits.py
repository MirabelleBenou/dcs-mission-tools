"""La date et l'heure du Weather Editor, les crédits sous un « i », et la saisie refusée du Comm Plan Editor au changement de langue.

Passe par le shell construit (dist/dcs_mission_tools.html : le reconstruire avant), dans un Chromium, à 1280 x 900, sur
tests/fixtures/demo_mission.miz (et une mission qui en dérive). Chaque date et chaque heure est relue dans le .miz écrit.
Demande pytest, playwright, lupa et un Chromium pour Playwright.
"""
import re
import zipfile

import pytest

from test_une_sauvegarde import DEMO, Suite, browser, read, suite, without_error  # noqa: F401  (fixtures)


def open_wx(s):
    s.open('wx')
    s.frame.locator('#f-date:not([disabled])').wait_for()


def language(s):
    """Le drapeau de l'outil affiché."""
    s.frame.locator('#btn-lang').click()


def marked(s, selector):
    return s.frame.locator(selector).get_attribute('aria-invalid') == 'true'


def reason(s, selector):
    message = s.frame.locator(selector).get_attribute('data-mtb-msg')
    return s.frame.locator(f'#{message}').inner_text().strip()


def date_of(miz):
    d = read(miz)['date']
    return d['Year'], d['Month'], d['Day']


def shown_from(miz):
    y, m, d = date_of(miz)
    start = read(miz)['start_time']
    return y, m, d, f'{start // 3600:02d}:{start % 3600 // 60:02d}'


@pytest.mark.parametrize('lang, typed_date, typed_time, expected', [
    ('fr', '21/08/2027', '9h45', (2027, 8, 21, 9, 45)),
    ('fr', '21082027', '0945', (2027, 8, 21, 9, 45)),
    ('fr', '1.7.2027', '630', (2027, 7, 1, 6, 30)),
    ('en', '2027-08-21', '9:45', (2027, 8, 21, 9, 45)),
    ('en', '20270821', '23.05', (2027, 8, 21, 23, 5)),
    ('en', '2028/2/29', '0005', (2028, 2, 29, 0, 5)),
])
def test_date_and_time_are_typed_in_the_language_and_written_in_the_mission(suite, lang, typed_date, typed_time, expected):
    s = suite
    y, m, d, clock = shown_from(DEMO)
    open_wx(s)
    assert s.value('#f-date') == f'{d:02d}/{m:02d}/{y}' and s.value('#f-time') == clock
    if lang == 'en':
        language(s)
        assert s.value('#f-date') == f'{y}-{m:02d}-{d:02d}' and s.value('#f-time') == clock
    s.type_in('#f-date', typed_date)
    s.type_in('#f-time', typed_time)
    year, month, day, hour, minute = expected
    form = f'{day:02d}/{month:02d}/{year}' if lang == 'fr' else f'{year}-{month:02d}-{day:02d}'
    assert s.value('#f-date') == form and s.value('#f-time') == f'{hour:02d}:{minute:02d}'
    assert not marked(s, '#f-date') and not marked(s, '#f-time')
    s.leave()
    saved = s.save_home()
    assert date_of(saved) == (year, month, day) and read(saved)['start_time'] == hour * 3600 + minute * 60
    without_error(s)


def test_impossible_and_empty_entries_are_refused(suite):
    s = suite
    open_wx(s)
    for lang, dates in (('fr', ('31/06/2026', '29/02/2026', '2026-06-14', '14/06/26', '')),
                        ('en', ('2026-06-31', '2026-02-29', '14/06/2026', ''))):
        if lang == 'en':
            language(s)
        for text in dates:
            s.type_in('#f-date', text)
            assert marked(s, '#f-date') and s.value('#f-date') == text, (lang, text)
        for text in ('24:00', '12:60', '12', '6 30', ''):
            s.type_in('#f-time', text)
            assert marked(s, '#f-time') and s.value('#f-time') == text, (lang, text)
        assert s.counter().startswith('0 ')
    # Les ↺ rendent la valeur du fichier, sans marque
    s.frame.evaluate("document.getElementById('rb-date').onclick(); document.getElementById('rb-time').onclick()")
    y, m, d, clock = shown_from(DEMO)
    assert s.value('#f-date') == f'{y}-{m:02d}-{d:02d}' and s.value('#f-time') == clock
    assert not marked(s, '#f-date') and not marked(s, '#f-time')
    without_error(s)


def test_retyping_the_value_of_the_file_changes_nothing(suite):
    s = suite
    open_wx(s)
    y, m, d, clock = shown_from(DEMO)
    s.type_in('#f-date', f'{d}{m:02d}{y}' if d >= 10 else f'{d}/{m}/{y}')
    s.type_in('#f-time', clock.replace(':', 'h'))
    assert s.value('#f-date') == f'{d:02d}/{m:02d}/{y}' and s.value('#f-time') == clock
    assert s.counter().startswith('0 ')
    without_error(s)


def test_language_change_rewrites_a_modified_date_and_keeps_a_refused_one(suite):
    s = suite
    open_wx(s)
    s.type_in('#f-date', '21/08/2027')
    language(s)
    assert s.value('#f-date') == '2027-08-21' and s.counter().startswith('1 ')
    assert 'modified' in s.frame.locator('#f-date').get_attribute('class')
    assert s.frame.locator('#rb-date').is_visible()
    assert s.frame.locator('#f-date').get_attribute('placeholder') == 'YYYY-MM-DD'
    s.type_in('#f-date', '2026-06-31')
    assert reason(s, '#f-date') == 'Date: YYYY-MM-DD, a date that exists.'
    language(s)
    assert s.value('#f-date') == '2026-06-31' and marked(s, '#f-date')
    assert reason(s, '#f-date') == 'Date : JJ/MM/AAAA, une date qui existe.'
    without_error(s)


def test_a_refused_date_that_the_new_language_reads_is_accepted(suite):
    s = suite
    open_wx(s)
    language(s)
    s.type_in('#f-date', '15/06/1987')
    assert marked(s, '#f-date') and s.counter().startswith('0 ')
    language(s)
    assert s.value('#f-date') == '15/06/1987' and not marked(s, '#f-date')
    assert s.frame.locator('.mtb-field-msg').count() == 0
    assert s.counter().startswith('1 ') and s.frame.locator('#rb-date').is_visible()
    assert 'modified' in s.frame.locator('#f-date').get_attribute('class')
    s.leave()
    assert date_of(s.save_home()) == (1987, 6, 15)
    without_error(s)


def test_the_year_zero_is_refused(suite):
    s = suite
    open_wx(s)
    for text in ('01/01/0000', '01010000'):
        s.type_in('#f-date', text)
        assert marked(s, '#f-date') and s.value('#f-date') == text
    language(s)
    for text in ('0000-01-01', '00000101'):
        s.type_in('#f-date', text)
        assert marked(s, '#f-date') and s.value('#f-date') == text
    assert s.counter().startswith('0 ')
    without_error(s)


def test_opening_the_weather_editor_and_changing_language_modifies_nothing(suite):
    s = suite
    open_wx(s)
    language(s)
    language(s)
    language(s)
    assert s.counter().startswith('0 ')
    s.leave()
    assert s.recap() == '' and not s.page.locator('#wf-btn-save').is_enabled()
    without_error(s)


def test_an_untouched_start_time_keeps_its_seconds(suite, tmp_path):
    s = suite
    source = tmp_path / 'seconds.miz'
    with zipfile.ZipFile(DEMO) as origin, zipfile.ZipFile(source, 'w', zipfile.ZIP_DEFLATED) as out:
        for name in origin.namelist():
            data = origin.read(name)
            if name == 'mission':
                text, n = re.subn(r'(\n\t\["start_time"\]=)\d+', r'\g<1>28815', data.decode('utf-8'))
                assert n == 1
                data = text.encode('utf-8')
            out.writestr(name, data)
    s.page.set_input_files('#wf-file-input', str(source))
    s.page.wait_for_function("document.querySelector('#wf-filename').textContent.includes('seconds')")
    open_wx(s)
    assert s.value('#f-time') == '08:00'
    s.type_in('#f-time', '8:00')  # la valeur du fichier : pas une modification
    language(s)
    s.type_in('#f-wind-ground-speed', '7')
    assert s.counter().startswith('1 ')
    s.leave()
    assert read(s.save_home())['start_time'] == 28815
    without_error(s)


def bubble_by_keyboard(target, keyboard, button):
    """Ouvre au clavier, vérifie le Tab jusqu'au premier lien, ferme par Échap : le focus revient au « i »."""
    button.focus()
    keyboard.press('Enter')
    bubble = target.locator('.mtc-pop')
    assert bubble.is_visible() and button.get_attribute('aria-expanded') == 'true'
    text = bubble.inner_text()
    keyboard.press('Tab')
    assert target.evaluate("!!document.activeElement.closest('.mtc-pop') && document.activeElement.tagName === 'A'")
    keyboard.press('Escape')
    assert bubble.count() == 0 and button.get_attribute('aria-expanded') == 'false'
    assert button.evaluate('b => b === document.activeElement')
    keyboard.press(' ')
    assert bubble.count() == 1
    keyboard.press('Escape')
    return text


def test_credits_bubble_on_the_home_screen_and_in_a_tool(browser, tmp_path):
    s = Suite(browser, tmp_path)
    try:
        home = bubble_by_keyboard(s.page, s.page.keyboard, s.page.locator('#credits .mtc-i'))
        assert 'D\'après Mission Tools, de MirabelleBenou et de l\'escadre virtuelle 4th VEAW' in home
        assert s.page.locator('#credits [data-version]').is_visible()
        s.page.evaluate('toggleLang()')
        s.page.locator('#credits .mtc-i').click()
        assert 'Based on Mission Tools by MirabelleBenou and the 4th VEAW virtual wing' in s.page.locator('.mtc-pop').inner_text()
        s.page.locator('.landing-tagline').click()
        assert s.page.locator('.mtc-pop').count() == 0
        # Un outil sans mission : son écran vide
        s.page.locator('#wf-btn-clear').click()
        s.open('wx', mission=False)
        text = bubble_by_keyboard(s.frame, s.page.keyboard, s.frame.locator('.mtb-signature .mtc-i'))
        assert 'D\'après Mission Tools' in text and 'Lucide (ISC)' in text  # la page de test ouvre les outils en français
        # Un clic sur le « i » puis dans la bulle n'ouvre pas le choix d'un fichier
        choosers = []
        s.page.on('filechooser', lambda chooser: choosers.append(chooser))
        s.frame.locator('.mtb-signature .mtc-i').click()
        s.frame.locator('.mtc-pop .mtc-t').click()
        s.page.wait_for_timeout(300)
        assert choosers == [] and s.frame.locator('.mtc-pop').count() == 1
        without_error(s)
    finally:
        s.close()


def test_in_the_composer_the_first_escape_closes_the_bubble_only(suite):
    s = suite
    s.open('le')
    s.frame.locator('.type-chk').first.check()
    s.frame.locator('#btn-compose').click()
    button = s.frame.locator('#cmp-modal .cmp-view .mtc-i')
    button.focus()
    s.page.keyboard.press('Enter')
    assert 'Goldwolf, DCS Reference Guide' in s.frame.locator('.mtc-pop').inner_text()
    s.page.keyboard.press('Escape')
    assert s.frame.locator('.mtc-pop').count() == 0 and s.frame.locator('#cmp-modal .cmp-view').is_visible()
    assert button.evaluate('b => b === document.activeElement')
    s.page.keyboard.press('Escape')
    assert not s.frame.locator('#cmp-overlay').is_visible()
    without_error(s)


def test_refused_frequencies_survive_a_language_change(suite):
    s = suite
    s.open('cp')
    fields = s.frame.locator('.freq-input[data-field="frequency"]:visible')
    typed = {0: '999', 1: '-5'}
    for i, text in typed.items():
        fields.nth(i).fill(text)
        fields.nth(i).press('Tab')

    def refused():
        return [(f.input_value(), f.evaluate('e => document.getElementById(e.dataset.mtbMsg).textContent.trim()'))
                for f in s.frame.locator('.freq-input.mtb-field-err').all()]

    before = refused()
    assert [v for v, _ in before] == ['999', '-5'] and 'hors bande' in before[0][1]
    for expected in ('out of band', 'hors bande'):
        language(s)
        after = refused()
        assert [v for v, _ in after] == ['999', '-5'] and expected in after[0][1]
        assert after[1][1] != '' and (after[1][1] == before[1][1]) == (expected == 'hors bande')
    language(s)
    s.page.wait_for_function("CURRENT_LANG === 'en'")  # le shell suit par l'évènement storage, un instant après l'outil
    s.back()
    assert s.answer('.mtb-cancel') == 'Leave without these 2 values?'
    # La première frappe retire toujours la marque
    fields.nth(0).fill('124')
    assert s.frame.locator('.freq-input.mtb-field-err').count() == 1
    without_error(s)


def test_the_modified_only_filter_keeps_a_refused_frequency_on_language_change(suite):
    s = suite
    s.open('cp')
    cards = s.frame.locator('.type-card')
    first, second = (cards.nth(i).get_attribute('data-type') for i in (0, 2))

    def field(card, i):
        return s.frame.locator(f'.type-card[data-type="{card}"] .freq-input').nth(i)

    for card in (first, second):
        new = f"{float(field(card, 0).input_value()) + 0.5:.3f}"
        field(card, 0).fill(new)
        field(card, 0).press('Tab')
    s.frame.locator('#filter-modified').check()
    field(first, 1).fill('999')
    field(first, 1).press('Tab')
    # Le type refusé n'a plus de modification
    s.frame.locator(f'.type-card[data-type="{first}"] .btn-undo-cell:visible').first.click()
    language(s)
    assert field(first, 1).input_value() == '999' and field(first, 1).get_attribute('aria-invalid') == 'true'
    # Le rendu suivant ne garde pas l'exception
    s.frame.locator('#filter-modified').uncheck()
    s.frame.locator('#filter-modified').check()
    assert s.frame.locator(f'.type-card[data-type="{first}"]').count() == 0
    without_error(s)
