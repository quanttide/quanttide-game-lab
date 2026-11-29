# 量潮游戏研发实验室

实验材料已迁至归档站：[quanttide-archive-of-game-development/quanttide-game-lab](https://github.com/quanttide/quanttide-archive-of-game-development/tree/main/quanttide-game-lab)（qtgame-war PoC 方案文档、可运行原型与共享库，正文不变）。

本仓从零开始新的游戏实验，当前主线是虚拟玩家智能体：按玩家档案（`PlayerProfile`）玩游戏，逐步落游玩轨迹（JSONL），产出证据步可校验的结构化评判（`Judgment`）。模型接哪家、玩什么游戏都是可换插件；档案、轨迹、评判这三件是地基。

## 安装

```bash
uv sync
```

会创建 `.venv` 并安装 dev 依赖（pytest、ruff）；运行时无第三方依赖。

## 跑测试

```bash
uv run pytest
uv run ruff check .
```

## 跑 demo

```bash
uv run python -m qtgame_lab.demo
```

离线运行（桩 provider，不发任何网络请求）：按示例档案玩 `fixtures/story.json`，轨迹写入 `demo_trace.jsonl`，stdout 尾部打印结论行；可传入参数指定轨迹路径。

## 跑报告

```bash
QTGAME_LAB_PROVIDER=stub uv run python -m qtgame_lab.run_report --game tycoon
```

离线桩跑批（不发网络请求）；`--game love|tycoon|war`，模型配置走环境变量。报告与轨迹落 `data/<game>/report.md` 与 `data/<game>/trace.jsonl`。

## 支持的游戏

| 游戏 | 玩法 | 适配器 | 简化说明入口 |
| --- | --- | --- | --- |
| love（恋爱剧情） | 文字剧情选项 | `qtgame_lab.game.StoryGame` | 无适配简化；规则源 `fixtures/story.json`，出处见 [fixtures/README.md](./fixtures/README.md) |
| tycoon（滁州夜市 · 串串摊） | 7 天定价 / 买线索 / 备货 / 开张经营 | `qtgame_lab.adapters.tycoon.TycoonGame` | 模块 docstring 与运行时常量 `SIMPLIFICATIONS`（报告「适配器简化说明」段原样带出）；规则源 `fixtures/tycoon/game.js` |
| war（战棋） | hex 移动 → 攻击 → 敌方回合 | `qtgame_lab.adapters.war.WarGame` | 同上 `SIMPLIFICATIONS`；规则源 `fixtures/war/*.js` |

## 结构

- `src/qtgame_lab/profile.py`：玩家档案，情感反馈偏好、机制偏好、能力基线三组字段与 JSON 互转。
- `src/qtgame_lab/trace.py`：每步观察/动作/反应的 JSONL 追加写与读回。
- `src/qtgame_lab/judge.py`：`Finding`、`Judgment` 与证据步校验。
- `src/qtgame_lab/agent.py`：OODA 单步循环（observe、orient、act）与 `run`。
- `src/qtgame_lab/game.py`：`Game` 协议与剧本 fixture 驱动的 `StoryGame`。
- `src/qtgame_lab/adapters/`：`TycoonGame`（串串摊）与 `WarGame`（战棋）适配器，在 `Game` 协议下复刻既有规则。
- `src/qtgame_lab/run_report.py`：三游戏报告跑批器，桩或真实模型游玩并落盘报告与轨迹。
- `src/qtgame_lab/providers/`：`ChatProvider` 接口与 OpenAI 兼容实现，配置走环境变量。
- `fixtures/`：剧本 fixture，出处与拷贝日期见 [fixtures/README.md](./fixtures/README.md)。

本轮任务与验收见 [TODO.md](./TODO.md)，可开工的实验方向见 [ROADMAP.md](./ROADMAP.md)。
