# `stickers.json` data schema (version 2)

The app reads everything about stickers from `data/stickers.json`. Nothing about stickers is hard-coded, so you can fix or extend the data by editing this file.

Top level:

```json
{ "meta": { ... }, "stickers": [ { ... }, ... ] }
```

## `meta`

| Field | Meaning |
|---|---|
| `title`, `generated`, `schema_version` | Data set name, snapshot date and schema version (shown in Help → About) |
| `sources` | List of source descriptions |
| `in_game_counts` | Reference totals from the game |
| `difficulty_tiers` | Tier number → name (`"1": "Easy"` … `"6": "Limited / event-only / exclusive"`) |
| `difficulty_method` | Text description of the difficulty heuristic |
| `hive_priority` | Description of the hive-priority fields and their `sources` |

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
| `easiest_method` | string / null | The currently available method the score is based on |
| `tips` | string | 1–3 sentences of practical, hive-neutral advice |
| `hive_priority` | object | `{red, blue, white}`, each `true` / `false` / `null` |
| `hive_priority_level` | object | `{red, blue, white}`: the raw community rating (Highest, High, In Between, Low, Lowest, Not Helpful, Optional) or `null` |
| `hive_priority_basis` | object | `{red, blue, white}`: list of short strings explaining the flag |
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

- `true`: rated **Highest** or **High** by the community priority guide (red: also if the boost is on the HeroBSS stat list)
- `false`: covered by the sources but not a top priority (not the same as useless)
- `null`: not covered by the sources. The app shows "No data for this hive colour", never "not priority".

## Difficulty

Each method gets a score: a rarity word, or for "1 in N" odds `1.2 + 0.8·log10(N)`, with adjustments for printer egg cost, planters, leaderboards and deterministic quests. A sticker's score is its easiest **currently available** method. Tiers: ≤1.9 Easy, ≤2.6 Medium, ≤3.4 Hard, ≤4.3 Very Hard, above that Near-impossible; no available method = 6 Limited. The app doesn't recompute this; it uses `difficulty_rank`, `difficulty_tier` and `difficulty_score` as given.

## Rules the app follows

- Text is shown verbatim; `null` shows as "unknown".
- Unknown extra fields are ignored, and every field except `id` is optional.
- A missing icon shows a grey "?" placeholder.
- If `stickers.json` in the external `data/` folder is broken, the app says so and uses its built-in copy.

## Licence

The data is CC BY-SA 3.0 (derived from the Bee Swarm Simulator Fandom wiki). Changes you make must stay under CC BY-SA 3.0. See [DATA_LICENSE.md](../DATA_LICENSE.md).
