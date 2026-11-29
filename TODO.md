# TODO

## 本轮：Python 项目骨架与虚拟玩家智能体初版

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
