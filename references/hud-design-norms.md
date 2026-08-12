# CS2 HUD Design Norms

These are the conventions that make a HUD read correctly at a glance. They are *norms*, not a template — apply them to whatever custom layout the user wants. The goal is a HUD that looks like a real broadcast overlay, not a generic web page.

## Resolution & safe zones

- Target **1920×1080**, hard-coded (`meta viewport width=1920, height=1080`), `html,body { width:1920px; height:1080px; overflow:hidden }`.
- Keep a **15–30px safe zone** from the screen edge — overscan and capture borders clip otherwise.
- Everything is `position: fixed` (or absolute within a fixed container), so coordinates are pixel-stable for OBS capture.

## The standard element placement (customize from here, not against it)

| Element | Where | Why |
|---------|-------|-----|
| Scoreboard (score + timer + team names) | top-center | first thing the eye finds |
| Player cards | bottom, split left/right by team | reads as two columns |
| Radar / minimap | top-left corner | least-important corner |
| Observed-player bar | bottom-center | complements the player cards |
| Round-winner / bomb cards | flanks of the scoreboard | transient events |

Left and right sides are **mirrored** (`flex-direction: row-reverse` or explicit left/right), not two separately-coded layouts.

## Team colors — do not invent new ones

- **CT = blue, T = orange.** This is a universal CS convention; viewers already know it. Common values: CT `#2972F0`, T `#FF4E00`.
- Use them consistently: name text, HP bars, score numbers, radar dots, round-winner accents.
- **Dead** = reduced opacity (≈0.3–0.45) on the whole card; hide or grey the HP bar.
- **Bomb / danger** = red/orange alert color, separate from team colors.
- **Observed player** = a white/neutral outline or highlight (don't reuse a team color).

## Typography

- **Condensed, bold, UPPERCASE**, with tight tracking. This is the single biggest "looks like a HUD" signal.
- **Tabular figures** for anything numeric that changes width (scores, money, timers) so digits don't jitter: `font-variant-numeric: tabular-nums` or a monospace-aligned font.
- Scale hierarchy: score numbers are the largest (~42–60px), player names medium (~20–24px), money/K-D smaller (~16px), labels smallest (~11–13px, dimmed).
- A condensed bold sans works — declare it via `@font-face` and always leave a styled fallback in the same class (condensed sans → condensed sans).

## Player card anatomy

Each card should surface, in priority order:

1. **Name** (top)
2. **HP** (prominent — a bar + number)
3. **Money** (top row with name)
4. **K/D** (kills - deaths)
5. **Weapon** (icon + ammo)
6. **Grenades** (small icons), **armor/helmet**, **C4/defuse-kit** indicators

The HP bar is usually a thin strip along the bottom edge of the card, colored by team. Weapon icon sits inside or beside it. Armor shows as a small icon + number.

## State handling (design these before coding)

- **Alive vs dead** — dead is dimmed + no HP bar; this is the primary visual signal during a round.
- **Observed player** — the broadcaster's target gets a distinct outline/glow.
- **Bomb state machine** — `carried → planting → planted → defusing → defused` needs a distinct visual per state (planted = blinking timer + red C4, defusing = blue progress, round-winner = flanking card). Plant timer ≈40s, defuse ≈5s with kit / 10s without.
- **Damage** — a red flash on the HP bar that fades, driven by a CSS transition/keyframe.
- **`map.phase === 'gameover'`** — show "GG"/"OVER", not a ticking countdown.

## Motion

- **One orchestrated entrance** (cards stagger-slide in) lands better than scattered effects. Use the Web Animations API (`el.animate(...)`) with `fill:'both'` and a `_played` guard flag so a re-render doesn't replay it.
- Keep durations modest (300–900ms), stagger 60–300ms between cards.
- Any animation ships inside a `prefers-reduced-motion: no-preference` guard.
- OBS/CEF has **no `writing-mode` support** — rotate vertical text with `transform: rotate(90deg)`.

## Technical constraints (non-negotiable)

- `background: transparent` on `html, body` — the overlay must be see-through for capture.
- No framework, no build step. Vanilla HTML/CSS/JS, IIFE client scripts.
- Render on every `gsi` event, but diff before touching the DOM (`if (el._last !== html)`) and throttle heavy work with `requestAnimationFrame`.
- Server pushes via Socket.IO; clients never poll.

## Customization checklist

Before generating a layout, ask (or decide) these, then apply the norms above:

1. Which elements to show? (scoreboard, cards, radar, observed bar, bomb, round winner)
2. Which team color mapping / palette?
3. Condensed font — which one, and who supplies it?
4. How dense is the information? (minimal cards vs full stat cards)
5. What's the "signature" — the one element that makes this HUD distinct (a custom radar style, a hero scoreboard, a unique observed bar)?

The GSI field reference (`references/gsi-structure.md`) tells you *what data exists*; these norms tell you *how to present it well*.
