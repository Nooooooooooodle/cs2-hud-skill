# CS2 HUD — Gotchas & Hard-Won Rules

These are the failures that actually happened building a production tournament HUD. Each one cost a bug report to discover.

## 1. Side vs team is the #1 mistake

`player.team` is `"CT"`/`"T"` — a **side**, tied to the physical spawn side. At halftime the sides swap: the team that was CT becomes T and vice versa. The team *identity* is `map.team_ct.name` / `map.team_t.name`, which follows the team, not the side.

**Consequence**: anything that must survive halftime (BO series wins, team name overrides, per-team config) must be keyed by **team name**, never by `team`/side/`observer_slot`.

Wrong (series score follows side):
```js
// stores "leftWins" and "rightWins" — after halftime the wins stay on the wrong side
```

Right (series score follows team name):
```js
// config.seriesTeamWins = { "Fnatic": 1, "BRUTE": 0 }
function resolveTeamName(player, map, teamNameOverrides) {
  if (teamNameOverrides[player.steamid]) return teamNameOverrides[player.steamid];
  return player.team === 'CT' ? (map.team_ct && map.team_ct.name) : (map.team_t && map.team_t.name);
}
// To display: resolve which team is currently on the left/right side, look up that team's wins.
```

## 2. observer_slot is unreliable for team assignment

Standard 5v5 maps slots 0–4 to CT and 5–9 to T. But:
- **Coaches** appear at slot 5 and slot 10+ with `name` prefixed `"Coach|..."`, empty `weapons: {}`, and `state.health: 0`.
- A coach can even show `team: "CT"` at slot 5, next to real T players at slots 6–9. Slot-based splitting will misplace them.
- `observer_slot` can be `null`/`undefined` in partial payloads.

Rules:
1. Use `team` (`"CT"`/`"T"`) as the authoritative side.
2. Use `observer_slot` only for sort order within a side.
3. Filter coaches: skip `name.startsWith('Coach')` or `observer_slot >= 10`, or empty weapons.
4. Guard every `observer_slot` read:
```js
var isCt = raw.observer_slot != null
  ? (raw.observer_slot >= 0 && raw.observer_slot <= 4)
  : (raw.team === 'CT');
```

## 3. Cached data must not leak to live overlays

GSI stops entirely between maps (and during breaks). If you cache the last `allplayers` snapshot to keep the scoreboard alive, only send it to the scoreboard client — a live HUD or radar receiving stale positions renders garbage.

Distinguish clients by `socket.handshake.headers.referer`:
```js
io.on('connection', (socket) => {
  const referer = socket.handshake.headers.referer || '';
  socket.emit('config', config);
  if (cachedScoreboard && referer.includes('scoreboard')) {
    socket.emit('gsi', cachedScoreboard);
  }
});
```

Cache only snapshots that actually have players:
```js
if (data.allplayers && Object.keys(data.allplayers).length > 0) {
  cachedScoreboard = JSON.parse(JSON.stringify(data));
}
```

## 4. Weapon names: strip `weapon_`

Inventory weapon names are `weapon_m4a1_silencer`, `weapon_ak47`, `weapon_c4`, etc. Icon files are named without the prefix (`m4a1_silencer.svg`). Lookup:

```js
function weaponIcon(name) {
  return WEAPONS[name.replace('weapon_', '').toLowerCase()];
}
```

C4 = `weapon_c4`. Defuse kit is **not a weapon** — it's `state.defusekit === true`. `state.helmet` and `state.armor` are separate booleans/numbers too.

Grenades appear in two places:
- Inventory: `weapons` object with `weapon_flashbang`, `weapon_smokegrenade`, `weapon_hegrenade`, `weapon_molotov`, `weapon_incgrenade`, `weapon_decoy`.
- Live (thrown): the top-level `grenades` object, keyed by id, with short `type` (`"smoke"`, `"flashbang"`, `"inferno"`, `"frag"`).

## 5. Everything numeric that's a string

- `phase_countdowns.phase_ends_in` → **string** `"66.0"`. `parseFloat` it.
- `bomb.countdown` → string too.
- `position` / `forward` → `"x, y, z"` comma strings. `split(',')` + `parseFloat`.

## 6. gameover handling

When `map.phase === 'gameover'`, the round timer (`phase_ends_in`) keeps counting into the negatives or freezes awkwardly. Show a literal `GG` (or `OVER`) instead of a countdown:

```js
if (map.phase === 'gameover') { time = 'GG'; }
else if (phase_countdowns && phase !== 'paused') { /* normal countdown */ }
```

## 7. Map name normalization

GSI `map.name` is `de_dust2` (lowercase, `de_` prefix). Config map pools and `currentMap` typically use `DUST2` (uppercase, no prefix). Normalize before comparing:

```js
var gsiMap = 'de_dust2';
var currentMap = config.currentMap || gsiMap.replace('de_', '').toUpperCase(); // 'DUST2'
```

## 8. OBS / CEF quirks

Overlays are captured by OBS (Chromium Embedded Framework). Things that break:
- `writing-mode: vertical-lr` / `sideways-lr` **is not supported** — vertical text renders horizontal or not at all. Use `transform: rotate(90deg)` (or `-90deg`) on a `position:absolute` element.
- Background must be `background: transparent` on `html, body` so only your elements show.
- `position: fixed` and a hard 1920×1080 viewport (`meta viewport width=1920, height=1080`) give predictable absolute layout.
- Entrance animations: use the Web Animations API (`element.animate(...)`) with `fill:'both'`, not CSS `transition` that re-fires on DOM rebuild. Guard against replay with a `_played` flag.

## 9. No framework, IIFE clients

Client JS is a plain IIFE (`(function(){ 'use strict'; ... })()`), no ES modules, no build step. Each page loads `/socket.io/socket.io.js` then its own `/js/<name>.js`. Render on every `gsi` event; guard expensive work with `requestAnimationFrame` and diffing (`if (el._last !== html)`) so the DOM isn't rebuilt needlessly.

## 10. Config is volatile, broadcast it

Tournament config (team names, series wins, map pool, BO type) lives in server memory and is lost on restart. The control panel POSTs partial updates to `/api/config`; the server merges and re-broadcasts the full object via `socket.emit('config', config)`. Clients merge it into local state and re-render. Never poll — let Socket.IO push.

## 11. Series / BO bookkeeping

- `map.num_matches_to_win_series` (e.g. 2 for BO3, 3 for BO5).
- `map.team_ct.matches_won_this_series` / `team_t.matches_won_this_series` track maps won.
- But if you want **operator-entered** series scores (control panel) that follow teams across halves, don't read them from GSI — keep a `seriesTeamWins` config keyed by team name (see gotcha #1).

## 12. Testing without a live game

Keep a full `gsi.txt` sample. Replay it with `curl -X POST --data-binary @gsi.txt` against `/`. It exercises the edge cases (coach, C4 carrier, defuse kit, multiple weapons, multiple grenade types) so you catch the pitfalls above before a real match.
