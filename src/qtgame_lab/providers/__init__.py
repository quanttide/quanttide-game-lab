"""provider 接口：与具体实现分离，测试注入桩。"""

from __future__ import annotations

from typing import Protocol


class ChatProvider(Protocol):
    """对话提供方：入参为 messages，返回助手文本回复。"""

    def chat(self, messages: list[dict[str, str]]) -> str: ...
