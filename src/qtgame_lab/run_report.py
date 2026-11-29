"""三游戏报告跑批器：用真实模型（或离线桩）游玩并产出原始报告。

用法：
    uv run python -m qtgame_lab.run_report --game love|tycoon|war \\
        [--profile <json>] [--max-steps N] [--out data/]

输出（每游戏一目录）：
- ``<out>/<game>/report.md``——原始报告、不过滤不润色：游戏名与适配器简化说明、
  玩家档案 JSON、实际步数、逐条 findings（issue / attribution / evidence_steps /
  emotion 原样呈现）、结尾轨迹摘要（每步观察-动作-反应的紧凑列表）；
- ``<out>/<game>/trace.jsonl``——原始轨迹逐行落盘。

模型配置只从环境变量读（由调用方注入，任何 key 不进代码/测试/提交）：
- OPENAI_COMPAT_BASE_URL / OPENAI_COMPAT_MODEL / OPENAI_COMPAT_API_KEY；
- QTGAME_LAB_PROVIDER=stub 时改用离线桩 provider（不发任何网络请求），
  供测试与验收探针使用。
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .agent import run
from .game import StoryGame
from .profile import PlayerProfile
from .providers import ChatProvider
from .providers.openai_compat import OpenAICompatProvider
from .trace import StepRecord, read_trace

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FIXTURE = _REPO_ROOT / "fixtures" / "story.json"
ENV_PROVIDER = "QTGAME_LAB_PROVIDER"


class StubProvider:
    """离线桩 provider：优先选能推进回环的动作（开张 / 结束回合），否则选 0。

    只解析观察 JSON、不发任何请求；观察必须是合法 JSON（顺带当结构校验）。
    """

    def chat(self, messages: list[dict[str, str]]) -> str:
        observation = json.loads(messages[-1]["content"])
        choices = observation.get("choices") or []
        if not choices:
            raise ValueError("当前观察没有可选项，桩 provider 无法行动")
        for index, choice in enumerate(choices):
            if choice in ("开张", "结束回合"):
                return str(index)
        return "0"


def build_provider() -> ChatProvider:
    """按环境变量选 provider：QTGAME_LAB_PROVIDER=stub 走桩，否则真实模型。"""
    if os.environ.get(ENV_PROVIDER, "") == "stub":
        return StubProvider()
    return OpenAICompatProvider()


def _load_profile(path: str | None) -> PlayerProfile:
    if path is None:
        return PlayerProfile()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return PlayerProfile.from_dict(data)


def _build_game(name: str) -> Any:
    if name == "love":
        return StoryGame(DEFAULT_FIXTURE, route="storyHer")
    if name == "tycoon":
        from .adapters.tycoon import TycoonGame

        return TycoonGame()
    if name == "war":
        from .adapters.war import WarGame

        return WarGame()
    raise ValueError(f"未知游戏: {name}")


def _game_label(name: str) -> tuple[str, str]:
    """(游戏名, 适配器与规则源说明)。"""
    if name == "love":
        return "恋爱剧情", "qtgame_lab.game.StoryGame，规则源 fixtures/story.json（无适配简化）"
    if name == "tycoon":
        return "滁州夜市 · 串串摊", "qtgame_lab.adapters.tycoon.TycoonGame，规则源 fixtures/tycoon/game.js"
    if name == "war":
        return "战棋", "qtgame_lab.adapters.war.WarGame，规则源 fixtures/war/*.js"
    raise ValueError(f"未知游戏: {name}")


def _simplifications(name: str) -> tuple[str, ...]:
    if name == "love":
        return ()
    if name == "tycoon":
        from .adapters.tycoon import SIMPLIFICATIONS

        return SIMPLIFICATIONS
    if name == "war":
        from .adapters.war import SIMPLIFICATIONS

        return SIMPLIFICATIONS
    raise ValueError(f"未知游戏: {name}")


def render_report(
    *,
    game: str,
    profile: PlayerProfile,
    provider: ChatProvider,
    records: list[StepRecord],
    judgment: Any,
    max_steps: int,
) -> str:
    """拼原始报告 Markdown：不过滤、不润色，逐段原样呈现。"""
    label, adapter = _game_label(game)
    lines: list[str] = [
        f"# 虚拟玩家游玩报告 · {label}（{game}）",
        "",
        f"- 适配器：{adapter}",
        f"- provider：{type(provider).__name__}",
        f"- 运行参数：max_steps={max_steps}",
        f"- 实际步数：{len(records)}",
        "",
        "## 适配器简化说明",
        "",
    ]
    simplifications = _simplifications(game)
    if simplifications:
        lines.extend(f"{i}. {s}" for i, s in enumerate(simplifications, start=1))
    else:
        lines.append("无。")
    lines += [
        "",
        "## 玩家档案",
        "",
        "```json",
        json.dumps(profile.to_dict(), ensure_ascii=False, indent=2),
        "```",
        "",
        f"## 评判 findings（原样，共 {len(judgment.findings)} 条）",
        "",
    ]
    if judgment.findings:
        for i, f in enumerate(judgment.findings, start=1):
            lines += [
                f"### finding#{i}",
                f"- issue: {f.issue}",
                f"- attribution: {f.attribution}",
                f"- evidence_steps: {f.evidence_steps}",
                f"- emotion: {f.emotion}",
                "",
            ]
    else:
        lines += ["无 findings。", ""]
    lines += ["## 轨迹摘要（观察-动作-反应，每步一行）", ""]
    for record in records:
        observation = json.dumps(record.observation, ensure_ascii=False)
        action = json.dumps(record.action, ensure_ascii=False)
        reaction = json.dumps(record.reaction, ensure_ascii=False)
        lines.append(f"{record.step}. 观察 {observation} → 动作 {action} → 反应 {reaction}")
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None, provider: ChatProvider | None = None) -> int:
    parser = argparse.ArgumentParser(description="三游戏报告跑批器")
    parser.add_argument("--game", required=True, choices=("love", "tycoon", "war"))
    parser.add_argument("--profile", default=None, help="玩家档案 JSON 路径")
    parser.add_argument("--max-steps", type=int, default=20)
    parser.add_argument("--out", default="data/", help="输出根目录")
    args = parser.parse_args(argv)

    profile = _load_profile(args.profile)
    game = _build_game(args.game)
    active_provider = provider if provider is not None else build_provider()

    out_dir = Path(args.out) / args.game
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = out_dir / "trace.jsonl"
    if trace_path.exists():
        trace_path.unlink()  # 重新跑批时从头落盘，不追加旧轨迹

    records, judgment = run(
        game,
        profile,
        active_provider,
        max_steps=args.max_steps,
        trace_path=str(trace_path),
    )
    report = render_report(
        game=args.game,
        profile=profile,
        provider=active_provider,
        records=records,
        judgment=judgment,
        max_steps=args.max_steps,
    )
    report_path = out_dir / "report.md"
    report_path.write_text(report, encoding="utf-8")

    on_disk = read_trace(trace_path)
    print(f"报告已写入 {report_path}")
    print(f"轨迹已写入 {trace_path}（{len(on_disk)} 行，实际步数 {len(records)}）")
    print(f"findings {len(judgment.findings)} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
