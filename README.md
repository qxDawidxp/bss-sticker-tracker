# BSS Sticker Tracker

Track every Bee Swarm Simulator sticker you've stacked, sorted from easiest to impossible, with hive-colour priorities for Red, Blue and White hives.

[![Latest release](https://img.shields.io/github/v/release/qxDawidxp/bss-sticker-tracker)](https://github.com/qxDawidxp/bss-sticker-tracker/releases/latest)
[![Code licence: MIT](https://img.shields.io/github/license/qxDawidxp/bss-sticker-tracker)](LICENSE)
[![Data licence: CC BY-SA 3.0](https://img.shields.io/badge/data-CC%20BY--SA%203.0-lightgrey)](DATA_LICENSE.md)

> **Unofficial fan project.** Not affiliated with, endorsed by, or sponsored by Onett, Onett Games, Bee Swarm Simulator, or Roblox.

## Screenshots

![Main window](docs/screenshots/main.png)
![Detail pane with the priority badge](docs/screenshots/detail.png)
![First-run hive colour dialog](docs/screenshots/first-run.png)
![Done tab](docs/screenshots/done.png)

*Screenshots still to be added: main list, detail pane with the priority badge, first-run hive dialog, and the Done tab (see [docs/screenshots](docs/screenshots/README.md)).*

## Features

- **All 291 stickers** (259 hive stickers, 12 hive skins, 12 cub skins, 6 vouchers, plus 2 secret stickers), sorted **easiest to impossible**.
- **Difficulty tiers** from 1 Easy to 6 Limited, shown as coloured badges.
- **Hive-colour selector** (Red / Blue / White / All) with **★ Priority for your hive** badges, R / B / W chips in All mode, a *Priority only* filter, a *Priority first* sort and a priority progress counter.
- **Missing / Done / All tabs** plus a *Next 10 easiest missing* view. Tick a sticker and it moves to Done.
- **Search and filters**: text search, category, group, tier, hide limited stickers, show secret stickers.
- **Per-category progress** (`Hive Stickers 12/259 · Hive Skins 1/12 · …`) and an overall progress bar.
- **Every obtain method** with its odds (as a % and "1 in N"), availability, notes, Sticker Printer egg odds, Sticker-Seeker quest chances and tips.
- **Import / export progress** (merge or replace).
- **Editable data**: drop an updated `data/` folder next to the exe; no rebuild needed.
- Dark mode, and a built-in "What do these terms mean?" guide.

## Download

Get **`BSSStickerTracker.exe`** from the **[latest release](https://github.com/qxDawidxp/bss-sticker-tracker/releases/latest)**. It's a single file with the data built in; just run it. No install needed. Windows only.

`BSSStickerTracker-data.zip` on the same page holds the editable data folder, for updating the data without a new exe (see [Updating the data](#updating-the-data)).

> **Windows SmartScreen** may say "Windows protected your PC" because the exe isn't code-signed. That's expected for small open-source tools. Click **More info → Run anyway**. The full source is in this repo, so you can also [build it yourself](#build-from-source).

## How to use

1. **First run:** pick your hive colour (Red, Blue, White, or All). You can change it any time with the **Hive** dropdown or in **⚙ Settings**.
2. **Tick stickers** you've already stacked (check the in-game Sticker Index; stacked ones have a green check). Ticked stickers move to the **Done** tab, and unticking moves them back.
3. Click any sticker to see how to get it. Look for the **★ Priority for your hive** badge, or tick **Priority only**.
4. **Back up or move your progress** with **File → Export progress / Import progress**.

Your progress and settings are saved automatically in `%APPDATA%\BSSStickerTracker\` (`progress.json`, `settings.json`).

**Help → What do these terms mean?** explains stickers, the Sticker Stack, tiers, hive colours and every field in the detail pane.

## Updating the data

The app loads `data\stickers.json` and `data\icons\` from a **`data` folder next to the exe** if there is one, and otherwise uses the copy built into the exe.

1. Download `BSSStickerTracker-data.zip` from a release (or use **File → Open data folder**, which offers to create an editable copy).
2. Put the `data` folder next to `BSSStickerTracker.exe` and edit `data\stickers.json`.
3. Press **F5** (File → Reload data).

If the JSON has a mistake, the app tells you where and falls back to the built-in data. The format is documented in **[docs/DATA_SCHEMA.md](docs/DATA_SCHEMA.md)**. Keep each sticker's `id` unchanged, because progress is stored by id.

## Build from source

Requires **Python 3.11+** on Windows.

```
pip install -r requirements.txt -r requirements-dev.txt
python src\bss_sticker_tracker
```

Build the exe with **`build.bat`** (or `pyinstaller --noconfirm BSSStickerTracker.spec`). The result is `dist\BSSStickerTracker.exe`.

Run the tests with `python -m pytest tests -q`.

Releases are built by GitHub Actions: pushing a tag like `v1.0.1` builds the exe and data zip and publishes a release. The version lives in `src/bss_sticker_tracker/__init__.py`.

## Contributing data fixes

Corrections are welcome: new stickers, changed odds, a new Beesmas, better tips.

1. Edit `data/stickers.json`, keeping the existing fields and ids (see [docs/DATA_SCHEMA.md](docs/DATA_SCHEMA.md)).
2. Add icons for new stickers to `data/icons/<id>.png`.
3. Run `python -m pytest tests -q`.
4. Open a pull request and **link your source** (a wiki page, patch notes, etc.).

Data contributions are licensed under CC BY-SA 3.0, like the rest of the data.

## Data credits and licensing

- **Code:** [MIT](LICENSE).
- **Sticker data** (names, flavor text, boosts, rewards, obtain methods, odds) is derived from the **[Bee Swarm Simulator Wiki on Fandom](https://bee-swarm-simulator.fandom.com/)**, licensed under **[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)**. The data was restructured, normalized and scored for this app; the derived data is also CC BY-SA 3.0. See **[DATA_LICENSE.md](DATA_LICENSE.md)**.
- **Hive-priority flags are community-sourced advice, not official.** They summarise ratings from:
  - the community **["Sticker Priority Guide (for all Hives)"](https://docs.google.com/spreadsheets/d/18aFwINBhPip9QwW8vT5Wm_VQKFQQ5ipjL7N-68lXjzc)** Google Sheet (Blue, White and Red tabs, linked from the *Definitive Blue Hive Guide*);
  - the **HeroBSS Red Boost Guide** stat list (red hives);
  - as a blue-hive cross-check, **["Sticker Stack Priority for Blue Hives"](https://docs.google.com/spreadsheets/d/1wmk66W3HmubRozLEEcPiQ4A3bSui6S25bommqqKtlQA)** by baspas and pinecheese.

  These ratings are the original authors' work; the flags are only a summary of them. If you're an author and want your information changed or removed, please [open an issue](https://github.com/qxDawidxp/bss-sticker-tracker/issues) and it will be done.
- **Sticker icons** (`data/icons/`) are **game art from Bee Swarm Simulator, © Onett / Onett Games**, taken from the wiki. They are used for identification only, are **not** covered by the MIT or CC licences, and no ownership is claimed. The app's own icon is a generic honeycomb, not game art.
- **Difficulty tiers** are a documented heuristic computed for this data, not game data.

## Disclaimer

BSS Sticker Tracker is an unofficial fan-made tool. It is not affiliated with, endorsed by, or sponsored by Onett, Onett Games, Bee Swarm Simulator, or Roblox. Bee Swarm Simulator and Roblox are trademarks of their respective owners. Data may be incomplete or out of date; check the in-game Sticker Index.
