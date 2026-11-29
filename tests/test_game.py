"""StoryGame：fixture 驱动、可见信息不漏隐藏机制、可玩到终局。"""

import json

import pytest

from qtgame_lab.game import StoryGame

HIDDEN_KEYS = ("heart", "cr", "need", "lost", "reply", "next", "endings", "climax", "score")


def test_reset_observe_shows_only_visible_info(story_fixture):
    game = StoryGame(story_fixture, route="storyHer")
    game.reset()
    observation = game.observe()

    assert observation["prompt"]
    assert observation["choices"]
    assert not game.is_done()

    dumped = json.dumps(observation, ensure_ascii=False)
    for key in HIDDEN_KEYS:
        assert f'"{key}"' not in dumped, f"隐藏字段 {key} 泄漏到观察里"


def test_step_returns_reaction_and_keeps_state_hidden(story_fixture):
    game = StoryGame(story_fixture, route="storyHer")
    game.reset()
    observation = game.observe()

    reaction = game.step(observation["choices"][0])

    assert reaction
    assert not game.is_done()
    next_observation = game.observe()
    assert next_observation["prompt"]
    assert next_observation["choices"]
    dumped = json.dumps(next_observation, ensure_ascii=False)
    for key in HIDDEN_KEYS:
        assert f'"{key}"' not in dumped


def test_playthrough_reaches_ending(story_fixture):
    game = StoryGame(story_fixture, route="storyHer")
    game.reset()
    steps = 0
    while not game.is_done() and steps < 20:
        observation = game.observe()
        reaction = game.step(observation["choices"][0])
        assert reaction, "每一步都应有游戏反应"
        steps += 1
    assert game.is_done(), "沿任一选项链都应到达终局"


def test_step_rejects_action_out_of_range(story_fixture):
    game = StoryGame(story_fixture, route="storyHer")
    game.reset()
    with pytest.raises(ValueError, match="越界"):
        game.step(999)
