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

## 结构

- `src/qtgame_lab/profile.py`：玩家档案，情感反馈偏好、机制偏好、能力基线三组字段与 JSON 互转。
- `src/qtgame_lab/trace.py`：每步观察/动作/反应的 JSONL 追加写与读回。
- `src/qtgame_lab/judge.py`：`Finding`、`Judgment` 与证据步校验。
- `src/qtgame_lab/agent.py`：OODA 单步循环（observe、orient、act）与 `run`。
- `src/qtgame_lab/game.py`：`Game` 协议与剧本 fixture 驱动的 `StoryGame`。
- `src/qtgame_lab/providers/`：`ChatProvider` 接口与 OpenAI 兼容实现，配置走环境变量。
- `fixtures/`：剧本 fixture，出处与拷贝日期见 [fixtures/README.md](./fixtures/README.md)。

本轮任务与验收见 [TODO.md](./TODO.md)，可开工的实验方向见 [ROADMAP.md](./ROADMAP.md)。
