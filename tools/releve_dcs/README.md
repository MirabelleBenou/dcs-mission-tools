# tools/releve_dcs/

An exporter that writes down, from the installed DCS World, what Mission Tools needs to know about each aircraft: its radio panel (the radios and the bands the mission editor accepts), its pylons, its masses and its name. It is not part of the tools you open in the browser: it is run once, on a PC where DCS is installed, and the file it writes is read afterwards.

*The exporter reads the tables of the installed game; it is our own code, written from scratch.*

## The files

| File | What it is |
|---|---|
| `releve_dcs.lua` | The module: a Lua 5.1 block that returns a table. It reads `me_db_api` (the aircraft tables of the mission editor) and builds the export. It does no file I/O. |
| `MissionToolsReleve-hook.lua` | The hook: the only file DCS loads by itself. It runs the module in the mission editor's state (`gui`) and writes the files. |
| `README.md` | This file. |
| `../read_releve_dcs.py` | The reader of what is written (standard library only). |

## Where to put the two files

In the *Saved Games* folder of the DCS you run (`Saved Games\DCS` or `Saved Games\DCS.openbeta`):

- `MissionToolsReleve-hook.lua` in `Scripts\Hooks\` (create the folder if it is not there);
- `releve_dcs.lua` in `Scripts\MissionToolsReleve\` (create the folder).

Those are the defaults. Two lines at the top of the hook, and only those two, are meant to be changed by hand:

```lua
local OUT_DIR = lfs.writedir() .. 'Logs\\'
local MODULE_PATH = lfs.writedir() .. 'Scripts\\MissionToolsReleve\\releve_dcs.lua'
```

`OUT_DIR` is the folder where the files are written (it must exist and end with a `\`; the default is the `Logs` folder of the Saved Games). `MODULE_PATH` is where the hook finds `releve_dcs.lua`.

## How to run it

Start DCS. As soon as the hook is loaded it writes a first line to `releve_dcs.log` (the time, `OUT_DIR`, `MODULE_PATH`, the game version if the hook state knows it), and then it waits for the mission editor to have its tables: `me_db_api` with `plane_by_type` and `helicopter_by_type` both filled, and the same answer (the same two counts) at two callbacks in a row, one second apart. The log gets a line at the first answer of the editor's state and another each time that answer changes, never one per callback.

**If nothing comes at the main menu, open the mission editor** (the *Mission Editor* button) and wait for the line `ready: planes=... helicopters=...`, then for the line of counts at the end of the log.

Then, once, the hook runs the export in the editor's state, reads the result back in slices of 256 KiB, writes the files and does nothing more until the game is closed. A failure (module missing, module error, a slice that breaks or a wrong length) is written to the log with where it broke and no JSON is written; it is not retried until the game is restarted. The hook starts no mission and quits nothing. If `releve_dcs.log` cannot be opened (for example `OUT_DIR` does not exist), every line goes to the game's own log (`dcs.log`, under the name `MissionToolsReleve`) instead. Close the game when the line of counts is there.

## What is written

Three files, in `OUT_DIR`:

- `releve_dcs.json`: the export (`"format": "mission-tools-releve/1"`). For each aircraft type of the game, installed or not: its category (`plane` or `helicopter`), `display_name`, `human_cockpit`, a copy of `panelRadio` and `Pylons` as the game holds them, and its masses (`EmptyWeight`, `M_empty`, `AmmoWeight`, `MaxFuelWeight`, `M_fuel_max`, `MaxTakeOffWeight`, `M_max`, `HardpointRacksWeight`, as the game writes them: a number written as text stays text). It also holds the name and weight of every weapon found on the pylons (`weapons`), the source that gave them (`sources.weapons`, or `none`), the game version when a source gives it, and `errors`: one line per field that could not be read, `<type> : <field> : <message>`. Keys are sorted, so two exports of the same game are the same bytes.
  - `weapon_categories`: for each CLSID of the pylons (the same list as `weapons`), what the editor holds about the category of that weapon, as the game writes it (a number stays a number, a text stays a text; nothing is converted). An entry carries the fields that exist: `category` (the `category` field of the weapon in the weapons source), `attribute` (its `attribute` table), `ws_type` (its `wsTypeOfWeapon` table) and `editor` (the value of `category_by_weapon_CLSID` in `me_db_api`, the table the editor itself keeps for this; its content had never been seen, so it is copied whatever it is). A CLSID with none of them has no entry; a CLSID that only the editor's table knows has an entry with `editor` alone. A weapon that cannot be read adds a line `<CLSID> : weapon_categories : <message>` to `errors` and keeps what could be read.
  - **Bounds.** The four category fields are copied with a bound, because the game shares large tables between many CLSID: `category` at most 16 nodes and 2 levels of tables, `attribute` and `ws_type` 64 nodes and 2 levels, `editor` 64 nodes and 3 levels (every value visited costs one node; the value itself is level 1). A table whose number of keys exceeds the nodes left is not walked and becomes `"<trop>"`; a table below the last level becomes `"<profond>"`; a cycle becomes `"<cycle>"`. A value is *cut* when its copy holds a `"<trop>"` or a `"<profond>"`. For each field with at least one cut value, one line is added to `errors`, after the per-CLSID lines: `weapon_categories : <field> : <n> values cut (at most <nodes> nodes, <levels> levels)`, `<n>` being the number of CLSID whose field is cut.
  - `sources.weapon_categories`: the name of the weapons source when at least one entry has `category`, `attribute` or `ws_type`, else `none`. `sources.editor_categories`: `me_db_api.category_by_weapon_CLSID` when at least one entry has `editor`, else `none`.
- `releve_env.json`: what the exporter's sources look for, as seen in the game (the keys of `me_db_api`, the global tables tried for the weapons and the version, how many of the CLSID looked for each weapon source names, and the fields of a few aircraft, and `categories`: the shape of `category_by_weapon_CLSID` (`editor_table`: its type, its number of entries, how many values of each type, and the values of the first five CLSID looked for that it holds) and `names`, every key of the global table or of `me_db_api` whose name contains `categor` (type, number of entries, and a copy when the table has 64 entries or fewer; the samples and these copies are bounded to 2000 nodes and 4 levels each, with the same `"<trop>"` and `"<profond>"` marks, and no line in `errors` when one is cut), where the names of the categories might be kept). It is there to correct a source if the export has no weapons or no version, or a radio panel or pylons that carry another name.
- `releve_dcs.log`: one line per step, with the time, the paths, the sizes, then the counts (types, aircraft with a radio panel or pylons, CLSID looked for, weapons found, errors), the weapons source, the game version, and `categories=<n> editor_categories=<m>` (the entries that have a `category`, the entries that have an `editor` value). Look at the last line first.

Read the counts with:

```
python3 -I tools/read_releve_dcs.py releve_dcs.json
```

After its usual lines it gives four more: the weapons with a `category`, those with an `editor` value, and the two sources (`(absent)` for an export made before these fields existed). It refuses (exit code 1, one `[ERREUR]` line) a file whose `format` is not `mission-tools-releve/1`.

## How to remove it

Delete `MissionToolsReleve-hook.lua` from `Scripts\Hooks\`; the module file and its folder can go too. The hook leaves nothing else behind: the three files in `OUT_DIR` are yours to keep or delete.
