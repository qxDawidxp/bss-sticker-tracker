# Data license and credits

## Sticker data (`stickers.json`, `stickers.csv`)
Licensed under **Creative Commons Attribution-ShareAlike 3.0 Unported (CC BY-SA 3.0)**: https://creativecommons.org/licenses/by-sa/3.0/

The sticker names, flavor text, stack boosts, stack rewards, obtain-method text, rarity wording, Sticker Printer egg odds, index order and Sticker-Seeker / Sticker Planter probabilities are derived from the **Bee Swarm Simulator Wiki on Fandom** (https://bee-swarm-simulator.fandom.com/), community-written text licensed under CC BY-SA 3.0. See https://bee-swarm-simulator.fandom.com/wiki/Bee_Swarm_Simulator_Wiki:Copyrights and the page histories there for the authors.

The following were added or computed for this data set and are released under the same CC BY-SA 3.0 licence:
- `difficulty_*`, `easiest_method`, per-method `score` (a documented heuristic, see README)
- `tips` (derived from each sticker's own obtain methods)
- `boost_stat` (a normalized key of the stack boost)
- `hive_priority`, `hive_priority_level`, `hive_priority_basis` (see below)

Changes were made to the original wiki data: it was restructured into JSON, normalized, scored and combined with the sources below.

**You may** share and adapt the data, including commercially, **if you** give attribution (credit the Bee Swarm Simulator Wiki on Fandom and link the licence), indicate if you made changes, and distribute your contributions under CC BY-SA 3.0.

## Hive-priority information
`hive_priority*` flags are a summary of ratings from community guides. They are the original authors' work, not ours:
- The community **"Sticker Priority Guide (for all Hives)"** Google Sheet (Blue, White and Red tabs): https://docs.google.com/spreadsheets/d/18aFwINBhPip9QwW8vT5Wm_VQKFQQ5ipjL7N-68lXjzc (linked from the *Definitive Blue Hive Guide*). The sheet does not name its author. Priority = the colour of each sticker's "HOW TO GET?" cell, read against the sheet's own key.
- **HeroBSS Red Boost Guide**: the stat list used for red hives.
- Cross-check only: **"Sticker Stack Priority for Blue Hives"** by baspas and pinecheese: https://docs.google.com/spreadsheets/d/1wmk66W3HmubRozLEEcPiQ4A3bSui6S25bommqqKtlQA

These sources state no licence. If you are an author and want your information changed or removed, please open an issue.

## Icons (`icons/`)
The sticker icons are **game art from Bee Swarm Simulator, © Onett / Onett Games**, obtained from the wiki. They are used for identification only. They are **not** covered by CC BY-SA or MIT, and no ownership is claimed. All rights remain with their owners.

## Disclaimer
This is an unofficial fan project. It is not affiliated with, endorsed by, or sponsored by Onett, Onett Games, Bee Swarm Simulator, or Roblox. Bee Swarm Simulator and Roblox are trademarks of their respective owners. The data may be incomplete or out of date; check the in-game Sticker Index.

## Code
The application code is licensed separately under the MIT License (see `LICENSE` in the code repository).
