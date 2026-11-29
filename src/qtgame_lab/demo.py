"""离线 demo：按档案玩 → 落轨迹 → 出评判。

用法：`uv run python -m qtgame_lab.demo [轨迹输出路径]`
全程用桩 provider，不发任何网络请求。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .agent import run
from .game import StoryGame
from .profile import PlayerProfile
from .trace import read_trace

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FIXTURE = _REPO_ROOT / "tests" / "fixtures" / "story.json"
DEFAULT_TRACE = "demo_trace.jsonl"


class StubProvider:
    """桩 provider：总回复第 0 号选项，离线、确定、不发请求。"""

    def chat(self, messages: list[dict[str, str]]) -> str:
        json.loads(messages[-1]["content"])  # 观察必须是合法 JSON
        return "0"


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    trace_path = Path(args[0]) if args else Path(DEFAULT_TRACE)

    profile = PlayerProfile(
        feedback_style="subtle",
        emotional_intensity=2,
        risk_appetite="cautious",
        exploration_style="curious",
        logic=1,
        empathy=2,
        memory=1,
    )
    game = StoryGame(DEFAULT_FIXTURE, route="storyHer")
    records, judgment = run(
        game, profile, StubProvider(), max_steps=20, trace_path=str(trace_path)
    )

    print("== 轨迹摘要 ==")
    for r in records:
        prompt = str(r.observation.get("prompt", ""))[:20]
        reaction_head = r.reaction.splitlines()[0][:20] if r.reaction else "(空)"
        print(f"[{r.step}] {prompt}… → 动作: {r.action[:20]}… | 反应: {reaction_head}…")
    on_disk = read_trace(trace_path)
    print(f"轨迹落盘: {trace_path}（{len(on_disk)} 行）")

    print("== 评判 JSON ==")
    print(json.dumps(judgment.to_dict(), ensure_ascii=False, indent=2))

    print(
        f"结论：轨迹 {len(records)} 步、发现 {len(judgment.findings)} 条问题，评判校验通过"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
