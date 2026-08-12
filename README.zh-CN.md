# CS2 HUD Skill

> [English](README.md)

一个教 AI agent 从零构建 CS2 赛事 HUD / 直播 overlay 的 skill，涵盖 GSI 数据格式、服务器架构、HUD 设计规范和小地图实现。

## 内容

- `SKILL.md` — 入口：架构、构建顺序、约定
- `references/` — GSI 字段详解、设计规范、小地图实现、踩坑清单
- `assets/` — 武器图标、游戏 UI 图标、雷达图 + 元数据
- `scripts/gsi-debug.py` — 抓一帧 GSI 存 txt，用于离线测试

## 安装

复制到 agent 的 skills 目录，如 Claude Code 的 `~/.claude/skills/cs2-hud/`，之后说「做一个 CS2 HUD」即可自动加载。

## 工作原理

```
CS2 ──HTTP POST (GSI JSON)──▶ 你的服务器 ──Socket.IO──▶ 浏览器 overlay
```

## 致谢

小地图实现来自 [boltobserv](https://github.com/boltgolt/boltobserv)，项目架构深受 [Void HUD](https://github.com/NocYnTwoC/Void-HUD-Manager) 启发。

## 许可

武器/图标/地图素材提取自 CS2，版权归 Valve，仅限本地 HUD 项目使用。
