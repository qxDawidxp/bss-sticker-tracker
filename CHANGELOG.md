# Changelog

All notable changes to this project are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.1.2] - 2026-12-09

### Fixed
- After **Update now**, the new version failed to start ("DLL load failed while importing QtCore", plus a "Failed to remove temporary directory" warning). The restart now starts the new exe with a clean environment. The update itself had already been installed; starting the app again by hand worked.

## [1.1.1] - 2026-12-09

### Changed
- Data v3.3: hive priorities researched per hive playstyle (goo and honey tokens favour white, flames and crit favour red, bubbles and hive conversion favour blue).
  - New **Playstyle** badge for priorities rated by what each hive colour's bees and boosts use, not by the community sheet. *Include derived (estimated) priorities* covers Playstyle and Derived values.
  - The data version may now be a string such as `"3.3"`; it is compared leniently, and an external data folder with an older version is offered an update.
- The top progress counts include the 2 secret stickers (Hive Stickers x/261, overall x/291) while *Show secret stickers* is ticked.

### Fixed
- JSON files saved with a UTF-8 byte-order mark (as some Windows editors do) now load instead of being rejected.

## [1.1.0] - 2026-12-09

### Added
- Data v3: no more "source not found", priorities for all hive colours with Derived badge.
  - Every sticker now has a priority rating for Red, Blue and White. Ratings from community guides are marked **Community**; estimates are marked **Derived** (muted badge in the detail pane, outlined `~` badge in the list) with a tooltip explaining what that means.
  - Settings → **Include derived (estimated) priorities** (on by default). When off, derived values don't count for the badges, the *Priority only* filter, the *Priority first* sort or the priority counter.
  - Stickers that can't be obtained right now show a **Seasonal**, **Ended** or **Exclusive** badge, every known source and a short note. The list shows their best known method greyed out instead of an empty cell.
- **Update check**: at startup (and from Help → Check for updates) the app looks for a newer GitHub release and offers to download it, verify its SHA-256 checksum, swap it in and restart. *Skip this version* and an off switch in Settings are included.
- If the `data/` folder next to the exe holds older data (schema below 3), the app uses its built-in data and offers to update the folder, keeping a backup.

### Changed
- Secret stickers (the YouTube Play Button and the Gamer Chat Icon) are now listed by default, with their own counter. The *Show secret stickers* choice is remembered.
- The priority counter follows the same rule as the badges.
- Sticker data updated to schema 3 (snapshot 2026-12-08).

## [1.0.0] - 2026-12-08

### Added
- First public release for every player.
- Hive-colour selector (Red / Blue / White / All): asked once on first run, changeable in Settings or from the toolbar.
- "★ Priority for your hive" badges (R / B / W chips for All), a Hive priority section in the detail pane, a "Priority only" filter, a "Priority first, then easiest" sort and a priority progress counter.
- Progress starts empty for new users.
- Import progress with Merge or Replace (unknown sticker ids are ignored); Export and Reset progress.
- External, editable `data/` folder next to the exe (falls back to the built-in copy, including when the external JSON is broken), plus Reload data and Open data folder actions.
- In-app primer: Help → "What do these terms mean?".
- About & credits dialog with data version, data source, licences and the disclaimer.
- GitHub Actions: Windows exe and data zip built on every `v*` tag; CI runs the data tests.

[Unreleased]: https://github.com/qxDawidxp/bss-sticker-tracker/compare/v1.1.2...HEAD
[1.1.2]: https://github.com/qxDawidxp/bss-sticker-tracker/compare/v1.1.1...v1.1.2
[1.1.1]: https://github.com/qxDawidxp/bss-sticker-tracker/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/qxDawidxp/bss-sticker-tracker/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/qxDawidxp/bss-sticker-tracker/releases/tag/v1.0.0
