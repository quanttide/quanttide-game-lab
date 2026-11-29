"""OpenAI 兼容 chat() 实现：base_url/model/api_key 全走环境变量。

环境变量：
- OPENAI_COMPAT_BASE_URL：如 https://api.example.com/v1
- OPENAI_COMPAT_MODEL：模型名
- OPENAI_COMPAT_API_KEY：密钥（可选，视服务端要求）

初版不发真实请求的场景由桩 provider 覆盖；本模块只在显式调用时才联网。
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

ENV_BASE_URL = "OPENAI_COMPAT_BASE_URL"
ENV_MODEL = "OPENAI_COMPAT_MODEL"
ENV_API_KEY = "OPENAI_COMPAT_API_KEY"


class OpenAICompatProvider:
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.base_url = (base_url or os.environ.get(ENV_BASE_URL, "")).rstrip("/")
        self.model = model or os.environ.get(ENV_MODEL, "")
        self.api_key = api_key if api_key is not None else os.environ.get(ENV_API_KEY, "")
        self.timeout = timeout

    def chat(self, messages: list[dict[str, str]]) -> str:
        if not self.base_url or not self.model:
            raise RuntimeError(f"缺少配置：请设置环境变量 {ENV_BASE_URL} 与 {ENV_MODEL}")
        payload = {"model": self.model, "messages": messages}
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(f"chat 请求失败: {exc}") from exc
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError(f"响应不符合 chat/completions 结构: {exc}") from exc
        if not isinstance(content, str):
            raise TypeError(f"content 不是字符串: {type(content).__name__}")
        return content
