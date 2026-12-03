#!/usr/bin/env python3
"""gus_pays.py <repo> <mission.miz> <label> <out_dir>

Ground Unit Swapper, the Country field of the bulk edit bar, through the bar, in a headless Chromium (the tool is opened through the shell,
dist/dcs_mission_tools.html, by its tile: rebuild dist/ first). Five cases, each returned as a case:
  (a) a vehicle group of the blue side (the first of Armor 3 / Armor US, else the first blue group that can go somewhere) goes to Australia when
      its side offers and allows it, else to the first country that it does: every unit of the group is checked, the country is picked in the list, Apply to selection, Save;
      the whole note of the bar is compared, in French and in English;
  (b) a vehicle group of another side (Armor 1 / Armor RU, ...) changes side, to Georgia when it is allowed, else the first allowed country of
      the other sides, with a change of type of one of its units made in the same save (on a fixture the case never skips: when no country of
      another side allows the group with one unit changed, every unit of the group gets the same new type); the whole note is compared;
  (c) on a variant of the mission made here, where the last unit of that group is a Client slot: one unit of the group is checked, the whole group
      goes, the Client slot included, and the whole note counts all the members of the group, the Client slot among them;
  (d) the changes exported as JSON (format version 2) and imported on the file reloaded give the same pending countries; a version 1 file
      imports as before; a country that the group could not have is ignored, counted among the ignored entries, and the rest of its entry applies;
  (e) on a variant made here where the first unit of the group of (a) takes the unit id of the first unit of the group of (b): a group with a
      duplicate unit id never changes country: its checked units leave the country change (field disabled and a note that names the groups, or the
      field and the note of the other checked group), and a country given for it in a JSON file is ignored and counted. Nothing is saved.
Each .miz written is checked: it passes retokenizeSafety, deplacements.analyse says that only the moved groups changed (at the right side and
country, the changed type being the only content that differs) and nothing else, and deplacements.structure shows no new problem.
On demo_mission.miz the cases (b) and (c) need Georgia and the case (a) Australia to be allowed ([FAIL] otherwise); on another mission the first
allowed country does. A mission with no vehicle group that can go somewhere (a mission given on the command line) is [SKIP]; a fixture is never.
Needs: pip install playwright lupa."""
import json
import os
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import deplacements  # noqa: E402
import allers_retours as ar  # noqa: E402

FIRST_CHOICES = ['Armor 3', 'Armor US']                        # case (a): the group, when the mission has one of these
OTHER_CHOICES = ['Armor 1', 'Armor RU', 'Броня Été $& 1']     # cases (b), (c), (d): idem
MENU = ("()=>Array.from(document.querySelectorAll('#bulk-country optgroup')).map(g=>({label:g.label,"
        "options:Array.from(g.querySelectorAll('option')).map(o=>({value:o.value,text:o.textContent,disabled:o.disabled}))}))")
GROUPS = ("()=>{const m=new Map();for(const u of UI_STATE.model.units){if(!m.has(u.gk))m.set(u.gk,{name:u.groupName,groupId:u.groupId,"
          "coalition:u.coalition,countryId:u.countryId,units:[]});m.get(u.gk).units.push({unitId:u.unitId,name:u.name,type:u.type});}"
          "return Array.from(m.values())}")
EDITS = "()=>Array.from(UI_STATE.edits.entries()).sort((a,b)=>a[0]-b[0]).map(([k,v])=>[k,v])"


class Skip(Exception):
    pass


class Fail(Exception):
    pass


def is_demo(miz):
    return Path(miz).name == 'demo_mission.miz'


def bar_trigger(page):
    """The themed button that stands for the Country field of the bar."""
    return page.locator('#bulk-country').locator('xpath=preceding-sibling::button[1]')


def menu_by_side(page):
    """The Country list as [(side, [ {value, text, disabled} ])] in the order shown."""
    labels = {s: page.evaluate("s=>t('country.camp.'+s)", s) for s in deplacements.SIDES}
    by_label = {v: k for k, v in labels.items()}
    return [(by_label.get(g['label'], g['label']), g['options']) for g in page.evaluate(MENU)]


def open_gus(browser, repo, miz, errors):
    ctx, page = ar.new_page(browser, errors)
    page.goto(ar.tool_url(repo, 'gu'), wait_until='load')
    ar.load_mission(page, miz)
    return ctx, page


def check_group(page, group, only_first=False):
    for u in group['units'][:1] if only_first else group['units']:
        page.locator(f'.row-chk[data-unit-id="{u["unitId"]}"]').first.check()
    page.wait_for_timeout(300)


def pick_country(page, want, prefer=None, require=False):
    """Picks an enabled country of the sides `want` ('same': the group's side, 'other': the others): the one called `prefer` when it is there
    and enabled, else the first (`require`: only that one). Returns (side, option), or None."""
    menu = menu_by_side(page)
    groups = menu[:1] if want == 'same' else menu[1:]
    enabled = [(side, o) for side, opts in groups for o in opts if not o['disabled']]
    if require:
        enabled = [x for x in enabled if x[1]['text'] == prefer]
    if not enabled:
        return None
    side, o = next((x for x in enabled if x[1]['text'] == prefer), enabled[0])
    bar_trigger(page).click()
    page.wait_for_timeout(150)
    page.locator('ul[role=listbox] li[role=option]:visible', has_text=re.compile('^' + re.escape(o['text']) + '$')).first.click()
    page.wait_for_timeout(300)
    return side, o


def find_groups(page, want_first, want_other):
    """(group for (a), group for (b)/(c)/(d)) from the model, by their names, else by their sides."""
    groups = page.evaluate(GROUPS)
    by_name = {g['name']: g for g in groups}
    a = next((by_name[n] for n in want_first if n in by_name), None)
    b = next((by_name[n] for n in want_other if n in by_name), None)
    return groups, a, b


def compose_note(page, to_name, n_groups, n_units, to_side=None):
    """The note of the bar for `n_groups` groups and `n_units` units going to `to_name`, composed by the page's own t() and tn() from the keys of the
    note (to_side: the side that the groups move to, None when they stay in their side)."""
    return page.evaluate("""([to, g, n, camp]) => {
        let s = t('country.note').replace('{g}', tn('country.groups', g)).replace('{n}', tn('country.units', n)).split('{to}').join(to);
        if (camp) s += tn('country.toCamp.' + camp, n);
        return s + '. ' + t('country.hint');
    }""", [to_name, n_groups, n_units, to_side])


NOTE = "()=>document.getElementById('bulk-note').textContent"


def check_note(page, to_name, n_groups, n_units, to_side, bad, extra=''):
    """Compares the whole note of the bar with the composed one (plus `extra`, a function of the page that gives the lines that follow it), in
    French, then in English (language switched by setLang, the note read again); the language goes back to French."""
    try:
        for lang in ('fr', 'en'):
            page.evaluate("l=>setLang(l)", lang)
            page.wait_for_timeout(300)
            want = compose_note(page, to_name, n_groups, n_units, to_side) + (extra(page) if extra else '')
            got = page.evaluate(NOTE)
            if got != want:
                bad.append(f'note ({lang}) {got!r} instead of {want!r}')
            if lang == 'en' and 'group' not in got:
                bad.append(f'note in English reads {got!r}')
    finally:
        page.evaluate("()=>setLang('fr')")
        page.wait_for_timeout(300)


def save(page, path):
    with page.expect_download(timeout=120000) as dl:
        page.click('#btn-save')
    dl.value.save_as(path)
    page.wait_for_timeout(800)
    return page.evaluate(ar.TOAST)


def check_written(page, before, after, expected, allowed_keys=()):
    """What a written mission must be: it passes retokenizeSafety; the groups that moved are exactly `expected` ({groupId: (side, country id)}),
    each at its place and changed only in `allowed_keys`; nothing else changes; the structure has no new problem. Returns a list of problems."""
    bad = []
    text = zipfile.ZipFile(after).read('mission').decode('utf-8')
    try:
        page.evaluate("t=>{retokenizeSafety(t);return true}", text)
    except Exception as e:
        bad.append('retokenizeSafety: ' + str(e)[:120])
    res = deplacements.analyse(str(before), str(after))
    got = {gid: (l2[0], l2[1]) for gid, l1, l2, keys in res['moved']}
    if got != {g: tuple(v) for g, v in expected.items()}:
        bad.append(f'moved groups {got} instead of {expected}')
    for gid, l1, l2, keys in res['moved']:
        if l2[2] != 'vehicle':
            bad.append(f'group {gid} left the vehicle category')
        if not set(keys) <= set(allowed_keys):
            bad.append(f'group {gid}: content changed {keys}')
    if res['changed']:
        bad.append(f"groups changed without moving: {[c[0] for c in res['changed']][:5]}")
    if res['lost'] or res['appeared']:
        bad.append(f"groups lost {res['lost'][:5]} / appeared {res['appeared'][:5]}")
    if res['outside']:
        bad.append(f"{len(res['outside'])} change(s) outside mission.coalition, first: {res['outside'][0][0]}")
    norm = lambda msgs: {re.sub(r'country\[\d+\]', 'country[]', x) for x in msgs}
    new = norm(deplacements.structure(str(after))) - norm(deplacements.structure(str(before)))
    if new:
        bad.append('structure: ' + '; '.join(sorted(new)[:3]))
    return bad


def unit_in(path, unit_id):
    """The unit table of `unitId` in a written mission (read by Lua), or None."""
    m = deplacements.load(path)
    for loc, g in deplacements.groups(m).values():
        for _, u in (g.get('units') or {}).items():
            if u.get('unitId') == unit_id:
                return u
    return None


def case_a(browser, repo, miz, out, label):
    errors = []
    ctx, page = open_gus(browser, repo, miz, errors)
    try:
        groups, a, _ = find_groups(page, FIRST_CHOICES, OTHER_CHOICES)
        if a is None:   # a mission that is not a fixture: the first blue group, else the first group, that has a country to go to
            a = next((g for g in groups if g['coalition'] == 'blue'), groups[0] if groups else None)
        if a is None:
            raise Skip('no ground unit')
        check_group(page, a)
        picked = pick_country(page, 'same', 'Australia', require=is_demo(miz))
        if picked is None:
            if is_demo(miz):
                raise Fail(f"Australia is not allowed for {a['name']}")
            raise Skip(f"no enabled country in the side of {a['name']}")
        side, opt = picked
        bad = []
        check_note(page, opt['text'], 1, len(a['units']), None, bad)
        page.click('#btn-bulk-apply')
        page.wait_for_timeout(500)
        edits = page.evaluate(EDITS)
        path = os.path.join(out, f'{label}_gus_country_a.miz')
        toast = save(page, path)
        if sorted(k for k, v in edits) != sorted(u['unitId'] for u in a['units']) or any(v != {'newCountry': int(opt['value'])} for k, v in edits):
            bad.append(f'pending changes {edits[:2]}')
        if 'success' not in toast.split(' | ')[0]:
            bad.append('no success toast: ' + toast[:100])
        bad += check_written(page, miz, path, {a['groupId']: (side, int(opt['value']))})
        if errors:
            bad.append('page errors: ' + str(errors[:2]))
        return ('FAIL', '; '.join(bad[:4])) if bad else ('OK', f"{a['name']} -> {side} / {opt['text']} ({opt['value']})")
    finally:
        ctx.close()


def change_type(page, unit_id, depth=2):
    """Gives a unit another type, by its cell of the table (`depth` steps down in the list). Returns the new type."""
    page.locator(f'.combobox-cell[data-unit-id="{unit_id}"]').click()
    page.wait_for_timeout(200)
    for _ in range(depth):
        page.keyboard.press('ArrowDown')
    page.keyboard.press('Enter')
    page.wait_for_timeout(300)
    return page.evaluate("id=>(UI_STATE.edits.get(id)||{}).newType", unit_id)


def other_group(page):
    groups, _, b = find_groups(page, FIRST_CHOICES, OTHER_CHOICES)
    if b is None:   # a mission that is not a fixture: the first red group, else the last group
        b = next((g for g in groups if g['coalition'] == 'red'), groups[-1] if groups else None)
    if b is None:
        raise Skip('no ground unit')
    return b


def set_type(page, unit_id, type_name):
    """Gives a unit the type `type_name`, by its cell of the table. Returns the pending type."""
    page.locator(f'.combobox-cell[data-unit-id="{unit_id}"]').click()
    page.wait_for_timeout(200)
    page.locator('#shared-combobox-popup li.combobox-item[data-value="%s"]' % type_name.replace('\\', '\\\\').replace('"', '\\"')).first.click()
    page.wait_for_timeout(300)
    return page.evaluate("id=>(UI_STATE.edits.get(id)||{}).newType", unit_id)


def undo_types(page, group):
    """Takes back the pending types of a group and unchecks its units."""
    for u in group['units']:
        btn = page.locator(f'.btn-undo-type[data-unit-id="{u["unitId"]}"]')
        if btn.count() and btn.first.is_visible():
            btn.first.click()
            page.wait_for_timeout(100)
        page.locator(f'.row-chk[data-unit-id="{u["unitId"]}"]').first.uncheck()
    page.wait_for_timeout(200)


def case_b(browser, repo, miz, out, label, fixture=False):
    errors = []
    ctx, page = open_gus(browser, repo, miz, errors)
    try:
        b = other_group(page)
        unit = b['units'][0]
        demo = is_demo(miz)
        picked = None
        changed = {}   # unitId -> the type that the case gives it
        for depth in range(2, 12):   # a type of one unit that leaves a country of another side to go to (the first one tried that does)
            new_type = change_type(page, unit['unitId'], depth)
            if new_type and new_type != unit['type']:
                check_group(page, b)
                picked = pick_country(page, 'other', 'Georgia', require=demo)
                if picked is not None:
                    changed = {unit['unitId']: new_type}
                    break
            elif not new_type:
                continue
            undo_types(page, b)
        if picked is None and fixture:
            # a fixture never skips: the same new type for every unit of the group, taken among those that the cell offers
            for new_type in page.evaluate("()=>Array.from(UI_STATE.model.indices.types.keys())"):
                if new_type == unit['type']:
                    continue
                for u in b['units']:
                    set_type(page, u['unitId'], new_type)
                check_group(page, b)
                picked = pick_country(page, 'other', 'Georgia', require=demo)
                if picked is not None:
                    changed = {u['unitId']: new_type for u in b['units']}
                    break
                undo_types(page, b)
        if picked is None:
            what = f"no enabled country in another side for {b['name']}, whatever the type given to its first unit"
            if fixture:
                raise Fail((f'Georgia is not allowed for {b["name"]}' if demo else what) + ' (nor with the same type given to every unit)')
            raise Skip(what)
        side, opt = picked
        bad = []
        check_note(page, opt['text'], 1, len(b['units']), side, bad)
        page.click('#btn-bulk-apply')
        page.wait_for_timeout(500)
        path = os.path.join(out, f'{label}_gus_country_b.miz')
        toast = save(page, path)
        if side == b['coalition']:
            bad.append(f'the country is in the same side {side}')
        if 'success' not in toast.split(' | ')[0]:
            bad.append('no success toast: ' + toast[:100])
        bad += check_written(page, miz, path, {b['groupId']: (side, int(opt['value']))}, allowed_keys=('type',))
        for u in b['units']:
            w = unit_in(path, u['unitId'])
            want = changed.get(u['unitId'], u['type'])
            if not w or w.get('type') != want:
                bad.append(f"type of {u['name']}: {w and w.get('type')!r} instead of {want!r}")
        if errors:
            bad.append('page errors: ' + str(errors[:2]))
        how = f"{unit['name']} {unit['type']} -> {changed[unit['unitId']]}" if len(changed) == 1 else f"every unit {unit['type']} -> {changed[unit['unitId']]}"
        return ('FAIL', '; '.join(bad[:4])) if bad else ('OK', f"{b['name']} -> {side} / {opt['text']} ({opt['value']}), {how}")
    finally:
        ctx.close()


def make_client_variant(miz, group_name, unit_name, out_path):
    """A copy of the mission whose unit `unit_name` (of the group `group_name`) is a Client slot. Returns the number of units of the group."""
    text = zipfile.ZipFile(miz).read('mission').decode('utf-8')
    rx = re.compile(r'(\["name"\]=%s,(?:(?!\["unitId"\]).)*?\["skill"\]=)"[^"]*"' % re.escape(json.dumps(unit_name, ensure_ascii=False)), re.S)
    new, n = rx.subn(r'\1"Client"', text, count=1)
    if n != 1:
        raise Skip(f'the unit {unit_name} was not found in the mission text')
    with zipfile.ZipFile(miz) as zin, zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item.filename, new.encode('utf-8') if item.filename == 'mission' else zin.read(item.filename))


def case_c(browser, repo, miz, out, label):
    errors = []
    ctx, page = ar.new_page(browser, errors)
    try:
        page.goto(ar.tool_url(repo, 'gu'), wait_until='load')
        ar.load_mission(page, miz)
        b = other_group(page)
        if len(b['units']) < 2:
            raise Skip(f"{b['name']} has a single unit")
        victim = b['units'][-1]
        variant = os.path.join(out, f'{label}_gus_client_variant.miz')
        make_client_variant(miz, b['name'], victim['name'], variant)
        page.goto(ar.tool_url(repo, 'gu'), wait_until='load')
        ar.load_mission(page, variant)
        excluded = page.evaluate("()=>UI_STATE.model.excludedCount")
        members = page.evaluate("gk=>UI_STATE.groupMembers.get(gk).length", page.evaluate("id=>UI_STATE.unitsById.get(id).gk", b['units'][0]['unitId']))
        check_group(page, b, only_first=True)
        picked = pick_country(page, 'other', 'Georgia', require=is_demo(miz))
        if picked is None:
            if is_demo(miz):
                raise Fail(f"Georgia is not allowed for {b['name']}")
            raise Skip(f"no enabled country in another side for {b['name']}")
        side, opt = picked
        bad = []
        check_note(page, opt['text'], 1, len(b['units']), side, bad)
        page.click('#btn-bulk-apply')
        page.wait_for_timeout(500)
        path = os.path.join(out, f'{label}_gus_country_c.miz')
        toast = save(page, path)
        if excluded != 1 or members != len(b['units']):
            bad.append(f'the variant has {excluded} excluded unit(s) and {members} member(s) in the group of {len(b["units"])}')
        if 'success' not in toast.split(' | ')[0]:
            bad.append('no success toast: ' + toast[:100])
        bad += check_written(page, variant, path, {b['groupId']: (side, int(opt['value']))})
        u = unit_in(path, victim['unitId'])
        if not u or u.get('skill') != 'Client':
            bad.append(f"the Client slot {victim['name']} is {u and u.get('skill')!r} after the move")
        if errors:
            bad.append('page errors: ' + str(errors[:2]))
        return ('FAIL', '; '.join(bad[:4])) if bad else ('OK', f"{b['name']} ({len(b['units'])} members, one of them a Client slot, counted by the note) -> {side} / {opt['text']}")
    finally:
        ctx.close()


def import_json(page, path):
    page.set_input_files('#json-file-input', str(path))
    page.wait_for_timeout(700)
    return page.evaluate(ar.TOAST)


def case_d(browser, repo, miz, out, label):
    errors = []
    ctx, page = open_gus(browser, repo, miz, errors)
    ctx2 = None
    try:
        groups, a, _ = find_groups(page, FIRST_CHOICES, OTHER_CHOICES)
        if a is None:
            a = next((g for g in groups if g['coalition'] == 'blue'), groups[0] if groups else None)
        if a is None:
            raise Skip('no ground unit')
        other = next((g for g in groups if g['name'] != a['name'] and g['units']), None)
        check_group(page, a)
        picked = pick_country(page, 'same', 'Australia')
        if picked is None:
            raise Skip(f"no enabled country in the side of {a['name']}")
        side, opt = picked
        page.click('#btn-bulk-apply')
        page.wait_for_timeout(400)
        # a change of skill on a unit of another group, so that the file carries both kinds of change
        skill_unit = other['units'][0] if other else None
        if skill_unit:
            cur = page.evaluate("id=>UI_STATE.unitsById.get(id).skill", skill_unit['unitId'])
            ar.pick(page, page.locator(f'tr[data-unit-id="{skill_unit["unitId"]}"] select.skill-sel').locator('xpath=preceding-sibling::button[1]'),
                    'Excellent' if cur != 'Excellent' else 'Average')
        edits = page.evaluate(EDITS)
        # export (menu Modifications, then Export)
        page.click('.mtb-menu-btn')
        with page.expect_download(timeout=60000) as dl:
            page.click('#btn-export-json')
        jpath = os.path.join(out, f'{label}_gus_edits_v2.json')
        dl.value.save_as(jpath)
        payload = json.load(open(jpath, encoding='utf-8'))
        bad = []
        if payload.get('format') != 'dcs-ground-unit-swapper-edits' or payload.get('version') != 2:
            bad.append(f"JSON header {payload.get('format')!r} v{payload.get('version')!r}")
        exported = {e['unitId']: e for e in payload['edits']}
        for uid, ed in edits:
            e = exported.get(uid, {})
            if e.get('newCountry') != ed.get('newCountry') or e.get('newSkill') != ed.get('newSkill'):
                bad.append(f'exported entry {uid}: {e} for {ed}')
                break
        # import on the file reloaded
        ctx2, page2 = open_gus(browser, repo, miz, errors)
        toast = import_json(page2, jpath)
        edits2 = page2.evaluate(EDITS)
        if edits2 != edits:
            bad.append(f'imported changes {edits2[:2]} instead of {edits[:2]}')
        if 'success' not in toast.split(' | ')[0]:
            bad.append('import toast: ' + toast[:100])
        ctx2.close()
        # a version 1 file imports as before: type and skill only, one modification per entry
        ctx2, page2 = open_gus(browser, repo, miz, errors)
        types = page2.evaluate("()=>Array.from(UI_STATE.model.indices.types.keys()).sort()")
        u0, u1 = a['units'][0], (other['units'][0] if other else a['units'][-1])
        new_type = next(x for x in types if x != u0['type'])
        v1 = {'format': 'dcs-ground-unit-swapper-edits', 'version': 1, 'mizFilename': Path(miz).name, 'exportedAt': '2026-01-01T00:00:00.000Z',
              'edits': [{'unitId': u0['unitId'], 'name': u0['name'], 'groupName': a['name'], 'newType': new_type},
                        {'unitId': u1['unitId'], 'name': u1['name'], 'groupName': a['name'], 'newSkill': 'Excellent'}]}
        v1path = os.path.join(out, f'{label}_gus_edits_v1.json')
        json.dump(v1, open(v1path, 'w', encoding='utf-8'))
        toast = import_json(page2, v1path)
        want = {u0['unitId']: {'newType': new_type}, u1['unitId']: {'newSkill': 'Excellent'}}
        if u1['unitId'] == u0['unitId']:
            want = {u0['unitId']: {'newType': new_type, 'newSkill': 'Excellent'}}
        got = {k: v for k, v in page2.evaluate(EDITS)}
        if got != want:
            bad.append(f'version 1 import gave {got} instead of {want}')
        if 'success' not in toast.split(' | ')[0] or '2' not in toast:
            bad.append('version 1 import toast: ' + toast[:100])
        ctx2.close()
        # a country the group cannot have is ignored and counted, the rest of its entry applies
        ctx2, page2 = open_gus(browser, repo, miz, errors)
        refused = None
        for sd, opts in menu_by_side_after_check(page2, a):
            for o in opts:
                if o['disabled'] and o['text'].endswith(' — ' + page2.evaluate("()=>t('country.noType')")):
                    refused = int(o['value'])
                    break
            if refused is not None:
                break
        if refused is not None:
            v2 = {'format': 'dcs-ground-unit-swapper-edits', 'version': 2, 'mizFilename': Path(miz).name,
                  'edits': [{'unitId': u0['unitId'], 'name': u0['name'], 'groupName': a['name'], 'newSkill': 'Excellent', 'newCountry': refused}]}
            rpath = os.path.join(out, f'{label}_gus_edits_refused.json')
            json.dump(v2, open(rpath, 'w', encoding='utf-8'))
            page2.evaluate("()=>{UI_STATE.selected.clear();document.querySelectorAll('.row-chk').forEach(c=>c.checked=false);updateBulkBtn()}")
            toast = import_json(page2, rpath)
            got = {k: v for k, v in page2.evaluate(EDITS)}
            if got != {u0['unitId']: {'newSkill': 'Excellent'}}:
                bad.append(f'refused country: pending changes {got}')
            if 'ignor' not in toast:
                bad.append('refused country: not counted as ignored: ' + toast[:100])
        ctx2.close()
        ctx2 = None
        if errors:
            bad.append('page errors: ' + str(errors[:2]))
        return ('FAIL', '; '.join(bad[:4])) if bad else ('OK', f"{a['name']} -> {opt['text']} exported as v2 and imported back ({len(edits)} change(s)); v1 import as before"
                                                           + ('; a refused country is ignored and counted' if refused is not None else ''))
    finally:
        if ctx2 is not None:
            ctx2.close()
        ctx.close()


def make_dup_variant(miz, id_from, id_to, out_path):
    """A copy of the mission where the unit `id_from` carries the unit id `id_to` (which another unit already carries)."""
    text = zipfile.ZipFile(miz).read('mission').decode('utf-8')
    new, n = re.subn(r'(\["unitId"\]=)%d(,)' % id_from, r'\g<1>%d\2' % id_to, text)
    if n != 1 or len(re.findall(r'\["unitId"\]=%d,' % id_to, text)) != 1:
        raise Skip(f'the unit ids {id_from} and {id_to} were not found once each in the mission text')
    with zipfile.ZipFile(miz) as zin, zipfile.ZipFile(out_path, 'w', zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            zout.writestr(item.filename, new.encode('utf-8') if item.filename == 'mission' else zin.read(item.filename))


def dup_line(page, names):
    """The line of the note that names the groups left out of the country change, composed by the page's t()."""
    return page.evaluate("n=>t('country.dupGroups').split('{0}').join(n.join(', '))", names)


def case_e(browser, repo, miz, out, label):
    errors = []
    ctx, page = open_gus(browser, repo, miz, errors)
    try:
        groups, a, _ = find_groups(page, FIRST_CHOICES, OTHER_CHOICES)
        if a is None:
            a = next((g for g in groups if g['coalition'] == 'blue'), groups[0] if groups else None)
        if a is None:
            raise Skip('no ground unit')
        b = other_group(page)
        if b['name'] == a['name']:
            raise Skip('a single ground unit group')
    finally:
        ctx.close()
    shared = b['units'][0]['unitId']   # the id that the first unit of the group of (a) takes
    variant = os.path.join(out, f'{label}_gus_dup_variant.miz')
    make_dup_variant(miz, a['units'][0]['unitId'], shared, variant)
    ctx, page = open_gus(browser, repo, variant, errors)
    ctx2 = None
    try:
        bad = []
        st = page.evaluate("()=>({dup:Array.from(UI_STATE.dupIds), gks:Array.from(UI_STATE.dupGroups).length})")
        if st['dup'] != [shared] or st['gks'] != 2:
            bad.append(f'dupIds {st} instead of [{shared}] and 2 groups')
        by_name = {g['name']: g for g in page.evaluate(GROUPS)}
        a, b = by_name[a['name']], by_name[b['name']]   # the groups as the variant reads them
        names = [g['name'] for g in page.evaluate(GROUPS) if g['name'] in (a['name'], b['name'])]   # the two groups, in model order: both rows of the shared id read checked
        line = dup_line(page, names)
        field_off = "()=>document.getElementById('bulk-country').disabled"
        warns = "()=>document.querySelectorAll('#bulk-note .camp-warn').length"
        # (1) the group of (a) alone checked: field disabled, the note is the one line that names the groups left out
        check_group(page, a)
        note1 = page.evaluate(NOTE)
        if not page.evaluate(field_off):
            bad.append('(1) the country field is enabled')
        if note1 != line or page.evaluate(warns) != 1:
            bad.append(f'(1) note {note1!r} instead of the line {line!r}')
        if not page.evaluate("()=>document.getElementById('btn-bulk-apply').disabled"):
            bad.append('(1) Apply is enabled')
        # (2) another group of the same side, with no duplicate, checked too: the field works, the note counts the other group only
        cands = [g for g in by_name.values() if g['coalition'] == a['coalition'] and g['name'] not in (a['name'], b['name'])]
        note2 = '(2) not played: no other group in the side'
        hint = page.evaluate("()=>t('country.hint')")
        for c in cands:   # the first one that has a country to go to in its side, else the first one (the field and the hint only)
            check_group(page, c)
            picked = pick_country(page, 'same', 'Australia')
            if picked is not None or c is cands[-1]:
                break
            for u in c['units']:
                page.locator(f'.row-chk[data-unit-id="{u["unitId"]}"]').first.uncheck()
            page.wait_for_timeout(200)
        if cands:
            if page.evaluate(field_off):
                bad.append('(2) the country field is disabled')
            if picked is not None:
                side, opt = picked
                check_note(page, opt['text'], 1, len(c['units']), None, bad, extra=lambda pg: dup_line(pg, names))
                page.click('#btn-bulk-apply')
                page.wait_for_timeout(400)
                edits = page.evaluate(EDITS)
                if sorted(k for k, v in edits) != sorted(u['unitId'] for u in c['units']) or any(v != {'newCountry': int(opt['value'])} for k, v in edits):
                    bad.append(f'(2) pending changes {edits[:3]}')
                note2 = f"(2) {c['name']} counted alone ({opt['text']})"
            else:
                got = page.evaluate(NOTE)
                if got != hint + line:
                    bad.append(f'(2) note {got!r} instead of {hint + line!r}')
                note2 = f"(2) {c['name']} checked, no country to pick; field enabled, note = hint + line"
        # (3) a JSON file that gives a permitted country to the group of (a): ignored and counted, the skill of the entry applies
        ctx2, page2 = open_gus(browser, repo, variant, errors)
        a2 = a['units'][1] if len(a['units']) > 1 else a['units'][0]
        allowed = page2.evaluate("""id=>{const u=UI_STATE.unitsById.get(id);
            for (const g of gusCountryGroups(UI_STATE.groupUnits.get(u.gk), null)) for (const o of g.opts) if (o.reason === null) return o.id;
            return null}""", a2['unitId'])
        if allowed is None:
            bad.append('(3) no country is permitted for the group of (a) alone')
        else:
            v2 = {'format': 'dcs-ground-unit-swapper-edits', 'version': 2, 'mizFilename': Path(variant).name,
                  'edits': [{'unitId': a2['unitId'], 'name': a2['name'], 'groupName': a['name'], 'newSkill': 'Excellent', 'newCountry': allowed},
                            {'unitId': shared, 'name': a['units'][0]['name'], 'groupName': a['name'], 'newCountry': allowed}]}
            jpath = os.path.join(out, f'{label}_gus_edits_dup.json')
            json.dump(v2, open(jpath, 'w', encoding='utf-8'))
            toast = import_json(page2, jpath)
            got = page2.evaluate(EDITS)
            if got != [[a2['unitId'], {'newSkill': 'Excellent'}]]:
                bad.append(f'(3) pending changes {got}')
            if not re.search(r'2 ignor', toast):
                bad.append('(3) not counted as ignored: ' + toast[:100])
            if page2.evaluate("()=>document.querySelectorAll('.country-cell.changed, .btn-undo-country.visible').length") != 0:
                bad.append('(3) the table shows a pending country')
        ctx2.close()
        ctx2 = None
        if errors:
            bad.append('page errors: ' + str(errors[:2]))
        return ('FAIL', '; '.join(bad[:4])) if bad else ('OK', f"{a['name']} and {b['name']} share the unit id {shared}: (1) field disabled, note names {names}; {note2}; (3) a country in a JSON file is ignored and counted")
    finally:
        if ctx2 is not None:
            ctx2.close()
        ctx.close()


def menu_by_side_after_check(page, group):
    check_group(page, group)
    return menu_by_side(page)


def country_cases(browser, repo, miz, out, label, fixture=None):
    """The cases of one mission: [(name, status, detail)]. `fixture`: the mission is one of tests/fixtures/ (found out from its path when None):
    its case (b) never skips."""
    if fixture is None:
        fixture = Path(miz).resolve().parent == Path(__file__).resolve().parent / 'fixtures'

    def safe(fn, *args):
        try:
            return fn(browser, repo, miz, out, label, *args)
        except Skip as e:
            return 'SKIP', str(e)
        except Fail as e:
            return 'FAIL', str(e)
        except ar.LoadRefused as e:   # a refused mission is a failed case, not a bench that cannot run
            return 'FAIL', str(e)
    return [
        ('Ground Unit Swapper / country change within the side (bar, Save)', *safe(case_a)),
        ('Ground Unit Swapper / country change to another side with a change of type in the same Save', *safe(case_b, fixture)),
        ('Ground Unit Swapper / a group with a Client slot moves whole', *safe(case_c)),
        ('Ground Unit Swapper / JSON version 2 exported and imported, version 1 as before', *safe(case_d)),
        ('Ground Unit Swapper / a group with a duplicate unit id does not change country', *safe(case_e)),
    ]


def main(argv):
    from playwright.sync_api import sync_playwright
    repo, miz, label, out = argv[1:5]
    os.makedirs(out, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(args=['--no-sandbox'])
        for name, status, detail in country_cases(browser, os.path.abspath(repo), Path(miz), out, label):
            print(f'[{status}] {name}: {detail}')
        browser.close()
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
