# fixtures

## story.json

- 出处：`quanttide/qtgame-love` 仓库剧本正本，路径 `apps/qtgame-love/public/assets/story/story.json`。
- 拷贝日期：2026-11-29。
- 用途：`qtgame_lab.game.StoryGame` 的世界数据源。节点（`lines` / `prompt` / `choices`）与台词即游戏世界；选项里的 `heart` / `cr` / `need` / `next` 等机制字段只由适配器消费，不进入智能体可见信息。
- 本文件是原剧本的原样拷贝，上游更新后需重新拷贝并更新日期。

## tycoon/game.js

- 出处：`quanttide/domains/quanttide-game` 仓库，路径 `apps/qtgame-tycoon/src/game.js`（滁州夜市 · 串串摊 速玩版，纯 JS）。
- 拷贝日期：2026-11-29。
- 用途：`qtgame_lab.adapters.tycoon.TycoonGame` 的规则源；常量（成本、固定开销、弹性系数、阶段参数、结算公式）从本文件抄写。
- 本文件是原文件的原样拷贝，上游更新后需重新拷贝并更新日期。

## war/hex.js、war/unit.js、war/terrain.js

- 出处：归档站 `quanttide-archive-of-game-development`（仓库名见本仓根 README）的 hex 原型共享库，路径 `quanttide-game-lab/lib/hex.js`、`lib/unit.js`、`lib/terrain.js`（同目录 `lib/README.md` 记载全局命名空间 `Hex` / `UnitLib` / `TerrainLib`）。
- 拷贝日期：2026-11-29。
- 用途：`qtgame_lab.adapters.war.WarGame` 的规则源（六角坐标、BFS 移动范围、地形消耗与地图预设 `defaultMap9x7`）；现行规则文档只读参考 `quanttide/domains/quanttide-game/apps/qtgame-war/src/studio/doc/models/*.md`。
- 本文件是原文件的原样拷贝，上游更新后需重新拷贝并更新日期。
