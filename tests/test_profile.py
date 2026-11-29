"""PlayerProfile 的 JSON 序列化往返。"""

import json

import pytest

from qtgame_lab.profile import PlayerProfile


def test_to_dict_from_dict_roundtrip():
    profile = PlayerProfile(
        feedback_style="subtle",
        emotional_intensity=2,
        risk_appetite="bold",
        exploration_style="curious",
        logic=0,
        empathy=2,
        memory=1,
    )
    data = json.loads(json.dumps(profile.to_dict(), ensure_ascii=False))
    restored = PlayerProfile.from_dict(data)
    assert restored.to_dict() == profile.to_dict()


def test_from_dict_rejects_unknown_field():
    with pytest.raises(ValueError, match="未知字段"):
        PlayerProfile.from_dict({"feedback_style": "direct", "no_such_field": 1})


def test_defaults_are_json_serializable():
    data = PlayerProfile().to_dict()
    assert json.loads(json.dumps(data)) == data
