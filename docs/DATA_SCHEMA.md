# `stickers.json` data schema (version 3.3)

The app reads everything about stickers from `data/stickers.json`. Nothing about stickers is hard-coded, so you can fix or extend the data by editing this file.

Top level:

```json
{ "meta": { ... }, "stickers": [ { ... }, ... ] }
```

## `meta`

| Field | Meaning |
|---|---|
| `title`, `generated`, `schema_version` | Data set name, snapshot date and schema version (shown in Help → About). The version may be a number (`3`) or a string (`"3.3"`); the app compares it leniently |
| `sources` | List of source descriptions |
| `in_game_counts` | Reference totals from the game |
| `difficulty_tiers` | Tier number → name (`"1": "Easy"` … `"6": "Limited / event-only / exclusive"`) |
| `difficulty_method` | Text description of the difficulty heuristic |
| `hive_priority` | Description of the hive-priority fields, their `sources` and the `derivation_rules` for Derived values |
| `source_fields` | Description of the source-status fields |

## Each sticker

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Unique slug. **Progress is stored by id, so never change an existing id.** |
| `name` | string | Display name |
| `category` | string | `hive_sticker`, `hive_skin`, `cub_skin` or `voucher` |
| `sub_group` | string | bee, bear, critter, mob, leaf, tool, mushroom, star_sign, field_stamp, beesmas, decoration, painting, nectar_icon, roblox_games, misc, secret, hive_skin, cub_skin, voucher |
| `wiki_type` | string | Raw wiki category |
| `events` | list / null | Event tags, e.g. `["Beesmas"]` |
| `index_order` | int | Position in the wiki index list within its category (secrets included) |
| `in_game_index_position` | int / null | Position in the in-game Sticker Index grid (null for secret stickers) |
| `in_sticker_index` | bool | `false` only for secret stickers; they're left out of the category totals |
| `flavor_text` | string | In-game description |
| `stack_boost` | string | Permanent Sticker Stack boost, verbatim (e.g. `"+3% Flame Pollen"`) |
| `boost_stat` | string / null | Normalized key of the boost, e.g. `capacity_pct`, `red_pollen`, `bgp`, `hpp`, `crit_power`, `pepper_pollen` |
| `stack_reward` | string | One-time reward for stacking |
| `obtain_methods` | list | See below |
| `printer_eggs` | object / null | Egg name → `"About 1 in N"` |
| `difficulty_tier` | int 1–6 | 1 Easy, 2 Medium, 3 Hard, 4 Very Hard, 5 Near-impossible, 6 Limited / event-only / exclusive |
| `difficulty_label` | string | Tier name |
| `difficulty_score` | number | Lower = easier; tier 6 is 10 or more so it sorts last |
| `difficulty_rank` | int | 1 = easiest overall. **The default sort.** |
| `easiest_method` | string | The method the score is based on. Never null since schema 3: for stickers you can't get right now it's the best known method with a bracketed label, e.g. `"… (this source has ended)"` |
| `easiest_method_available` | bool | Whether `easiest_method` works right now |
| `source_status` | string | `available`, `seasonal`, `ended` or `exclusive`: whether any method works right now |
| `obtain_summary` | string | One readable line with every known source. Never empty |
| `source_note` | string / null | Explanation for stickers that can't be obtained right now |
| `tips` | string | 1–3 sentences of practical, hive-neutral advice |
| `hive_priority` | object | `{red, blue, white}`, each `true` / `false` (never null since schema 3) |
| `hive_priority_level` | object | `{red, blue, white}`: Highest, High, In Between, Low, Lowest, Not Helpful or Optional |
| `hive_priority_source` | object | `{red, blue, white}`: `community sheet`, `community sheet note`, `HeroBSS stat list`, `playstyle review` or (older data) `derived` |
| `hive_priority_derived` | object | `{red, blue, white}`: `true` when the source is `playstyle review` or `derived` (an estimate) |
| `hive_priority_basis` | object | `{red, blue, white}`: list of short strings explaining the value (the app's "Why?" tooltip) |
| `tradeable` | bool / null | `null` = unknown |
| `tradeable_note` | string / null | |
| `icon_file` | string | Path relative to the data folder, e.g. `icons/sitting_green_shirt_bear.png` |
| `icon_url` | string | Wiki source URL (reference only) |
| `stacked` | bool | Always `false` in the public data; real progress lives in `%APPDATA%\BSSStickerTracker\progress.json` |

### `obtain_methods[]`

| Field | Meaning |
|---|---|
| `method` | Text of the method |
| `odds_text` | Verbatim rarity or odds, or `null` |
| `odds_numeric` | Probability 0–1, or `null` |
| `kind` | sticker_printer, planter, sticker_sprout, seeker_quest, seeker_field, hidden_sticker, leaderboard, feeding, bee_find, mob_drop, puffshroom, robux, achievement, challenge, quest_or_milestone, tool_or_machine, other |
| `availability` | `available`, `seasonal`, `ended`, `exclusive` or `bundle_unknown` |
| `score` | Difficulty score of this method |
| `notes` | Extra remarks, or `null` |
| `best_egg` | *(optional)* Cheapest printer egg for this sticker |
| `seeker_quest_pct` | *(optional)* `{rank0, rank200, rank500}`: % chance per Sticker-Seeker quest |
| `planter_guaranteed_slot_chance` | *(optional)* Chance (0–1) from the Sticker Planter's guaranteed slot |

## Hive priority

For each colour, `hive_priority` is:

- `true`: the level is **Highest** or **High** (red: also if the boost is on the HeroBSS stat list)
- `false`: not a top priority (not the same as useless)

`hive_priority_source` says where the value comes from. `community sheet`, `community sheet note` and `HeroBSS stat list` are shown with a **Community** badge. `playstyle review` gets a muted **Playstyle** badge (rated by what that hive colour's bees and boosts actually use) and `derived` a muted **Derived** badge; both get an outlined `~` list badge, because they are estimates (rules in `meta.hive_priority.derivation_rules`). Settings → *Include derived (estimated) priorities* (on by default) decides whether derived values count for the badges, the *Priority only* filter, the *Priority first* sort and the counter.

Older data (schema 2) could have `null` here; the app still shows that as "No data for this hive colour", never as "not priority".

## Difficulty

Each method gets a score: a rarity word, or for "1 in N" odds `1.2 + 0.8·log10(N)`, with adjustments for printer egg cost, planters, leaderboards and deterministic quests. A sticker's score is its easiest **currently available** method. Tiers: ≤1.9 Easy, ≤2.6 Medium, ≤3.4 Hard, ≤4.3 Very Hard, above that Near-impossible; no available method = 6 Limited. The app doesn't recompute this; it uses `difficulty_rank`, `difficulty_tier` and `difficulty_score` as given.

## Rules the app follows

- Text is shown verbatim; `null` shows as "unknown".
- Unknown extra fields are ignored, and every field except `id` is optional.
- A missing icon shows a grey "?" placeholder.
- If `stickers.json` in the external `data/` folder is broken, the app says so and uses its built-in copy.
- If the external `stickers.json` has an older `schema_version` than the built-in copy, the app uses the built-in copy and offers to update the folder (backing up the old file).
- Every known obtain method is always listed, whatever `source_status` is. If `easiest_method` is missing (old data), the app shows `obtain_summary`, then the first obtain method, and only then "No source listed".

## Licence

The data is CC BY-SA 3.0 (derived from the Bee Swarm Simulator Fandom wiki). Changes you make must stay under CC BY-SA 3.0. See [DATA_LICENSE.md](../DATA_LICENSE.md).
