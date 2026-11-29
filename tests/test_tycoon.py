"""TycoonGame 适配器：可见性、合法/非法动作、7 天终局与桩下闭环。"""

import json

import pytest

from qtgame_lab.adapters.tycoon import DAYS, ELASTIC, TycoonGame
from qtgame_lab.agent import run
from qtgame_lab.profile import PlayerProfile
from qtgame_lab.run_report import StubProvider
from qtgame_lab.trace import read_trace


def _blob(game: TycoonGame) -> str:
    return json.dumps(game.observe(), ensure_ascii=False)


def test_observe_hides_truth_until_clues_bought():
    """未买线索前，弹性档位、验消息真假、数人头真值都不进可见信息。"""
    game = TycoonGame()
    blob = _blob(game)
    for entry in ELASTIC.values():
        assert entry["name"] not in blob
        assert entry["hint"] not in blob
    assert "数人头回来了" not in blob
    assert "找人问过了" not in blob
    assert "已验" not in blob

    game.step("买线索·数人头")
    blob = _blob(game)
    assert "数人头回来了" in blob  # 买了数人头才见客流
    for entry in ELASTIC.values():
        assert entry["name"] not in blob  # 数人头不泄漏弹性档位

    game.step("买线索·问口味")
    obs = game.observe()
    assert obs["known_clues"]  # 线索原文进可见信息
    blob = json.dumps(obs, ensure_ascii=False)
    assert any(entry["name"] in blob for entry in ELASTIC.values())  # 问口味才见档位

    game.step("开张")  # 进入第 2 天，跑腿趟数与线索日志重置
    game.step("买线索·验消息")
    blob = _blob(game)
    assert "找人问过了" in blob  # 验消息才见真假结论
    assert "已验" in blob  # 传闻真伪标记随之出现


def test_legal_actions_update_state():
    game = TycoonGame()
    choices = game.observe()["choices"]
    assert "价牌 ¥5" in choices
    assert "备货 120 签" in choices
    assert "开张" in choices

    reaction = game.step("价牌 ¥5")
    assert "¥5" in reaction
    assert game.observe()["price"] == 5

    reaction = game.step("备货 120 签")
    assert "120" in reaction
    assert game.observe()["bet"] == 120

    reaction = game.step("开张")
    assert "收摊" in reaction
    assert game.observe()["day"] == 2  # 推进到下一晚，价牌回常规价
    assert game.observe()["price"] == 3


@pytest.mark.parametrize(
    "action",
    [
        "价牌 ¥9",      # 超出可定价区间
        "价牌 ¥1",      # 低于可定价区间
        "备货 43 签",   # 不是 5 的倍数
        "备货 10 签",   # 低于备货下限
        "买线索·不存在",  # 未知线索名
        "随便动",        # 完全非法
    ],
)
def test_illegal_actions_raise_value_error(action):
    with pytest.raises(ValueError):
        TycoonGame().step(action)


def test_non_string_action_raises_type_error():
    with pytest.raises(TypeError):
        TycoonGame().step(5)


def test_duplicate_clue_in_one_night_raises():
    game = TycoonGame()
    game.step("买线索·数人头")
    with pytest.raises(ValueError):
        game.step("买线索·数人头")  # 同一晚同一线索只能买一次


def test_seven_nights_reach_terminal():
    game = TycoonGame()
    nights = 0
    while not game.is_done() and nights < DAYS + 3:
        game.step("开张")
        nights += 1
    assert game.is_done()
    assert nights == DAYS  # 7 天一局，不多不少

    final = game.observe()
    assert final["done"] is True
    assert {"total_profit", "goal", "passed"} <= final.keys()
    assert isinstance(final["passed"], bool)
    assert final["passed"] == (final["total_profit"] >= final["goal"])  # 过关口径一致

    with pytest.raises(RuntimeError):
        game.step("开张")  # 终局后不能再走步


def test_stub_closed_loop(tmp_path):
    """桩 provider 驱动完整回环：开张 7 晚到终局，轨迹与评判可校验。"""
    game = TycoonGame()
    trace_path = tmp_path / "trace.jsonl"

    records, judgment = run(
        game, PlayerProfile(), StubProvider(), max_steps=10, trace_path=str(trace_path)
    )

    assert game.is_done()
    assert records
    assert trace_path.exists()
    on_disk = read_trace(trace_path)
    assert len(on_disk) == len(records)
    judgment.validate(records)
    for finding in judgment.findings:
        assert finding.evidence_steps
