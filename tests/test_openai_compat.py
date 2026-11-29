"""OpenAI 兼容 provider：配置走环境变量，响应解析用桩替换网络。"""

import json
import urllib.request
from typing import Self

import pytest

from qtgame_lab.providers import openai_compat
from qtgame_lab.providers.openai_compat import OpenAICompatProvider


class _FakeResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *args: object) -> bool:
        return False


def test_chat_posts_to_base_url_and_parses_content(monkeypatch):
    seen: dict = {}

    def fake_urlopen(request, timeout=None):  # 桩替换网络
        seen["url"] = request.full_url
        seen["body"] = json.loads(request.data.decode("utf-8"))
        seen["auth"] = request.get_header("Authorization")
        return _FakeResponse(
            {"choices": [{"message": {"content": "0"}}]}
        )

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    provider = OpenAICompatProvider(
        base_url="https://example.test/v1/",
        model="stub-model",
        api_key="test-key",
    )

    reply = provider.chat([{"role": "user", "content": "观察"}])

    assert reply == "0"
    assert seen["url"] == "https://example.test/v1/chat/completions"
    assert seen["body"]["model"] == "stub-model"
    assert seen["auth"] == "Bearer test-key"


def test_chat_reads_config_from_environment(monkeypatch):
    monkeypatch.setenv("OPENAI_COMPAT_BASE_URL", "https://env.test/v1")
    monkeypatch.setenv("OPENAI_COMPAT_MODEL", "env-model")
    monkeypatch.delenv("OPENAI_COMPAT_API_KEY", raising=False)

    captured: dict = {}

    def fake_urlopen(request, timeout=None):
        captured["url"] = request.full_url
        captured["auth"] = request.get_header("Authorization")
        return _FakeResponse({"choices": [{"message": {"content": "1"}}]})

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    provider = OpenAICompatProvider()

    assert provider.chat([{"role": "user", "content": "hi"}]) == "1"
    assert captured["url"] == "https://env.test/v1/chat/completions"
    assert captured["auth"] is None


def test_missing_config_raises_before_any_request(monkeypatch):
    for name in (
        "OPENAI_COMPAT_BASE_URL",
        "OPENAI_COMPAT_MODEL",
        "OPENAI_COMPAT_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)

    def fail_urlopen(*args, **kwargs):
        raise AssertionError("缺配置时不应发起任何请求")

    monkeypatch.setattr(urllib.request, "urlopen", fail_urlopen)

    provider = OpenAICompatProvider()
    with pytest.raises(RuntimeError, match="OPENAI_COMPAT"):
        provider.chat([{"role": "user", "content": "hi"}])


def test_env_var_names_are_stable():
    assert openai_compat.ENV_BASE_URL == "OPENAI_COMPAT_BASE_URL"
    assert openai_compat.ENV_MODEL == "OPENAI_COMPAT_MODEL"
    assert openai_compat.ENV_API_KEY == "OPENAI_COMPAT_API_KEY"
