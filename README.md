# CS2 HUD Skill

> [中文](README.zh-CN.md)

A skill that teaches an AI agent to build a CS2 tournament HUD / stream overlay from scratch — covering the GSI data format, server architecture, HUD design norms, and the minimap implementation.

## Contents

- `SKILL.md` — entry point: architecture, build order, conventions
- `references/` — GSI field reference, design norms, minimap implementation, pitfalls
- `assets/` — weapon icons, game-UI icons, radar maps + metadata
- `scripts/gsi-debug.py` — capture one GSI frame to a txt for offline testing

## Install

Copy into your agent's skills directory, e.g. `~/.claude/skills/cs2-hud/` for Claude Code. Then asking to "make a CS2 HUD" loads it automatically.

## How it works

```
CS2 ──HTTP POST (GSI JSON)──▶ your server ──Socket.IO──▶ browser overlays
```

## Credits

Radar/minimap assets from [boltobserv](https://github.com/boltgolt/boltobserv); architecture heavily informed by [Void HUD](https://github.com/NocYnTwoC/Void-HUD-Manager).

## License

Weapon/icon/map assets are extracted from CS2 and belong to Valve — use them only for your own local HUD projects.
