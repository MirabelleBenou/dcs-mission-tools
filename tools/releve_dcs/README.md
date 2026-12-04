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
- `releve_env.json`: what the exporter's sources look for, as seen in the game (the keys of `me_db_api`, the global tables tried for the weapons and the version, how many of the CLSID looked for each weapon source names, and the fields of a few aircraft). It is there to correct a source if the export has no weapons or no version, or a radio panel or pylons that carry another name.
- `releve_dcs.log`: one line per step, with the time, the paths, the sizes, then the counts (types, aircraft with a radio panel or pylons, CLSID looked for, weapons found, errors) and the weapons source. Look at the last line first.

Read the counts with:

```
python3 -I tools/read_releve_dcs.py releve_dcs.json
```

It refuses (exit code 1, one `[ERREUR]` line) a file whose `format` is not `mission-tools-releve/1`.

## How to remove it

Delete `MissionToolsReleve-hook.lua` from `Scripts\Hooks\`; the module file and its folder can go too. The hook leaves nothing else behind: the three files in `OUT_DIR` are yours to keep or delete.
