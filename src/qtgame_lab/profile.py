"""玩家档案：情感反馈偏好、机制偏好、能力基线，可与 JSON 互转。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields


@dataclass
class PlayerProfile:
    """虚拟玩家的结构化档案，三组字段：

    - 情感反馈偏好：玩家希望游戏以何种方式、何种强度回传情感反馈；
    - 机制偏好：面对风险与探索时的取向；
    - 能力基线：逻辑、共情、记忆的自评水平（0-2）。
    """

    # 情感反馈偏好
    feedback_style: str = "direct"  # direct 直白 / subtle 含蓄
    emotional_intensity: int = 1  # 0-2，情感卷入强度
    # 机制偏好
    risk_appetite: str = "cautious"  # cautious 稳妥 / bold 冒险
    exploration_style: str = "steady"  # steady 按部就班 / curious 好奇多试
    # 能力基线
    logic: int = 1  # 0-2
    empathy: int = 1  # 0-2
    memory: int = 1  # 0-2

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> PlayerProfile:
        known = {f.name for f in fields(cls)}
        unknown = set(data) - known
        if unknown:
            raise ValueError(f"玩家档案含未知字段: {sorted(unknown)}")
        return cls(**data)
