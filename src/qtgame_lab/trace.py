"""游玩轨迹：每步 观察/动作/反应 逐步落盘 JSONL，可读回。"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

_REQUIRED_KEYS = ("step", "observation", "action", "reaction")


@dataclass
class StepRecord:
    """一步游玩记录：step 为 1 起的步号，observation 是该步可见信息。"""

    step: int
    observation: dict[str, Any] = field(default_factory=dict)
    action: str = ""
    reaction: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> StepRecord:
        missing = [k for k in _REQUIRED_KEYS if k not in data]
        if missing:
            raise ValueError(f"轨迹步记录缺字段: {missing}")
        return cls(
            step=data["step"],
            observation=data["observation"],
            action=data["action"],
            reaction=data["reaction"],
        )


class TraceWriter:
    """向 JSONL 文件追加写轨迹，一步一行。"""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def append(self, record: StepRecord) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record.to_dict(), ensure_ascii=False) + "\n")


def read_trace(path: str | Path) -> list[StepRecord]:
    """从 JSONL 文件读回轨迹；文件不存在时返回空轨迹。"""
    p = Path(path)
    if not p.exists():
        return []
    records: list[StepRecord] = []
    with p.open("r", encoding="utf-8") as fh:
        for line_no, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"轨迹第 {line_no} 行不是合法 JSON: {exc}") from exc
            records.append(StepRecord.from_dict(data))
    return records
