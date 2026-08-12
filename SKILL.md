---
name: cs2-hud
description: Build a working Counter-Strike 2 (CS2/CSGO) tournament HUD or stream overlay from scratch — a Node.js Express + Socket.IO server that ingests GSI (Game State Integration) JSON and pushes it to browser overlays. Use when the user wants to "make a CS2 HUD", "build a CS2 overlay", "create a CSGO HUD", "HUD for a tournament", "esports overlay", "GSI integration", "CS2 scoreboard overlay", "player card overlay", or "map veto / ban-pick tool". Covers the GSI JSON schema in depth, the server/client architecture, HUD design norms (layout, team colors, typography, state handling, motion) for a customized overlay, and the side-vs-team, observer_slot, weapon naming, and halftime-swap pitfalls that break naive implementations.
---

# CS2 HUD Overlay Builder

Build a real-time CS2 tournament HUD. The whole thing is ~100 lines of server + a vanilla HTML/CSS/JS overlay. No framework, no build step.

## The core: how CS2 talks to you

CS2 pushes JSON to an HTTP endpoint via **GSI (Game State Integration)**. You don't poll the game — the game POSTs to you on every tick/state change.

```
CS2 game  ──HTTP POST (JSON)──▶  your server  ──Socket.IO──▶  browser overlays
```

1. Player drops a `gamestate_integration_<name>.cfg` file into `CS2/cfg/`. It points at `http://localhost:<port>/` with an auth token.
2. CS2 POSTs GSI JSON to `/` on every relevant update.
3. Your server validates the token, stores the latest payload, and re-broadcasts it to all connected browsers over Socket.IO.
4. Overlays (plain HTML/CSS/JS) render in real time — one page per screen (scoreboard, player cards, radar, live, control panel).

**The GSI JSON structure is the single most important thing to get right.** Read `references/gsi-structure.md` before writing any rendering code — it has the full field reference with the real sample payload.

## Design first, then code

This skill guides you toward a **custom** HUD, not a copy of a fixed template. Before writing the overlay, read `references/hud-design-norms.md` — it has the conventions (layout placement, team colors, typography, state handling, motion) that make a HUD read like a real broadcast. Then decide the layout the user actually wants. The GSI reference tells you what data exists; the design norms tell you how to present it well.

## Build order (fastest path to a working HUD)

1. **GSI config file** (`gamestate_integration_<name>.cfg`)
2. **Server** (`server.js`) — Express + Socket.IO, ~100 lines
3. **One overlay** — start with the scoreboard, then add player cards/radar
4. **Control panel** — optional, to inject tournament config (team names, series score, map pool)

### Step 1 — GSI config

```cfg
"Console Config Version"
{
    "uri" "http://localhost:32121/"
    "timeout" "5.0"
    "buffer" "0.1"
    "throttle" "0.1"
    "heartbeat" "10.0"
    "auth"
    {
        "token" "YOUR_TOKEN"
    }
    "data"
    {
        "provider"             "1"
        "map"                  "1"
        "round"                "1"
        "player_id"            "1"
        "player_state"         "1"
        "player_weapons"       "1"
        "player_match_stats"   "1"
        "player_position"      "1"
        "allplayers_id"        "1"
        "allplayers_state"     "1"
        "allplayers_match_stats" "1"
        "allplayers_weapons"   "1"
        "allplayers_position"  "1"
        "phase_countdowns"     "1"
        "allgrenades"          "1"
    }
}
```

### Step 2 — Server (the whole thing)

```js
const express = require('express');
const http = require('http');
const { Server } = require('socket.io');

const app = express();
const server = http.createServer(app);
const io = new Server(server, { cors: { origin: '*' } });

app.use(express.json({ limit: '128kb' }));
app.use(express.static('public'));   // serve overlay HTML/CSS/JS

let config = { /* tournament config: teamNameOverrides, seriesWins, maps, boType... */ };
let latestGsi = null;
let cachedScoreboard = null;  // last valid allplayers snapshot (GSI stops between maps)

function handleGsi(req, res) {
  const data = req.body;
  if (data.auth && data.auth.token !== 'YOUR_TOKEN') return res.sendStatus(403);
  latestGsi = data;
  if (data.allplayers && Object.keys(data.allplayers).length > 0) {
    cachedScoreboard = JSON.parse(JSON.stringify(data));   // deep copy for break periods
  }
  io.emit('gsi', data);
  res.sendStatus(200);
}
app.post('/gsi', handleGsi);
app.post('/', handleGsi);
app.post('/heartbeat', (_req, res) => res.sendStatus(200));  // health check, no token

io.on('connection', (socket) => {
  socket.emit('config', config);
  // Only the scoreboard needs cached data; live pages must not receive stale GSI
  if (cachedScoreboard && (socket.handshake.headers.referer || '').includes('scoreboard')) {
    socket.emit('gsi', cachedScoreboard);
  }
});

server.listen(32121);
```

### Step 3 — Overlay skeleton

```html
<!DOCTYPE html>
<html><head>
<meta name="viewport" content="width=1920, height=1080">
<style> html,body{width:1920px;height:1080px;overflow:hidden;background:transparent} </style>
</head><body>
<script src="/socket.io/socket.io.js"></script>
<script>
var socket = io();
socket.on('gsi', function(data) { render(data); });
socket.on('config', function(cfg) { /* apply overrides */ });
function render(gsi) { /* read gsi.allplayers, gsi.map, ... and update DOM */ }
</script>
</body></html>
```

## Non-obvious conventions (these are where naive HUDs break)

These are the hard-won rules from a real production build — read `references/gotchas.md` for the full list with rationale.

1. **Side ≠ team.** `player.team` is `"CT"` or `"T"` — a *side*, not an identity. Team *names* live at `map.team_ct.name` / `map.team_t.name`. At halftime the sides swap but the names stay. Anything that must persist across halves (series wins, team name overrides) must be keyed by **team name**, never by CT/T or by side.
2. **`observer_slot` is for ordering, not identity.** Standard 5v5: 0–4 = CT, 5–9 = T. But coaches land at slot 5 and 10+ with names like `"Coach|..."`, empty weapons, and health 0. Always use `team` for side, `observer_slot` for sort order, and filter out coaches.
3. **`observer_slot` can be null/missing** in partial payloads — guard every read with `!= null` and fall back to `team`.
4. **Weapon names have a `weapon_` prefix** — strip it before looking up SVG files (`weapon_m4a1_silencer` → `m4a1_silencer.svg`). C4 is `weapon_c4`; a defuse kit is `state.defusekit: true`, not a weapon.
5. **`phase_ends_in` is a string**, not a number — `parseFloat` it.
6. **GSI stops entirely between maps.** Cache the last valid `allplayers` snapshot server-side and push it on reconnect so the scoreboard isn't blank during the break.
7. **OBS overlays**: `background: transparent`, fixed 1920×1080, and **`writing-mode` is not supported by OBS/CEF** — use `transform: rotate(90deg)` for vertical text.

## Reference assets (optional, not a required structure)

Reference assets ship in `assets/` — use them as-is or swap in the user's own. They're here so you don't have to invent icons from scratch, but they do not dictate the layout.

| Folder | Contents | Serve as |
|--------|----------|----------|
| `assets/weapons/` | 104 weapon SVGs | `/weapons/` |
| `assets/icons/`   | Game-UI icons (health, armor, bomb, defuse, aim, dead, pause) | `/icons/` |
| `assets/maps/`    | Radar PNGs (`de_*.png`) + `*.meta.json5` metadata (resolution/offset/z-splits) | `/maps/` |
| `assets/images/`  | Full map thumbnails with hash suffixes (`de_dust2-d6d65eb9.png`) for scoreboard map bars | `/images/` |

Fonts are **not** bundled — supply your own and declare it with `@font-face` in `public/fonts/`.

Mount with `express.static`:

```js
app.use(express.static('public'));
app.use('/images', express.static('assets/images'));   // map thumbnails live outside public/
```

Naming rules (already in the code comments, restated because they bite):
- Weapon SVGs are keyed **without** the `weapon_` prefix: `weapon_m4a1_silencer` → `weapons/m4a1_silencer.svg`, `weapon_c4` → `weapons/c4.svg`.
- `assets/images/*.png` filenames carry hash suffixes (`de_dust2-d6d65eb9.png`). Reference them via a hardcoded lookup (`{ DUST2: 'de_dust2-d6d65eb9.png' }`), not by constructing the name from the map.
- `assets/maps/*.meta.json5` is JSON5 (comments allowed) — defines radar `resolution`, `offset`, and `splits` (z-levels for multi-floor maps like Nuke). Load it at runtime to map in-game coordinates onto the radar image.

## Reference architecture (one that works, customize freely)

```
project/
├── server.js                 # Express + Socket.IO (above)
├── public/
│   ├── index.html            # main overlay
│   ├── scoreboard.html       # break/stat board (uses cached GSI)
│   ├── live.html             # alt overlay
│   ├── control.html          # tournament config panel
│   ├── js/hud.js             # IIFE renderer, one per page
│   ├── css/hud.css
│   ├── weapons/*.svg         # from assets/weapons
│   ├── icons/*.svg           # from assets/icons
│   └── fonts/                # user-supplied
├── images/                   # from assets/images (map thumbnails)
└── gsi.txt                   # sample payload for testing without CS2
```

This is *a* layout that works, not *the* layout. Rearrange pages, merge overlays, or add new ones — just keep each page a self-contained HTML + one IIFE JS file.

Client JS uses the IIFE pattern (`(function(){ 'use strict'; ... })()`), no ES modules. Config is mutable server state (lost on restart) — the control panel POSTs `/api/config` and the server broadcasts it via `config` event.

## Testing without CS2

Replay a captured payload to verify rendering:

```bash
curl -X POST http://localhost:32121/ -H "Content-Type: application/json" \
  --data-binary @gsi.txt
```

Keep a full `gsi.txt` sample (it's the ground truth for every field). The one used for this skill is 666 lines and exercises CT, T, a coach, C4 carrier, defuse kit, and multiple weapons per player.

To capture your own one-frame snapshot, use the bundled capture tool (`scripts/gsi-debug.py`). It listens on port **32121** by default, waits for a single frame that includes `allplayers`, writes the full JSON to a txt, and exits — perfect for generating a `gsi.txt` to replay against your server. **Only one process can bind 32121**, so stop the HUD server first (or pass a different port and point a throwaway `gamestate_integration_*.cfg` at it):

```bash
python scripts/gsi-debug.py                # listens 32121, writes gsi_snapshot.txt
python scripts/gsi-debug.py 32123 out.txt  # custom port + output file
```

## References

- `references/gsi-structure.md` — **complete field-by-field GSI schema** with the real sample values. Read first.
- `references/hud-design-norms.md` — the HUD design conventions (layout, team colors, typography, state handling, motion) that make an overlay read like a real broadcast.
- `references/radar.md` — the full minimap implementation: coordinate mapping from `.meta.json5`, splits for multi-floor maps, smoothing, dead/bomb/observed states, auto-zoom, and grenade rendering.
- `references/gotchas.md` — the full pitfall list and the side-vs-team / halftime logic with code.
