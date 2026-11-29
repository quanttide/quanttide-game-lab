"""agent 的单步 OODA：observe → orient → act，桩 provider 注入。"""

import json

from qtgame_lab.agent import act, observe, orient
from qtgame_lab.profile import PlayerProfile


class RecordingProvider:
    """桩 provider：记录收到的 messages，固定回复序号 1。"""

    def __init__(self) -> None:
        self.messages: list[dict[str, str]] | None = None

    def chat(self, messages: list[dict[str, str]]) -> str:
        self.messages = messages
        return "1"


class MiniGame:
    """两选项的脚本游戏，一步即终局。"""

    def __init__(self) -> None:
        self.done = False

    def reset(self) -> None:
        self.done = False

    def observe(self) -> dict:
        return {"prompt": "雨夜的门口", "choices": ["推门进去", "转身离开"]}

    def step(self, action: object) -> str:
        self.done = True
        return f"你选择了{action}。"

    def is_done(self) -> bool:
        return self.done


def test_observe_returns_only_visible_info():
    game = MiniGame()
    observation = observe(game)
    assert observation == game.observe()
    dumped = json.dumps(observation, ensure_ascii=False)
    for hidden in ("done", "score", "heart", "endings"):
        assert hidden not in dumped


def test_orient_uses_profile():
    profile = PlayerProfile(feedback_style="subtle", risk_appetite="bold")
    orientation = orient(profile, observe(MiniGame()))
    assert "含蓄" in orientation
    assert "冒险" in orientation


def test_act_sends_observation_and_parses_reply():
    profile = PlayerProfile()
    provider = RecordingProvider()
    game = MiniGame()
    observation = observe(game)
    orientation = orient(profile, observation)

    action = act(profile, provider, observation, orientation)

    assert provider.messages is not None
    system = provider.messages[0]["content"]
    user = provider.messages[1]["content"]
    assert "ODA" in system
    assert "取向" in system
    sent = json.loads(user)
    assert sent["choices"] == observation["choices"]
    assert action == observation["choices"][1]

    reaction = game.step(action)
    assert "转身离开" in reaction
    assert game.is_done()
