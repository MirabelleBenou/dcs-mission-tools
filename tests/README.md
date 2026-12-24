# Tests

Two benches and four browser tests, all run **from the repository root**. None touches the repository: the missions they write
go to a temporary folder.

| Bench | Command | Needs |
|---|---|---|
| Lua table separators | `python3 -B tests/test_lua_separators.py` | Python 3.10 or later, and Node |
| Round trips | `python3 -B tests/run_roundtrips.py [mission.miz ...]` | Python 3.10 or later, `pip install playwright lupa`, a Chromium for Playwright, `dist/dcs_mission_tools.html` built |
| One mission, one save | `python3 -B -m pytest -q tests/test_une_sauvegarde.py` | the same, and `pytest` |
| Date, time and credits | `python3 -B -m pytest -q tests/test_date_credits.py` | the same, and `pytest` |
| Channel grid | `python3 -B -m pytest -q tests/test_grille_canaux.py` | the same, and `pytest` |
| Phone fields and touch-ups | `python3 -B -m pytest -q tests/test_retouches.py` | the same, and `pytest` |

`pip install -r tests/requirements.txt` installs the Python packages. Playwright needs a Chromium: either `playwright install chromium`,
or point `PLAYWRIGHT_BROWSERS_PATH` at a folder that already has one.

## Lua table separators — `test_lua_separators.py`

What it proves: the parser block shared by the four tools (`parser_block.py`) follows the grammar of Lua tables — no separator
before the first field, exactly one `,` or `;` between two fields, at most one after the last — both when a mission is opened
and when the text about to be written is checked. Under Node, for each module, on four samples (the DCS mission editor format, the
pydcs format, fields separated by `;`, a mix of `,` and `;`), each also with CRLF line ends: the sample is accepted; the sample
without one separator is refused if the separator stood between two fields and accepted if it was the last of its table; a
doubled separator, or one right after a `{`, is refused. One `[OK]` line per module and sample with its number of cases; the
first wrong case prints a `[FAIL]` line that names it, and the exit code is 1.

## One mission, one save — `test_une_sauvegarde.py`

What it proves, through the built shell on `fixtures/demo_mission.miz`, every value being read in the downloaded `.miz`: leaving a
tool keeps its changes in the working mission with no download, and one *Save* — at home or in a tool — downloads them all in one
compressed file; a tool reopened loses nothing; a write that fails changes nothing and keeps the person in the tool; a refused
value is asked about before leaving, by « ◄ Mission Tools » and by the browser's back button; *Back to the original mission* and
*Clear* reach the tools; opening the Weather Editor changes nothing, on a mission derived from `fixtures/pydcs.miz`; a tool is
not left while it reads; the browser's back button answers a tool's open question with « no »; a file picked in a tool is read
once. **Rebuild `dist/` before running it.**

## Date, time and credits — `test_date_credits.py`

What it proves, through the built shell at 1280 × 900: the Weather Editor shows and reads the date in the language of the tool and
the time on 24 hours, with or without separators, and writes them in the `.miz`; a date that does not exist, `24:00` and an empty
field are refused; a language change rewrites a date and keeps a refused one; an untouched start time keeps its seconds; the
credits open from their *i* with the keyboard and close with Escape, which in the Loadout Editor composer closes them alone; a
refused frequency of the Comm Plan Editor stays in its field when the language changes. **Rebuild `dist/` before running it.**

## Channel grid — `test_grille_canaux.py`

What it proves, through the built shell at 1024 × 768 by touch and 1280 × 900 with a mouse: with every type split into variants, the
channels of each radio of the Comm Plan Editor stand in at least two columns, read down then across, and each frequency fits in its
field; a changed frequency is marked and shows its ↺ to its left, Tab leads to the next channel and ↺ gives back the value of the
file; the width guard of the build lets through the widths of `@container canaux (…)` only. **Rebuild `dist/` before running it.**

## Phone fields and touch-ups — `test_retouches.py`

What it proves, through the built shell: on a 360 × 740 touch screen, in the four tools with their filters, the Loadout Editor
settings and the cloud list open, every text field is set in 16 px at least, holds its text and stays on screen; the button that
confirms a loss is in the warning colour, and the one that confirms an import keeps the accent; ↺ on a channel whose slots differ
gives back « — mixed — », also after a language change. **Rebuild `dist/` before running it.**

## Round trips — `run_roundtrips.py`

**The trials go through the shell.** A tool no longer runs on its own: a module file opened alone shows one line that points to Mission Tools.
So every case opens `dist/dcs_mission_tools.html` (the built file, never `modules/`), enters the tool by its tile, and does in the tool's
iframe what a person does on screen; a mission is loaded through the tool's own `#file-input`, as a person does.
**Rebuild `dist/` before running the bench** (`python3 build_mission_tools.py`); the bench exits with code 2 if `dist/` is not built.

What it proves: a mission survives each tool that writes a `.miz`, and what the tools write is a mission that DCS-side Lua reads.
For each mission and for each of the Comm Plan Editor, Ground Unit Swapper, Weather Editor and Loadout Editor (opened from its tile in the
shell, in a headless Chromium):

- **(a)** a round trip with no change, by the tool's own functions: the mission text and every entry of the archive come back identical
  (the Ground Unit Swapper and the Weather Editor have no function that rebuilds the archive: the bench repeats the lines of their *Save* that do,
  with no patch). A mission that the tool refuses — an error message, or no answer within 30 s — is a `[FAIL]` on this case, with the text of the message;
- **(b)** one change made on screen with real clicks, then *Save*: the only data that differ from the original are in the `mission`
  entry, no entry is lost or added, the file name carries a single `_<tool>_<date>-<time>` suffix;
- **(c)** the written file read back by the tool (no error message) and by an independent Lua interpreter ([lupa](https://pypi.org/project/lupa/)):
  every Lua entry runs and is valid UTF-8.

A page error or a `console.error` during (a) or (b) is a `[FAIL]` on that case.

Then, for the Loadout Editor: a country change within the side, a country change to the other side (the moved groups are exactly those
of the checked type, at the chosen side and country, their content changing only by callsign and onboard number, nothing else
changing, the Lua structure sound), and the check that the countries of a side that the file has no `country` table for are greyed out.

One line per case — `[OK]`, `[FAIL]` or `[SKIP]` (nothing to edit or no country to go to, only for a mission given on the command line).
The exit code is 1 after a `[FAIL]`, 0 otherwise, 2 only if the bench cannot run (Playwright, Chromium or lupa missing, mission not found).
A refused mission does not stop the bench (the next tool goes on); any other `[FAIL]` does. The path of the folder that keeps the written
missions is printed whenever the end is not all `[OK]`.

```
python3 -B tests/run_roundtrips.py                      # the three missions of tests/fixtures/
python3 -B tests/run_roundtrips.py my_mission.miz       # a mission of your own (saved by DCS's mission editor), kept private
python3 -B tests/run_roundtrips.py --tools le --out /tmp/rt   # one tool, and keep the written missions in /tmp/rt
```

Options: `--repo DIR` (the repository root, where `dist/` was built; default: the parent of `tests/`), `--out DIR` (where the written missions go; default: a
temporary folder, removed when everything passes), `--tools cp,gu,wx,le`.

### The files

- `fixtures/demo_mission.miz` — a neutral Caucasus mission (Mi-24P, Mi-8MT, F-4E, ground groups, weather); `fixtures/make_demo_miz.py` builds it (pydcs 1.0.0).
- `fixtures/pydcs.miz` — a mission as written by pydcs 1.0.0 and the generators built on it (no trailing comma, no neutral side);
  `fixtures/fixture_pydcs.py` builds it (pydcs 1.0.0).
- `fixtures/accents.miz` — the demo mission with difficult names (accents, Cyrillic, escaped quotes, `$&` and `$'`, a backslash, markup)
  and two joined entries with non-ASCII names; `fixtures/fixture_accents.py <demo_mission.miz> <out.miz>` builds it (standard library only).
- `miz_diff.py` — compares two `.miz`: Lua entries by running them, other entries byte for byte (`python3 -B tests/miz_diff.py before.miz after.miz`).
- `allers_retours.py` — cases (a), (b), (c) for one mission (`python3 -B tests/allers_retours.py . mission.miz label out_dir [cp,gu,wx,le]`); it also holds
  `ToolPage`, the page that enters a tool through its tile and then works in the tool's iframe.
- `le_pays.py` — the Loadout Editor country cases for one mission (`python3 -B tests/le_pays.py . mission.miz label out_dir`); it opens the tool
  through the shell with the same `ToolPage`.
- `deplacements.py` — compares a mission before and after a country change (`python3 -B tests/deplacements.py before.miz after.miz`).

The fixtures hold no real unit or person name. `.miz` files are otherwise ignored by git (`.gitignore`): the three above
were added explicitly, and a mission of your own stays out of the repository.
