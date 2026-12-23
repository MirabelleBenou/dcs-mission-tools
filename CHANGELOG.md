# Changelog

All notable changes to **DCS Mission Tools**, newest first.

### Version numbers

Each release is a GitHub release tagged `MT-V<major>.<minor>.<patch>` (up to 2.0.0, tags read `v<x.y.z>`):
- **major**: a redesign, or a file format that breaks;
- **minor**: a new tool, screen or function, or a change visible everywhere;
- **patch**: fixes.

The version shows once, at the bottom of the home screen: a released file shows its release number (`MT-V2.1.0`); between two releases, the hosted version shows its build number — `MT-V2.1.0+3` is the third update since 2.1.0.

## Unreleased

**Design review, part 1: in line with the suite's guide**
- New home-screen pictures for the Comm Plan Editor, the Ground Unit Swapper and the Weather Editor, true to the Cold War: a field radio, an armoured column in a forest, an air base weather station.
- On a touch screen, the home screen's tool cards lie flat and always show *Open module*.
- The home screen no longer takes a .miz that holds no mission as the working file: it says so and keeps the previous one.
- The Comm Plan Editor shows a changed frequency as the other tools do (border, tint and text in its colour, with ↺); an untouched frequency is underlined.
- In French, the Comm Plan Editor and the Ground Unit Swapper name sides and aircraft categories in French, and count *1 slot*, *2 slots*; a channel that differs between slots reads *— mixte —*. In English, the Ground Unit Swapper says *Edit in one go*.
- The Weather Editor says why a value is read-only or greyed out, writes knots with a decimal comma in French, and names its read-only fields in both languages.
- The Ground Unit Swapper shows its read-only group and unit names in the suite's read-only style.

**Design review, part 2: colours and states**
- The four tools name a saved mission the same way, *<mission>_MT_<date>-<time>.miz*; a file saved by an earlier version does not pile up suffixes.
- *Save* is the only filled button of each tool.
- The Comm Plan Editor, the Ground Unit Swapper and the Loadout Editor show a side the same way: its name, with a square for blue, a diamond for red and a circle for neutrals.
- The Ground Unit Swapper and the Weather Editor gain *Undo all*, and the bottom bar reads in the same order in the four tools.
- The Comm Plan Editor counts a change made once for several slots as one change (*1 change · 2 slots*), and its type cards keep the aircraft name on one line, with side, category and number of slots below it.
- The Loadout Editor writes *▲ MAX* before a mass above the maximum.
- Softer text and error colours on the dark theme; the home screen takes the gold of the wing's badge.

**Design review, part 3: messages, fields and icons**
- The suite draws its own line icons instead of emoji, the same on every device; the Ground Unit Swapper marks unit families with NATO-style signs (no more headstone for infantry).
- A refused entry stays in its field, marked, with the reason just below it; typing in the field clears the mark.
- A success message goes away after 2 seconds; an error stays at least 5 seconds and closes with a tap.
- Every control shows a 2 px focus outline when reached with the keyboard.

**Design review, part 4: screen sizes and touch**
- The layout follows four screen sizes shared by the whole suite (phone, tablet, desktop, wide screen) instead of a single 600 px threshold; on a wide screen, fields and cards keep a sensible width and more cards sit side by side.
- The home screen shows the tools two by two on a tablet.
- The coalition of a unit stays visible at every screen size, phone included.
- On a touch screen, check boxes are drawn larger inside a 44 px touch area; a click or tap anywhere on a unit's row ticks it.
- Undo all in the Loadout Editor keeps the mark on a refused setting; a field's error message follows a change of language.

**Design review, part 5: type**
- Titles, labels, buttons and messages are set in Oswald, data in Roboto Mono; both are embedded, so the suite looks the same on every device.
- No text is smaller than 12 px, and the whole suite uses a single scale of seven sizes; the tool's name stands out in its header.
- The unit families of the Ground Unit Swapper are easier to read, Artillery, Radar and Unknown above all.
- Placeholder texts are grey, no longer in italics.

**One mission, one save**
- Leaving a tool keeps its changes in the mission, with no question and no download: the next tool starts from them.
- *Save*, in any tool or on the home screen, downloads the whole mission as one file; the home screen shows what is left to save, tool by tool.
- Changes made in one tool can no longer be overwritten by another tool left open.
- *Back to the original mission*, on the home screen, drops everything the tools wrote since the file was loaded.
- Leaving a tool with a refused entry asks first; *Undo all* covers the changes made since the tool was opened or last saved.
- Loading another .miz, or clearing the working file, asks first when there are changes left to save.

**Date, time and credits**
- The Weather Editor writes the date in the language of the tool, *14/06/2026* in French and *2026-06-14* in English, and the time on 24 hours, whatever the browser.
- The start time is named for what it is in DCS: the local time of the theatre, no longer UTC.
- A date or a time can be typed without separators (*0630*).
- Credits open from a small *i*, on the home screen, on each tool's empty screen and on the aircraft drawing of the Loadout Editor.
- In the Comm Plan Editor, a refused frequency stays in its field when the language changes.

## MT-V2.4.0 — 2026-12-09

**Loadout Editor: stores by category**
- In the *Compose a loadout* window, each station's list ranks its stores by category, in the DCS mission editor's order and names: BOMBS, AG MISSILES, ROCKETS, AA MISSILES, FUEL TANKS, PODS, then OTHER. A list of more than 12 stores in two categories or more opens with a row of categories: choosing one keeps only its stores, alongside the search.

## MT-V2.3.0 — 2026-12-05

**Radio and aircraft names**
- The Comm Plan Editor now names the radios that DCS presets in the mission: the UH-1H's single preset radio is the *AN/ARC-51 (UHF)*, and the Ka-50 III's are the *R-828 (VHF FM)* and the *ARK-22 (ADF)*.
- The Comm Plan Editor takes its radios and their bands from the DCS mission editor: 17 more aircraft have named radios, 20 more have bands, and a frequency is now checked against the band the mission editor accepts (the Mi-24P and Mi-8MT R-863, for one, covers 100–399.9 MHz). Radios that the mission editor does not preset are no longer listed.
- The Loadout Editor offers every store the DCS mission editor allows on each pylon, and weighs stores as the mission editor does.
- On the MB-339 PAN, the Loadout Editor's front view also shows outer stations 2 and 9, as on the MB-339A.
- The Loadout Editor no longer offers stores that DCS lists on a pylon but leaves out of its mission editor, such as the SA342 Mistral's and Minigun's fixed weapons; a mission that already carries one keeps it, marked "not offered by DCS" and weighed at 0 kg, as in the mission editor.
- The Loadout Editor names each station as the DCS mission editor does, on the front view, in the *Compose a loadout* window, on the loadout cards and in its messages: the F-4E's fuselage station is 5, and the Mi-24P's wing stations are MSL, 1 to 4 and MSL.
- The Ground Unit Swapper names the F-100D, F-14A Late, F-14A Export and F-14B(U), and shows the early F-14A as *F-14A* instead of *F-14B*.

**Ground Unit Swapper: country**
- The Ground Unit Swapper moves vehicle groups to another country, and to another side when that country belongs to it: a *Country* field in the bulk edit bar, and a *Country* column in the table. The whole group follows; countries that do not have one of the group's vehicles are greyed out. The change can be reverted with ↺, and exported and imported with the other changes.

## MT-V2.2.0 — 2026-11-23

**The Squadron Ready Room family insignia**
- The home screen shows the Mission Tools insignia above the suite line; served by the Ready Room, it shows your wing's emblem instead.
- The browser tab carries the family's icon, and a *Squadron Ready Room family* line sits above the credits.
- Each tool shows the family's icon before its short name in the top bar, and the *Squadron Ready Room family* line above the credits of its empty screen.

**One version number, at the bottom of the home screen**
- The version no longer shows in the top bar or in the suite line: it shows once, at the bottom of the home screen — `MT-V2.2.0` in this release, a build number on the hosted version between two releases.

## MT-V2.1.0 — 2026-11-21

**Build number on the hosted version**
- Between two releases, the bottom of the home screen shows the build number, `MT-V2.0.0+5` for this one; a downloaded release shows none.

**Same words in every question**
- A question that would lose or remove something now backs out with *Keep* in every tool; the Ground Unit Swapper's question about a changes file from another mission backs out with *Don't import*.

**Search hints that say what they search**
- The Weather Editor's preset search reads *Search…*, without an icon; the Loadout Editor's free search says it looks in group and unit names.

**Weight counted like the DCS mission editor**
- The Loadout Editor's estimated weight now adds the gun rounds, at each aircraft's gun percentage, and the aircraft's equipment as set in the mission — IR exhaust suppressors, extra armour, cargo door, water or MW-50 tanks, solo flight… —, as the DCS mission editor does; countermeasures weigh nothing there either. The weight's tooltip shows each part.
- Empty and maximum weights now come from the DCS mission editor for every aircraft: the AH-64A, AH-64D, Su-24M, Su-27, Su-30 and Tu-22M3 change slightly.

**Aircraft equipment in the Loadout Editor**
- *Settings* now set the aircraft's equipment — the DCS mission editor options that weigh, such as IR exhaust suppressors, extra armour, the cargo door or the MW-50 tank — for the checked aircraft, like the other settings: only what you change is written, and a box marked *mixed* means the checked aircraft differ. The weight follows at once.
- The *Gun* field no longer shows for an aircraft without a gun.

**A layout made for the phone**
- Under 600 px wide — a phone, or a folding phone closed — every tool gets a one-line header, a one-row bottom bar where *⋯* holds *Load another .miz*, import and export and *Undo all*, and filters folded behind a *Filters (n)* button that counts the active ones.
- The Ground Unit Swapper and the Loadout Editor show their lists as cards; in the Ground Unit Swapper, tapping a unit opens a panel at the bottom to change its type and skill. The home screen lists the four tools on one screen.
- A tablet, an unfolded phone or a computer keeps the layout as it was; turning or unfolding the device switches layout without losing anything.

## [2.0.0] — 2026-11-18

### Added
- **Repository**: releases are published by a workflow — pushing a branch `release/v<x.y.z>` with the release text, the files and a manifest creates the release and its tag (new `.github/workflows/release.yml` and `tools/release.py`); finished branches are deleted after 7 days. The tools themselves do not change.
- **Loadout Editor**: the front view now covers 45 aircraft types — every aircraft of Goldwolf's DCS Reference Guide that the editor knows: A-10A/C, AH-64D, AJS37, AV-8B, C-101CC, C-130J, F-100D, F-14A/B, F-15C, F-15E, F-16C, F-5E, F-86F, F/A-18C, J-11A, JF-17, Ka-50, L-39ZA, M-2000C, MB-339, MiG-15, MiG-19, MiG-21, MiG-29, Mirage F1, OH-58D, SA342, Su-25, Su-25T, Su-27, Su-33 and UH-1H, besides the Mi-24P, Mi-8MT, F-4E and Mirage F1EE; mirrored stations follow the drawing.
- **Loadout Editor**: the *Compose a loadout* window now refuses loadouts the aircraft cannot use. It follows the station rules that the DCS World mission editor applies to 54 aircraft types (A-10, AV-8B, F-14, F-15E, F-4E, F/A-18C, M-2000C, Mi-24P, MiG-21bis, MiG-29, Mirage F1, Su-34 and others): a clashing weapon is greyed out with the station it clashes with, and a weapon that needs another one — the same missile under the other wing of the M-2000C, for instance — says what to fit and where (*Symmetric* fits it for you). Three rules from the manuals and guides are kept on top: on the AJS37, one air-to-ground weapon at a time (the AKAN gun pod goes with the RB 75 or the RB 05, Sidewinders with anything); on the MiG-21bis, the SPS-141 pod or the ASO-2 dispenser, not both; on the Mi-24P, the weapon compatibility matrices of Chuck's guide, for symmetric and asymmetric loadouts — a pair of weapons of which only one could be fired is refused, and so are bombs on stations 3 and 4 next to a weapon that keeps them from releasing (an empty station counts: a symmetric loadout is easiest built with *Symmetric* on). A loadout from the mission that breaks a rule is flagged and cannot be kept until fixed. Rules read from the DCS World aircraft definitions, the official manuals, Chuck's guides and Goldwolf's DCS Reference Guide.
- **Loadout Editor**: change the country of a group within its side — to a country that already has units in the mission or to another country of the side. The whole group moves (an unchecked aircraft goes with its group); a country that does not fly the aircraft type is greyed out; the callsign is rewritten when the new country writes it differently (a name such as Enfield 1-1, or a number), as the DCS mission editor would. Country and aircraft lists from DCS World (`db_countries.lua`) and pydcs.
- **Loadout Editor**: a group can now move to a country of another side — the country list shows every side, current side first, and the callsign follows the new country. The summary warns, without blocking, when a group departs from an airfield, ship or FARP of its former side, is targeted by another group's task, has tasks against groups, or is named in triggers. Airfield names from pydcs.
- **All tools**: with unsaved changes, the browser asks before the page is closed or reloaded; pull-to-refresh is off; the back gesture or button in a tool returns to the suite's home screen, asking first like the ◄ button does.
- **Tests**: a round-trip bench (`tests/run_roundtrips.py`) opens a mission in each tool, saves it with and without a change, and reads the result back in the tool and with a real Lua interpreter; it runs on the three sample missions in `tests/fixtures/` or on any mission given to it.
- **Loadout Editor**: weights can be shown in kg or lbs — a *kg | lbs* switch in *Settings* applies to the Weight column, *Compose a loadout* and the fuel field; the choice is remembered, and the mission file stays in kg.

### Changed
- **All tools**: the suite now has a single version number, shown on the home screen; the tools and their cards no longer show their own.
- **Ground Unit Swapper, on a phone**: the *Bulk edit* bar folds under its title, like the filters, and starts folded on screens 560 px wide or less, so the unit list starts higher.
- **All tools**: the tools now run only inside Mission Tools — the single self-contained page, online or offline. A tool file opened on its own shows one line that points to Mission Tools; only the full page is published.
- **All tools**: messages now look and behave the same across the suite — they appear bottom right, just above the bottom bar so they never hide *Save*, marked ✅ ⚠️ ❌ by kind, errors staying 6 s; confirmations open in the suite's own window (Cancel, Escape or a tap outside to back out) instead of the browser's dialog; every tool shows the same loading spinner while a mission is read, and the Weather Editor's custom-weather notice moves under the header, like the Ground Unit Swapper's.
- **All tools**: messages say what happened in plain words — an unreadable file, a failed save or a wrong comm plan each get one clear sentence instead of a technical error; the Comm Plan Editor and the Weather Editor confirm a loaded mission like the other tools; the home screen refuses a file that is not a mission before keeping it, and leaving a tool says what happens to unsaved changes; every drop zone reads the same, and the Loadout Editor gets its own icon.
- **All tools**: one folding sign across the suite — a triangle in the tool's colour, left of the title, that turns when open — and the whole header folds, with larger touch targets; the Comm Plan Editor and the Ground Unit Swapper move their two rare actions into a menu, which keeps their bottom bar to two rows on a phone; the Ground Unit Swapper's filters fold away (folded by default on a phone, with a count of active filters) and its banner becomes a one-line hint, giving the table twice the height on a phone; the drop screen fits a phone held sideways; on the home screen, messages no longer hide the working-file bar.
- **All tools**: finishing touches — Roboto Mono is now embedded, so numbers look the same on every machine; the language button and the back button are full-size touch targets; the Ground Unit Swapper is olive again (it borrowed the Comm Plan Editor's amber); the Comm Plan Editor's filters look like the other tools'; labels, counters and saved-file names read the same in all four tools; clearing every change in the Comm Plan Editor, or loading another mission with unsaved changes in the other tools, now asks first.
- **All tools, on a phone or a tablet**: every button, list and field is at least 44 px tall and wide to the finger (sizes with a mouse are unchanged); the home screen shows the working file's name on a row of its own; the Ground Unit Swapper hides the Coalition and Family columns on narrow screens (the filters still set them) and, on a phone, puts each unit on two rows with the new type and skill full width; the Loadout Editor's *Compose a loadout* window gives each station's list a full-width row and shows the weapon's whole name.
- **All tools**: the save message reads the same in the four tools (*demo_mission_weather_20261110-105529.miz saved — 3 changes*), and counts in messages and in the *Save* tip agree with their number; saving a mission already saved by another tool replaces that tool's suffix instead of adding one, so file names no longer grow from tool to tool; the Weather Editor no longer says *Custom* — clouds without a preset are *clouds set by hand* — and the Ground Unit Swapper and the Loadout Editor show *Writing changes…* while saving; in English, *Undo all* is used everywhere.
- **Loadout Editor**: the estimated weight now covers 167 aircraft types — every type the editor knows except the B-17G, C-47 and Ju-88A4 — with empty and maximum weights read in DCS World 2.9.31; it covered four types before.

### Fixed
- **All tools**: reopening a tool with unsaved changes after the working file has changed — saved in another tool, or another mission picked on the home screen — now asks whether to reload it or keep your changes, instead of erasing them; a mission picked again under the same name is read again; the Ground Unit Swapper, once saved, starts from the saved file like the other tools; its type cell can be opened from the keyboard.
- **Ground Unit Swapper**: unit names such as the ZSU-23-4 Shilka's "Gun Dish" no longer show stray backslashes.
- **Loadout Editor**: the F-5E front view is drawn in the theme's colour like the others, and the MiG-21bis attachment points sit on their pylons.
- **All tools**: the check made after writing a mission now reads it with Lua's own table grammar, so a missing separator between two fields stops the save instead of passing unnoticed, and a mission with such a defect is refused when opened. The Loadout Editor's country and side change now writes missions saved by pydcs and the generators built on it, which leave no comma after the last field of a table, correctly.
- **Weather Editor**: switching language no longer puts the mission's values back on screen over your unsaved changes, which stayed the ones to be saved; on a phone, the wind and cloud-base fields are wide enough to read what you type — each wind level gets a row of its own.
- **Weather Editor**: a value typed out of range is refused and the field goes back to its previous value, with a message giving the rule — wind direction a whole number from 0 to 359, wind speed and cloud base zero or more, date and time required.
- **Weather Editor**: on a phone, the date and the start time each get a row, and the time's ↺ no longer touches the edge of its box.
- **Loadout Editor**: countries of a side that the mission file does not list (pydcs and the generators built on it leave out a side without units) are greyed out in the country list — moving a group there could not be saved and blocked every later save; a message no longer covers *Apply to selection*.
- **Ground Unit Swapper**: in a cell's type list, Enter picks the first match after typing, as in every other list of the suite.
- **All tools**: a file, unit or livery name containing `$&` or `$'` shows as it is in messages.
- **Comm Plan Editor**: the Mirage F1CE and F1BE radios are now named as in the DCS World mission editor — TRAP 136 and TRAP 137B, as on the F1EE, instead of TRAP 138 and TRAP 139 — and show their frequency band.
- **Loadout Editor**: the maximum fuel shown under the fuel field is now accepted when typed, also for the few aircraft whose maximum has more than two decimals (F-15ESE, Spitfire LF Mk. IX).

## [1.4.0] — 2026-11-08

### Added
- **Loadout Editor**: an estimated weight for each Mi-24P, Mi-8MTV2, F-4E and Mirage F1EE — empty weight, fuel and stores, gun not counted, detailed on hover — in orange above the recommended maximum, which stays allowed; the *Compose a loadout* window starts from the loadout of the selected aircraft and adds their take-off weight. Empty and maximum weights from the DCS World aircraft definitions.
- **Loadout Editor**: the settings show the values of the selected aircraft — or their range when they differ — and only a changed field is applied; sliders set the fuel as a percentage of the type's maximum and the gun in %, the fields still taking a number.
- **Comm Plan Editor**: each radio shows its frequency band under its name; a frequency typed outside the band is refused with the band quoted, one already in the mission is shown in orange without blocking the save, and an imported template value outside the band is skipped. Bands from the DCS World mission editor, cross-checked with Chuck's Guide for the Mi-24P; Mi-8MTV2 from Chuck's Guide, Mirage F1EE from the Aerges manual; radios without a known band are unchanged.

### Changed
- **Licence**: from this release, DCS Mission Tools is licensed under the GNU AGPL-3.0-or-later instead of MIT: any use, commercial included, must publish its source under the same licence, hosted services included; an additional term (section 7(b)) requires every interface to keep the credit line *Based on Mission Tools by MirabelleBenou and the 4th VEAW virtual wing*, now shown at the bottom of the board and of each tool's start screen. Releases up to v1.3.0 remain under MIT. The pydcs tables (LGPL-3.0-or-later) and Goldwolf's drawings keep their own terms.
- **Loadout Editor**: a livery can now be applied to aircraft of any country; the summary warns that the DCS mission editor does not offer it for that country, while the game shows it.

### Fixed
- **Comm Plan Editor** and **Ground Unit Swapper**: on a narrow screen the footer wraps instead of pushing the *Save* button off-screen; the Ground Unit Swapper's unit counter follows the language.
- **Comm Plan Editor**: radio names now follow the DCS World mission editor for the A-10C II, C-130J-30, M-2000C, OH-58D Kiowa Warrior, SA342 Gazelle, F-15E and AV-8B — only the Gazelle's FM radio has presets in the mission (its UHF and VHF AM radios have none), the Kiowa gets a fourth radio and the Harrier a third — and these radios now show their frequency band, except the M-2000C's V/UHF radio.
- **Loadout Editor**: with *Symmetric* ticked in *Compose a loadout*, the twin station now gets the mirror weapon when it has its own left/right reference (F-4E) or another reference with the same name (Mi-24P), and a station says when its twin has no equivalent — the same rule as Mission Plan's Flight Configurator.
- **Loadout Editor**: a weapon offered on both sides under the same name now shows its side (*left* / *right*), e.g. the Mi-24P's Kord door guns; choosing the Kord on one door removes it from the other and says so, as it can only be fitted on one door.
- **All tools**: on a narrow screen (under 560 px) the header now takes two lines — back, tool name and language, then version and file name — instead of running off the right edge; the loaded file name stays readable.
- **Loadout Editor**: the take-off weight in *Compose a loadout* no longer takes the fuel of selected aircraft whose loadout cannot be changed; a setting typed while none of the selected aircraft can take it now stays in the summary, applied to 0 aircraft, instead of vanishing.

## [1.3.0] — 2026-11-05

### Added
- **Loadout Editor**: pick a loadout already in the mission — shown by weapon name — and apply it to every selected aircraft of the same type, players and AI alike; set fuel, flares, chaff and gun in bulk, with the current values and each type's limits shown; apply a livery within the same type and country. Each payload is rewritten whole and verified before the file is offered for download. Weapon names come from pydcs (LGPL-3.0-or-later).
- **Loadout Editor**: compose a loadout station by station, from scratch or from a loadout of the mission, with the weapons each station accepts, mirrored stations and the total weight; a front view of the aircraft for the Mi-24P, Mi-8MTV2, F-4E and Mirage F1EE, the station list for every other type. Front-view drawings by Goldwolf (DCS Reference Guide), used with permission and not covered by the MIT licence; station data from pydcs (LGPL-3.0-or-later).

### Removed
- **Foothold Configurator** is no longer planned: its *Coming soon* tile is gone from the board and from the README.

### Changed
- A *Coming soon* tile now keeps the width of a tool tile instead of stretching across the board.
- **Comm Plan Editor**: channels are numbered as in the cockpit (the Mi-24P's R-863 and R-828 start at channel 0), with the mission file's number in a tooltip; radio names come from a block shared with Mission Plan. The .miz and the template keep the mission file's numbering.
- **Loadout Editor**: one *Apply to selection* button applies the chosen loadout, settings and livery together, under a summary of what will change; the *Compose a loadout* window now keeps the loadout for that button; a livery of another country is dimmed and explained; loadout letters no longer change when the file is saved; the drawing credit sits at the top right of the view.
- **All tools**: every drop-down list opens in the suite's own style instead of the system menu (white on Android), with a search field at the top of any list longer than 15 entries — the aircraft type filter of the Loadout Editor among them; in the Ground Unit Swapper, the Group, Unit and Type filters become such lists and the type pickers share the same look.

## [1.2.1] — 2026-10-16

### Fixed
- **One language across the suite**: switching language on the board or inside any tool now switches the whole suite, open tools included.
- Switching language no longer replaces the loaded file name with "No file loaded".
- Each tool card on the board shows the tool's actual version, read from the tool at build time.

### Changed
- The build script reads `modules/` and writes `dist/dcs_mission_tools.html`, matching the repository layout.

## [1.2.0] — 2026-05-30

First **unified** release of the suite: the three tools and the shell are aligned on a single version.

### Added
- Single-file suite `dcs_mission_tools.html` bundling Comm Plan Editor, Ground Unit Swapper and Weather Editor in isolated iframes.
- **Shared working file**: a `.miz` flows between tools, edits accumulate until you save.
- JSZip **bundled** into each tool → fully offline.

### Changed
- **Ground Unit Swapper**: families regrouped (**AirDef** = SAM + AAA, **Unarmed** = Logistics + Infra/C2); condensed filters; denser table (current type on one line, *new type* and *skill* aligned).
- Chassis homogenized across the three tools (layout, header, saving, internationalization).

### Fixed
- Saving now produces a clean `.miz` (no more `.miz.zip`); consistent extension check.
- Action bar stays anchored at the bottom, both standalone and embedded.
- Landing page scrolling restored on mobile.
- "Unsaved changes" warning working across all three tools.

---

> Per-tool version numbers from before are consolidated starting with this `1.2.0` release.

[2.0.0]: https://github.com/MirabelleBenou/dcs-mission-tools/compare/v1.4.0...v2.0.0
[1.4.0]: https://github.com/MirabelleBenou/dcs-mission-tools/compare/v1.3.0...v1.4.0
[1.3.0]: https://github.com/MirabelleBenou/dcs-mission-tools/compare/V1.2.1...v1.3.0
[1.2.1]: https://github.com/MirabelleBenou/dcs-mission-tools/compare/V1.2.0...V1.2.1
[1.2.0]: https://github.com/MirabelleBenou/dcs-mission-tools/releases/tag/V1.2.0
