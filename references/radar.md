# CS2 Radar / Minimap

The radar plots every player and grenade onto a map image. The data is trivial to read (`allplayers[].position`, `grenades{}`); the hard part is the **coordinate mapping** between in-game world units and the radar image. That mapping comes from per-map `.meta.json5` files (the ones in `assets/maps/`, sourced from boltobserv).

## Metadata format (`.meta.json5`)

JSON5 — comments allowed. Every map has one; the shared `meta.json5` is the fallback template.

```json5
{
  "version": { "radar": 4, "format": 4 },
  // in-game units per pixel of the 1024px radar image
  "resolution": 4.40,
  // how far the map origin (0,0) sits from the radar image's bottom-left corner
  "offset": { "x": 2470, "y": 1255 },
  // z-level splits for multi-floor maps (Nuke); empty [] for flat maps
  "splits": [
    {
      "bounds": { "top": 11680, "bottom": 0 },
      "offset": { "x": 0.2, "y": -42.6 },   // percentage shift applied to players in this band
      "zRange": { "min": 11550, "max": 11680 }
    }
  ],
  "advisoryPosition": { "x": 68, "y": 84 },
  "zRange": { "min": 11680, "max": 11920 }
}
```

- `resolution` + `offset` are the core transform for flat maps.
- `splits` exist because maps like **Nuke** have stacked floors: without them, a player on the upper floor and one on the lower floor at the same (x,y) would overlap. Each split adds a percentage `offset` to players whose `z` falls in `bounds`.

## Coordinate conversion (the key formula)

GSI gives `position` as a comma-separated `"x, y, z"` string. Convert to a percentage of the radar image (0–100, y is bottom-up):

```js
function posToPerc(wx, wy, wz) {
  var res = radarMeta.resolution || 4.4;
  var off = radarMeta.offset || { x: 0, y: 0 };
  var px = (wx + off.x) / res / 1024 * 100;
  var py = (wy + off.y) / res / 1024 * 100;
  // apply split if the player is inside a z-band
  for (var i = 0; i < (radarMeta.splits || []).length; i++) {
    var s = radarMeta.splits[i];
    if (wz > s.bounds.bottom && wz < s.bounds.top) {
      px += s.offset.x || 0;
      py += s.offset.y || 0;
      break;
    }
  }
  return { x: px, y: py };
}
```

The `1024` is the source radar image width (the meta files describe a 1024px radar); `/ 1024 * 100` normalizes to a percentage so you can render at any CSS size.

## Facing angle from `forward`

`forward` is `"x, y, z"`. Derive a rotation angle for the player dot (approximation — fine for a minimap):

```js
function calcAngle(forward) {
  if (!forward || forward.length < 2) return 0;
  var fx = parseFloat(forward[0]) || 0;
  var fy = parseFloat(forward[1]) || 0;
  return fx > 0 ? 90 + fy * -90 : 270 + fy * 90;
}
```

## Position smoothing

GSI arrives in bursts; raw positions jitter. Keep a small ring buffer per slot and average the last few frames:

```js
var RADAR_SMOOTH = 5;
// buf[slot] is an array of {x, y, a}; unshift the newest, truncate to RADAR_SMOOTH
buf.unshift({ x: px, y: py, a: unwrapAngle(slot, a) });
if (buf.length > RADAR_SMOOTH) buf.length = RADAR_SMOOTH;
// average buf for the rendered dot
```

**Angle wrap-around**: when a player's facing crosses the 0°/360° boundary, averaging raw angles snaps back to the middle. Unwrap before appending:

```js
function unwrapAngle(idx, newA) {
  var buf = radarPosBuf[idx];
  if (buf.length === 0) return newA;
  var oldA = buf[0].a;
  if (newA > 270 && oldA < 90) { for (var j = 0; j < buf.length; j++) buf[j].a += 360; }
  if (newA < 90 && oldA > 270) { for (var j = 0; j < buf.length; j++) buf[j].a -= 360; }
  return newA;
}
```

**GSI stalls**: if no GSI arrives for >500ms, clear the buffers — otherwise stale positions leave a trail.

## Dead players freeze + show an X

When a player dies, freeze their dot at the death position and swap the shape for an X (a masked `dead` icon). Skip further position updates while dead:

```js
var hp = raw.state ? raw.state.health : 100;
var prev = radarPosRaw[slot];
if (prev && prev.hp <= 0 && hp <= 0) { prev.observed = false; continue; }  // stay frozen
// on first death: radarPosBuf[slot] = [{x, y, a}] (a single frozen frame)
```

CSS: the dead dot loses the teardrop shape and uses an X mask (`mask-image: url(/icons/radar-dead.svg)`), colored by team.

## Bomb carrier

A player carrying the C4 gets an orange dot. Scan their `weapons` for `weapon_c4`:

```js
var hasBomb = false;
for (var k in raw.weapons) {
  if (raw.weapons[k] && raw.weapons[k].name === 'weapon_c4') { hasBomb = true; break; }
}
// CSS: .rdot.bomb { background:#FF8200 }
```

## Observed player

`gsi.player.observer_slot` tells you who the broadcaster is watching — give that dot a white outline (`outline: 2px solid #fff`).

## Auto-zoom

When the surviving players cluster (e.g. a site execute), zoom the radar in on them so the action is legible. Compute the bounding box of alive players and scale when it's small:

```js
var bounds = { x: { min: 100, max: 0 }, y: { min: 100, max: 0 } };
// ...collect alive players into bounds...
var range = Math.max(bounds.x.max - bounds.x.min, bounds.y.max - bounds.y.min);
var threshold = map === 'de_nuke' ? 18 : 25;   // Nuke has tighter floors
var t = Math.max(0, 1 - range / threshold);
var scale = 1 + 0.75 * Math.pow(t, 1.5);       // max ~1.75x
// center on the midpoint, then transform: scale + translate so the box stays centered
radarInner.style.transform = 'scale(s) translate(tx%, ty%)';
```

Run this on a throttled interval (every ~50ms), not every frame. Skip it when fewer than 2 players are alive.

## Grenades on the radar

`gsi.grenades` is keyed by id; each has `type` (`smoke|flashbang|inferno|molotov|frag|decoy`), `position`, `lifetime`, `effecttime`, and `owner`. Two phases:

- **Flying** (`effecttime == 0`): a small icon moving along its path.
- **Popped** (`effecttime > 0`): a stationary effect.

Per-type rendering:
- **smoke**: a circle whose fill depletes as the smoke expires. A `conic-gradient` gives a radial "remaining time" wipe: `conic-gradient(rgba(255,255,255,.85) X%, transparent X%)`, where `X` shrinks from 100% → 0% over the smoke's ~20s lifetime. Near the end, animate a shrink-out.
- **inferno / molotov**: `g.flames` is an object of flame-segment `"x,y,z"` strings — render each as a small fire dot at its own converted position.
- **flashbang / frag**: a small white/circle marker.

Resolve the thrower's team from `g.owner` (a steamid) by looking it up in `allplayers`, and cache it (`radarNadeTeam[gid]`) so it survives the owner id changing.

Clean up: each render, mark grenades still present in `activeFly`/`activePop`, then remove any element not re-marked.

## Loading metadata at runtime

When the map changes, fetch that map's `.meta.json5`, strip the JSON5 comments, and parse:

```js
function setupRadar() {
  var mc = state.gsi.map.name;          // 'de_dust2'
  if (!mc || radarMetaFile === mc) return;
  radarMetaFile = mc;
  fetch('/maps/' + mc + '.meta.json5')
    .then(function(r) { return r.text(); })
    .then(function(t) {
      // JSON5 → JSON: strip // and /* */ comments
      t = t.replace(/\/\/[^\n]*/g, '').replace(/\/\*[\s\S]*?\*\//g, '');
      radarMeta = JSON.parse(t);
      document.getElementById('radar-img').src = '/maps/' + mc + '.png';
      // reset position buffers and start the animation loop
    });
}
```

There's no JSON5 parser in vanilla JS — the regex strip is enough because these files only use `//` and `/* */` comments and no trailing commas.

## DOM + CSS shape

Each of the 10 slots is a teardrop-shaped dot (`border-radius: 100% 1px 100% 100%`) positioned absolutely at `left`/`bottom` (percentage, bottom-up), plus a slot-number label. Rotate the teardrop to point along the facing angle:

```css
.rdot {
  position: absolute; width: 14px; height: 14px;
  left: -100px; bottom: -100px;          /* offscreen default */
  transform: translate(-50%, 50%);
  transform-origin: 0 100%;
  border-radius: 100% 1px 100% 100%;
}
.rdot.CT { background: var(--ct); }
.rdot.T  { background: var(--t); }
```

The dot's `transform` is `rotate(<angle-45deg>) translate(-50%,50%)`; dead players drop the rotation and use an X mask. Start dots at `left:-100px` so unused slots never flash at the origin.

## Animation loop

Run the radar render on a `requestAnimationFrame` loop that (a) re-renders grenades and (b) averages each slot's buffer and writes `left`/`bottom`/`transform`/`class`. Keep the buffer-feed (`feedRadarBuffer`) on the GSI event and the smooth render on the rAF loop — separate them so the averaging stays smooth between GSI ticks.
