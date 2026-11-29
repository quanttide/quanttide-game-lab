"""WarGame 适配器：可见性、合法/非法动作、胜负判定与桩下闭环。"""

import json

import pytest

from qtgame_lab.adapters.war import _MOVE_RE, MAX_ROUNDS, WarGame, _hex_distance
from qtgame_lab.agent import run
from qtgame_lab.profile import PlayerProfile
from qtgame_lab.run_report import StubProvider
from qtgame_lab.trace import read_trace

_ENEMY_START = (7, 3)  # 敌方初始格，只用来给「往哪走」定方向


def _choices(game: WarGame) -> list[str]:
    return game.observe()["choices"]


def _closest_move(choices: list[str]) -> str:
    """挑离敌方初始格最近的合法移动（贪心推进用）。"""
    moves = [c for c in choices if c.startswith("移动")]
    assert moves, "推进阶段必须有合法移动"

    def distance(choice: str) -> int:
        m = _MOVE_RE.fullmatch(choice)
        assert m is not None
        return _hex_distance(int(m.group(2)), int(m.group(3)), *_ENEMY_START)

    return min(moves, key=distance)


def test_enemy_hidden_out_of_vision():
    """敌方仅视野内可见；视野外连 id/hp 都不出现。"""
    game = WarGame()
    obs = game.observe()
    assert obs["enemy_units"] == []
    own_ids = {u["id"] for u in obs["own_units"]}
    assert own_ids == {0, 1}
    blob = json.dumps(obs, ensure_ascii=False)
    assert "敌方" not in blob  # 视野外连敌方单位描述都不出现

    game.step("移动0至(5,1)")  # 己方东进，敌方进入视野
    game.step("结束回合")
    obs = game.observe()
    assert len(obs["enemy_units"]) == 1
    enemy = obs["enemy_units"][0]
    assert enemy["id"] == 2
    assert {"type", "q", "r", "hp", "max_hp"} <= enemy.keys()
    assert "moved" not in enemy  # 敌方视图不含行动标记，己方才有


def test_move_and_end_turn_are_legal():
    game = WarGame()
    reaction = game.step("移动0至(5,1)")
    assert "移动至" in reaction
    moved = next(u for u in game.observe()["own_units"] if u["id"] == 0)
    assert moved["moved"] is True
    assert (moved["q"], moved["r"]) == (5, 1)

    reaction = game.step("结束回合")
    assert "敌方回合" in reaction
    assert "第 2 回合" in reaction
    assert game.observe()["round"] == 2
    # 回合重置：上一晚的行动标记清空
    moved = next(u for u in game.observe()["own_units"] if u["id"] == 0)
    assert moved["moved"] is False


def test_attack_when_in_range():
    game = WarGame()
    attack = None
    for _ in range(MAX_ROUNDS):
        attack = next((c for c in _choices(game) if c.startswith("攻击")), None)
        if attack:
            break
        game.step("结束回合")
    assert attack, "推进后应出现合法攻击动作"

    reaction = game.step(attack)
    assert "命中率" in reaction
    attacker_id = int(attack[2])
    attacker = next(u for u in game.observe()["own_units"] if u["id"] == attacker_id)
    assert attacker["attacked"] is True  # 攻击后本回合不能再打

    with pytest.raises(ValueError):
        game.step(attack)


@pytest.mark.parametrize(
    "action",
    [
        "移动0至(8,6)",  # 超出移动力，不可达
        "移动9至(1,1)",  # 没有这个单位
        "攻击0打2",      # 首回合超射程
        "攻击0打1",      # 目标不是敌方
        "飞",            # 完全非法
    ],
)
def test_illegal_actions_raise_value_error(action):
    with pytest.raises(ValueError):
        WarGame().step(action)


def test_non_string_action_raises_type_error():
    with pytest.raises(TypeError):
        WarGame().step(3)


def test_double_move_in_one_round_raises():
    game = WarGame()
    game.step("移动0至(5,1)")
    with pytest.raises(ValueError):
        game.step("移动0至(5,2)")  # 每单位每回合至多一次移动


def test_victory_when_enemy_annihilated():
    """有攻击就打、否则向敌推进：歼灭敌军即胜。"""
    game = WarGame()
    steps = 0
    while not game.is_done() and steps < 80:
        choices = _choices(game)
        attack = next((c for c in choices if c.startswith("攻击")), None)
        if attack:
            action = attack
        elif any(c.startswith("移动") for c in choices):
            action = _closest_move(choices)
        else:
            action = "结束回合"
        game.step(action)
        steps += 1

    final = game.observe()
    assert final["done"] is True
    assert final["victory"] is True
    assert final["detail"]


def test_defeat_when_rounds_exhausted():
    """只结束回合：敌方被歼灭不了，12 回合耗尽判负。"""
    game = WarGame()
    steps = 0
    while not game.is_done() and steps < MAX_ROUNDS + 2:
        game.step("结束回合")
        steps += 1

    final = game.observe()
    assert final["done"] is True
    assert final["victory"] is False
    assert "战败" in final["detail"]

    with pytest.raises(RuntimeError):
        game.step("结束回合")  # 终局后不能再走步


def test_stub_closed_loop(tmp_path):
    """桩 provider 驱动完整回环：每步结束回合，跑到终局，轨迹与评判可校验。"""
    game = WarGame()
    trace_path = tmp_path / "trace.jsonl"

    records, judgment = run(
        game, PlayerProfile(), StubProvider(), max_steps=20, trace_path=str(trace_path)
    )

    assert game.is_done()
    assert records
    assert trace_path.exists()
    on_disk = read_trace(trace_path)
    assert len(on_disk) == len(records)
    judgment.validate(records)
    for finding in judgment.findings:
        assert finding.evidence_steps
