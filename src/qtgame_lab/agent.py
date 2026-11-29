"""OODA 单步循环的虚拟玩家智能体：observe → orient → act。"""

from __future__ import annotations

import json
import re
from typing import Any

from .game import Game
from .judge import Judgment, build_judgment
from .profile import PlayerProfile
from .providers import ChatProvider
from .trace import StepRecord, TraceWriter

_SYSTEM = (
    "你是虚拟玩家智能体，按 OODA 循环行动：你只能看到当前观察"
    "（lines 是刚展示的叙事，prompt 是当前情境，choices 是可选项），"
    "看不到游戏的隐藏状态。从 choices 中选一个作为你的动作，"
    "只回复选项序号（从 0 开始），不要回复其他内容。"
)


def observe(game: Game) -> dict[str, Any]:
    """取当前可见信息；游戏的隐藏状态不经过这里。"""
    return game.observe()


def orient(profile: PlayerProfile, observation: dict[str, Any]) -> str:
    """结合玩家档案，为当前观察生成一句取向说明。"""
    style = {"direct": "直白明确", "subtle": "含蓄克制"}.get(
        profile.feedback_style, profile.feedback_style
    )
    risk = {"cautious": "稳妥保守", "bold": "愿意冒险"}.get(
        profile.risk_appetite, profile.risk_appetite
    )
    explore = {"steady": "按部就班", "curious": "好奇多试"}.get(
        profile.exploration_style, profile.exploration_style
    )
    def level(v: int) -> str:
        return {0: "低", 1: "中等", 2: "高"}.get(v, str(v))
    return (
        f"你偏好{style}的情感反馈，情感卷入强度{level(profile.emotional_intensity)}；"
        f"面对选择时你{risk}，探索风格{explore}；"
        f"逻辑、共情、记忆基线分别为"
        f"{level(profile.logic)}、{level(profile.empathy)}、{level(profile.memory)}。"
        f"当前观察：{len(observation.get('choices', []))} 个可选项。"
    )


def act(
    profile: PlayerProfile,
    provider: ChatProvider,
    observation: dict[str, Any],
    orientation: str,
) -> str:
    """调用 provider 决定动作，返回所选选项的文本。"""
    choices = observation.get("choices") or []
    if not choices:
        raise ValueError("当前观察没有可选项，无法行动")
    messages = [
        {"role": "system", "content": f"{_SYSTEM}\n你的取向：{orientation}"},
        {"role": "user", "content": json.dumps(observation, ensure_ascii=False)},
    ]
    reply = provider.chat(messages)
    index = _parse_choice_index(reply, len(choices))
    return choices[index]


def run(
    game: Game,
    profile: PlayerProfile,
    provider: ChatProvider,
    max_steps: int,
    trace_path: str | None = None,
) -> tuple[list[StepRecord], Judgment]:
    """跑到终局或步数上限，逐步落盘轨迹，产出并校验评判。"""
    if max_steps < 1:
        raise ValueError("max_steps 必须 ≥ 1")
    game.reset()
    writer = TraceWriter(trace_path) if trace_path is not None else None
    records: list[StepRecord] = []
    step_no = 0
    while not game.is_done() and step_no < max_steps:
        observation = observe(game)
        orientation = orient(profile, observation)
        action = act(profile, provider, observation, orientation)
        reaction = game.step(action)
        step_no += 1
        record = StepRecord(
            step=step_no,
            observation=observation,
            action=action,
            reaction=reaction,
        )
        records.append(record)
        if writer is not None:
            writer.append(record)
    judgment = build_judgment(records, completed=game.is_done())
    judgment.validate(records)
    return records, judgment


def _parse_choice_index(reply: str, choice_count: int) -> int:
    """从模型回复里取选项序号：优先第一个整数，缺省回退到 0 并夹进范围。"""
    match = re.search(r"\d+", reply)
    index = int(match.group()) if match else 0
    return max(0, min(index, choice_count - 1))
