# Changelog

All notable changes to this project are documented here.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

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

[Unreleased]: https://github.com/qxDawidxp/bss-sticker-tracker/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/qxDawidxp/bss-sticker-tracker/releases/tag/v1.0.0
