"""完整闭环：fixture + 桩 provider 跑 run，断言落盘轨迹与评判可校验。"""

from qtgame_lab.agent import run
from qtgame_lab.game import StoryGame
from qtgame_lab.judge import Judgment
from qtgame_lab.profile import PlayerProfile
from qtgame_lab.trace import read_trace


class StubProvider:
    """桩 provider：固定选择第 0 号选项，无网络、无真实 key。"""

    def chat(self, messages: list[dict[str, str]]) -> str:
        return "0"


def test_full_loop_writes_trace_and_valid_judgment(story_fixture, tmp_path):
    trace_path = tmp_path / "trace.jsonl"
    game = StoryGame(story_fixture, route="storyHer")
    profile = PlayerProfile()

    records, judgment = run(
        game, profile, StubProvider(), max_steps=20, trace_path=str(trace_path)
    )

    # 落盘状态：trace 非空且文件与内存一致
    assert records
    assert trace_path.exists()
    on_disk = read_trace(trace_path)
    assert on_disk
    assert len(on_disk) == len(records)

    # 评判通过校验（证据步必须引用真实步号，失败即抛）
    assert isinstance(judgment, Judgment)
    judgment.validate(records)
    for finding in judgment.findings:
        assert finding.evidence_steps
        assert all(1 <= step <= len(records) for step in finding.evidence_steps)


def test_full_loop_stops_at_max_steps_when_not_done(story_fixture, tmp_path):
    """步数上限必须生效：给 1 步预算就只走 1 步。"""
    trace_path = tmp_path / "one.jsonl"
    game = StoryGame(story_fixture, route="storyHer")

    records, judgment = run(
        game, PlayerProfile(), StubProvider(), max_steps=1, trace_path=str(trace_path)
    )

    assert len(records) == 1
    assert not game.is_done()
    judgment.validate(records)
