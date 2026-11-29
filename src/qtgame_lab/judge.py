"""结构化评判：Finding 字段固定，Judgment 可对轨迹校验证据步引用。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .trace import StepRecord

_FINDING_KEYS = ("issue", "attribution", "evidence_steps", "emotion")


@dataclass
class Finding:
    """一条评判发现：问题描述 + 归因 + 证据步引用 + 情感反应。"""

    issue: str
    attribution: str
    evidence_steps: list[int] = field(default_factory=list)
    emotion: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> Finding:
        missing = [k for k in _FINDING_KEYS if k not in data]
        if missing:
            raise ValueError(f"finding 缺字段: {missing}")
        return cls(
            issue=data["issue"],
            attribution=data["attribution"],
            evidence_steps=list(data["evidence_steps"]),
            emotion=data["emotion"],
        )


@dataclass
class Judgment:
    """一份评判：findings 列表，字段与证据步都可校验。"""

    findings: list[Finding] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"findings": [f.to_dict() for f in self.findings]}

    @classmethod
    def from_dict(cls, data: dict) -> Judgment:
        if "findings" not in data:
            raise ValueError("judgment 缺字段: findings")
        return cls(findings=[Finding.from_dict(f) for f in data["findings"]])

    def validate(self, trace: list[StepRecord]) -> None:
        """校验每条 finding：字段非空，且 evidence_steps 只引用轨迹中真实存在的步号。"""
        valid_steps = {r.step for r in trace}
        for i, f in enumerate(self.findings):
            if not f.issue.strip():
                raise ValueError(f"finding#{i} 缺 issue（问题描述）")
            if not f.attribution.strip():
                raise ValueError(f"finding#{i} 缺 attribution（归因）")
            if not f.emotion.strip():
                raise ValueError(f"finding#{i} 缺 emotion（情感反应）")
            if not f.evidence_steps:
                raise ValueError(f"finding#{i} 缺 evidence_steps（证据步）")
            for step_no in f.evidence_steps:
                if step_no not in valid_steps:
                    raise ValueError(
                        f"finding#{i} 的 evidence_steps 引用了轨迹中不存在的步号 {step_no}"
                    )


def build_judgment(trace: list[StepRecord], *, completed: bool) -> Judgment:
    """初版规则评判：从轨迹本身归纳发现，不依赖模型调用。

    规则：
    - 某步反应为空 → 反馈链断裂；
    - 同一位置的选项被反复选择（≥3 次）→ 存在位置偏好；
    - 跑到步数上限仍未终局 → 未完成。
    """
    findings: list[Finding] = []

    empty_reaction_steps = [r.step for r in trace if not r.reaction.strip()]
    if empty_reaction_steps:
        findings.append(
            Finding(
                issue=f"第 {empty_reaction_steps[0]} 步起有 {len(empty_reaction_steps)} 步没有记录到游戏反应，反馈链断裂",
                attribution="游戏反馈缺失或适配器解析失败",
                evidence_steps=empty_reaction_steps,
                emotion="困惑",
            )
        )

    position_hits: dict[int, list[int]] = {}
    for r in trace:
        choices = r.observation.get("choices") if isinstance(r.observation, dict) else None
        if not choices or r.action not in choices:
            continue
        position_hits.setdefault(choices.index(r.action), []).append(r.step)
    if position_hits:
        pos, steps = max(position_hits.items(), key=lambda kv: len(kv[1]))
        if len(steps) >= 3:
            findings.append(
                Finding(
                    issue=f"第 {steps[0]}-{steps[-1]} 步共 {len(steps)} 次选择第 {pos} 个位置的选项",
                    attribution="选择存在位置偏好，未随情境内容调整",
                    evidence_steps=steps,
                    emotion="无聊",
                )
            )

    if not completed and trace:
        findings.append(
            Finding(
                issue=f"第 {trace[-1].step} 步达到步数上限仍未到达终局",
                attribution="分支探索不足或步数预算过小",
                evidence_steps=[trace[-1].step],
                emotion="未完成",
            )
        )

    return Judgment(findings=findings)
