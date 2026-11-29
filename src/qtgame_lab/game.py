"""Game 协议与 story.json 驱动的 StoryGame 适配器。"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Protocol


class Game(Protocol):
    """智能体可玩的游戏协议：重置、观察、走一步、是否终局。"""

    def reset(self) -> None: ...

    def observe(self) -> dict[str, Any]:
        """返回当前可见信息；隐藏状态（分数、机制字段、结局表）不得出现。"""
        ...

    def step(self, action: Any) -> str:
        """执行动作，返回游戏反应文本。"""
        ...

    def is_done(self) -> bool: ...


class StoryGame:
    """从 tests/fixtures/story.json 驱动的文字剧情游戏。

    节点分两类：纯叙事节点（lines + next）自动播放；选择节点（prompt +
    choices）等玩家动作。选项的 heart/cr/need/lost/reply/next 等机制字段
    只有本适配器消费，observe 永远不返回它们。
    """

    def __init__(self, fixture_path: str | Path, route: str = "storyHer") -> None:
        data = json.loads(Path(fixture_path).read_text(encoding="utf-8"))
        if route not in ("storyHer", "storyHim"):
            raise ValueError(f"未知路线: {route}")
        self.route = route
        self._story: dict = data[route]
        self._endings: dict = data["endingsHer" if route == "storyHer" else "endingsHim"]
        self._node_id = "start"
        self._done = False
        self._score = 0
        self._pending_lines: list[str] = []

    def reset(self) -> None:
        self._node_id = "start"
        self._done = False
        self._score = 0
        self._pending_lines = []
        self._consume_narrative()

    def observe(self) -> dict[str, Any]:
        if self._done:
            return {"done": True}
        node = self._story[self._node_id]
        return {
            "scene": node.get("scene", ""),
            "lines": list(self._pending_lines),
            "prompt": node.get("prompt", ""),
            "choices": [c["text"] for c in node["choices"]],
        }

    def step(self, action: Any) -> str:
        if self._done:
            raise RuntimeError("已终局，不能再走步")
        node = self._story[self._node_id]
        choice = self._resolve_choice(action, node["choices"])
        self._score += int(choice.get("heart", 0))
        reaction_parts = [ln.get("t", "") for ln in choice.get("reply", [])]

        nxt = choice.get("next")
        self._pending_lines = []
        if nxt is None or nxt not in self._story:
            self._finish()
            reaction_parts.append(self._ending_text())
        else:
            self._node_id = nxt
            self._consume_narrative()
            if self._done:
                reaction_parts.append(self._ending_text())
        return "\n".join(t for t in reaction_parts if t)

    def is_done(self) -> bool:
        return self._done

    def _consume_narrative(self) -> None:
        """连续播放纯叙事节点，台词收进 pending_lines，停在选择节点或终局。"""
        while not self._done:
            node = self._story.get(self._node_id)
            if node is None:
                self._finish()
                return
            if "choices" in node:
                return
            self._pending_lines.extend(ln.get("t", "") for ln in node.get("lines", []))
            nxt = node.get("next")
            if nxt is None:
                self._finish()
                return
            self._node_id = nxt

    def _finish(self) -> None:
        self._done = True

    def _ending_text(self) -> str:
        """按累计心点选结局——这是隐藏机制，只在终局反应里露出结果。"""
        if self._score >= 6:
            key = "perfect"
        elif self._score >= 3:
            key = "normal"
        else:
            key = "miss"
        ending = self._endings.get(key, {})
        return f"【结局】{ending.get('title', key)}\n{ending.get('text', '')}".rstrip()

    @staticmethod
    def _resolve_choice(action: Any, choices: list[dict]) -> dict:
        if isinstance(action, bool):
            raise TypeError(f"非法动作: {action!r}")
        if isinstance(action, int):
            index = action
        elif isinstance(action, str):
            text = action.strip()
            if text.lstrip("-").isdigit():
                index = int(text)
            else:
                for c in choices:
                    if c["text"] == text:
                        return c
                raise ValueError(f"动作不在当前选项中: {action!r}")
        else:
            raise TypeError(f"非法动作类型: {type(action).__name__}")
        if not 0 <= index < len(choices):
            raise ValueError(f"选项序号越界: {index}（共 {len(choices)} 项）")
        return choices[index]
