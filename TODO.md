# TODO

## 本轮：串串摊与战棋适配器、三游戏报告跑批器

任务：

- [x] 拷贝 `fixtures/tycoon/game.js` 与 `fixtures/war/{hex,unit,terrain}.js`，`fixtures/README.md` 注明出处与拷贝日期。
- [x] 实现 `adapters.TycoonGame`（7 天定价 / 买线索 / 备货 / 开张）与 `adapters.WarGame`（hex 移动 / 攻击 / 敌方回合 / 胜负），observe 按可见性收口，简化逐条进 `SIMPLIFICATIONS`。
- [x] 实现 `run_report`：`--game love|tycoon|war`，桩或真实模型跑批，落 `data/<game>/report.md` 与 `trace.jsonl`。
- [x] 补三组测试：适配器可见性与合法/非法动作、终局判定与桩下闭环、跑批落盘结构。
- [x] README 加「支持的游戏」表，ROADMAP 与本文件更新本轮条目。

验收标准：

- `uv run pytest` 全绿，`uv run ruff check .` 零告警。
- 测试全用桩 provider：无真实网络调用、无真实 API key、无真实等待；断言结构与状态，不断具体数值。
- tycoon：未买线索不泄漏弹性档位 / 验消息真假 / 数人头真值；非法动作抛 `ValueError` / `TypeError`；7 天开张必终局且过关口径一致。
- war：敌方仅视野内可见（视野外连 id/hp 都不出现）；越界移动、超射程攻击、重复行动抛错；歼灭胜 / 回合耗尽负。
- run_report：三个 `--game` 分支各落 `report.md`（含 findings 段）与 `trace.jsonl`（行数 > 0、步号连续），重跑不追加旧轨迹。
- 中文提交信息，推送到 `origin/main`。

## 上一轮：Python 项目骨架与虚拟玩家智能体初版

任务：

- [x] 用 uv 初始化 src 布局，包名 `qtgame_lab`，dev 依赖 pytest、ruff，`.gitignore` 覆盖构建与测试缓存。
- [x] 实现 `profile` / `trace` / `judge` / `agent` / `game` 五个核心模块，provider 接口与实现分离。
- [x] 拷贝 qtgame-love 剧本到 `fixtures/story.json`，`fixtures/README.md` 注明出处与拷贝日期。
- [x] 提供离线 demo 命令，更新 README，写 ROADMAP 与本文件。

验收标准：

- `uv run pytest` 全绿，`uv run ruff check .` 零告警。
- 测试覆盖五项：档案序列化往返、轨迹追加与读回、评判校验（引用不存在步号必须报错）、agent 单步 OODA、fixture + 桩 provider 完整闭环（断言 trace 非空、judgment 通过 validate），不许断言具体数值。
- 测试全用桩 provider：无真实网络调用、无真实 API key、无真实等待。
- `uv run python -m qtgame_lab.demo` 离线可跑，stdout 尾部有结论行。
- 中文提交信息，推送到 `origin/main`。
