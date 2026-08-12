# CS2 GSI JSON — Complete Field Reference

The game POSTs this JSON to your endpoint. Top-level keys depend on the `"data"` block in your `gamestate_integration_*.cfg`. Fields are omitted from the payload when their data block is `"0"`.

## Top-level object

```jsonc
{
  "provider":  { ... },        // game identity
  "map":       { ... },        // current map state, scores, teams
  "round":     { ... },        // round phase + winner
  "player":    { ... },        // THE observed player (spectator's target)
  "allplayers": { ... },       // ALL players, keyed by steamid
  "bomb":      { ... },        // bomb state
  "phase_countdowns": { ... }, // round timer
  "grenades":  { ... },        // live grenade projectiles (optional)
  "auth":      { "token": "..." }
}
```

## `provider`

```jsonc
{
  "name": "Counter-Strike: Global Offensive",
  "appid": 730,
  "version": 14170,
  "steamid": "76561190000000001",   // anonymized example steamid
  "timestamp": 1784141151        // unix seconds
}
```

## `map` — the most important block for a tournament HUD

```jsonc
{
  "mode": "competitive",
  "name": "de_dust2",              // GSI map name, lowercase de_ prefix
  "phase": "live",                 // live | freezetime | gameover | warmup | halftime
  "round": 1,                      // 0-based round number
  "num_matches_to_win_series": 2,  // BO3 → 2 (best of)
  "team_ct": {
    "score": 1,                    // rounds won THIS map
    "name": "Fnatic",              // team NAME (identity, survives halftime)
    "consecutive_round_losses": 0,
    "timeouts_remaining": 3,
    "matches_won_this_series": 0   // maps won in the BO series
  },
  "team_t": {
    "score": 0,
    "name": "BRUTE",
    "consecutive_round_losses": 2,
    "timeouts_remaining": 3,
    "matches_won_this_series": 0
  },
  "round_wins": {
    "1": "ct_win_elimination"      // key = round number, value = how it was won
    // ct_win_elimination | ct_win_time | ct_win_bomb | t_win_elimination | t_win_bomb ...
  }
}
```

Key facts:
- `team_ct.name` / `team_t.name` are the **team identities**. Use these for anything persistent.
- `team_ct.score` / `team_t.score` are the **current map score** (rounds won).
- `matches_won_this_series` is the BO series map count. Combine with `num_matches_to_win_series` to know the series is over.
- `map.name` is `de_`-prefixed lowercase (`de_dust2`). Your config map pool likely uses uppercase short names (`DUST2`) — convert when matching.
- `map.phase === 'gameover'` → show "GG" instead of a countdown (the countdown keeps ticking past zero otherwise).

## `round`

```jsonc
{ "phase": "live" }   // live | over | freezetime
```

When the round ends, `round.phase` becomes `"over"` and a `round.win_team` field appears with `"CT"` or `"T"`. That's your round-winner signal.

## `player` — the observed player (spectator target)

The same shape as one entry of `allplayers`, plus `spectarget`. Use it to render the "currently observed" bar. Its `observer_slot` identifies which player the broadcaster is watching.

```jsonc
{
  "steamid": "76561190000000002",
  "name": "cairne",
  "observer_slot": 4,
  "team": "CT",                    // "CT" | "T" (a SIDE, not identity)
  "activity": "playing",           // playing | textinput | menu
  "match_stats": {
    "kills": 0, "assists": 0, "deaths": 0, "mvps": 0, "score": 0
  },
  "state": {
    "health": 100, "armor": 100, "helmet": true,
    "flashed": 0, "smoked": 0, "burning": 0,
    "money": 100,
    "round_kills": 0, "round_killhs": 0, "round_totaldmg": 0,
    "equip_value": 4400,
    "defusekit": true              // only present when true
  },
  "weapons": {
    "weapon_0": { "name": "weapon_knife_gut", "paintkit": "...", "type": "Knife", "state": "holstered" },
    "weapon_1": { "name": "weapon_glock", "type": "Pistol", "ammo_clip": 20, "ammo_clip_max": 20, "ammo_reserve": 3, "state": "holstered" },
    "weapon_2": { "name": "weapon_m4a1_silencer", "type": "Rifle", "ammo_clip": 20, "ammo_clip_max": 20, "ammo_reserve": 3, "state": "active" }
  },
  "spectarget": "76561190000000002",
  "position": "267.67, 1348.59, 0.32",   // "x, y, z" STRING
  "forward": "-1.00, 0.08, -0.02"         // "x, y, z" STRING (view direction)
}
```

Notes:
- `state.health === 0` means dead.
- `weapons[].state` is `"holstered"` or `"active"` — the active one is what they're holding.
- Weapon `type` is `"Knife" | "Pistol" | "Rifle" | "Grenade" | "C4" | "SMG" | ...`.
- Grenades in the inventory appear as weapons too: `weapon_flashbang`, `weapon_smokegrenade`, `weapon_hegrenade`, `weapon_molotov`, `weapon_incgrenade`, `weapon_decoy`.
- `position` and `forward` are comma-separated strings — `split(',')` then `parseFloat` each.

## `allplayers`

An object keyed by steamid, each value the same shape as `player` (minus `spectarget`). This is what you iterate to render the scoreboard and player cards.

```jsonc
{
  "76561190000000003": { "name": "ZEDKO", "observer_slot": 6, "team": "T", "match_stats": {...}, "state": {...}, "weapons": {...} },
  "76561190000000004": { "name": "jambo", "observer_slot": 0, "team": "CT", ... }
}
```

Critical — how to split teams:
- `team` field: `"CT"` vs `"T"` is the authoritative side. **Use this.**
- `observer_slot` 0–4 = CT, 5–9 = T in standard 5v5, but **coaches break this**: they appear at slot 5 and slot 10+ with names like `"Coach|Independent"`, empty `weapons`, and `health: 0`.
- Filter coaches by name prefix (`"Coach"`), by `observer_slot >= 10`, or by empty weapons. In the real sample, a coach sits at slot 5 (team CT) AND slot 10 (team T), so slot alone is unreliable.
- Sort each team's players for display — by `observer_slot` (default) or by kills (some broadcasts prefer K/D ordering).

## `bomb`

```jsonc
{
  "state": "carried",              // carried | planting | planted | defusing | defused
  "position": "-555.18, 1463.50, -72.47",
  "player": "76561190000000005",   // carrier / planter / defuser steamid
  "countdown": "38.4"              // present when planted/defusing, seconds remaining (STRING)
}
```

State machine: `carried` → `planting` → `planted` → (`defusing` → `defused`) or `exploded`.
- `planted`: plant timer is ~40s in competitive. `bomb.countdown` counts down from 40.
- `defusing`: `bomb.countdown` counts down from the defuse time (5s with kit, 10s without — check `player.state.defusekit`).
- `bomb.player` is the relevant steamid at each phase (carrier while carried, planter while planting, defuser while defusing).

## `phase_countdowns`

```jsonc
{
  "phase": "live",          // live | freezetime | over | paused | bomb | defuse
  "phase_ends_in": "66.0"   // SECONDS as a STRING, fractional
}
```

`phase_ends_in` is a string — `parseFloat` it. For a clock display: `Math.ceil(secs / 60) + ':' + pad(secs % 60)`. When `phase === 'paused'` the timer is frozen.

## `grenades` (optional, only with `"allgrenades": "1"`)

```jsonc
{
  "76561198...": {
    "owner": "76561198...",       // thrower steamid
    "position": "x, y, z",
    "velocity": "x, y, z",
    "lifetime": "2.5",
    "type": "smoke",             // smoke | flashbang | inferno | molotov | frag | decoy
    "effecttime": "18.0",        // smoke duration / fire duration
    "flames": { "0": "x, y, z" } // inferno/molotov flame segments
  }
}
```

Used for radar grenade rendering. `type` here is the *short* name, not `weapon_`-prefixed.
