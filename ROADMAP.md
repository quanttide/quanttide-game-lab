# ROADMAP

游戏实验方向，每行是可直接开工的任务：

- 用 10 组不同 `PlayerProfile` 批量回放 `fixtures/story.json`，对比轨迹与评判差异，验证档案字段是否真的改变行为。
- 在 `observe` 出口加信息密度审计钩子，逐步统计可见信息的字段数与字符数。
- 把桩 provider 换成 `OpenAICompatProvider` 做抽样调用，对比模型选点与规则评判是否一致。
- 用 `run_report` 对 tycoon / war 各跑多份 `PlayerProfile`，对比桩 provider 下的轨迹与 findings 分布，验证适配器在不同档案下的表现。
- 用模型替换 `build_judgment` 的规则归因与情感字段，`validate` 继续作为入库门禁。
- 写轨迹回放器，读 JSONL 逐步重放并复现同一 provider 的决策。
- 从反应文本里抽取情绪词，给 `Finding` 的 `emotion` 字段补上证据来源。
- 按档案分组归档 trace 与 judgment，出校准报告看哪类档案的评判最稳定。
