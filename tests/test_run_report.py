"""run_report 跑批器：桩 provider 下三个 --game 分支各落盘报告与轨迹。"""

import pytest

from qtgame_lab import run_report
from qtgame_lab.run_report import StubProvider
from qtgame_lab.trace import read_trace


@pytest.mark.parametrize("game_name", ["love", "tycoon", "war"])
def test_main_writes_report_and_trace(tmp_path, game_name):
    rc = run_report.main(
        ["--game", game_name, "--out", str(tmp_path), "--max-steps", "20"],
        provider=StubProvider(),
    )

    assert rc == 0
    report_path = tmp_path / game_name / "report.md"
    trace_path = tmp_path / game_name / "trace.jsonl"
    assert report_path.exists()
    assert trace_path.exists()

    text = report_path.read_text(encoding="utf-8")
    assert f"（{game_name}）" in text  # 报告标明游戏与适配器
    assert "## 适配器简化说明" in text
    assert "## 评判 findings" in text
    assert "## 轨迹摘要" in text

    records = read_trace(trace_path)
    assert records, "轨迹必须有步"
    assert len(records) <= 20
    assert [r.step for r in records] == list(range(1, len(records) + 1))  # 步号连续
    for record in records:
        assert record.observation.get("choices")
        assert record.action
        assert record.reaction


def test_rerun_overwrites_trace(tmp_path):
    """重跑同一目录：trace 从头落盘，不追加旧轨迹。"""
    argv = ["--game", "tycoon", "--out", str(tmp_path), "--max-steps", "20"]
    run_report.main(argv, provider=StubProvider())
    first_lines = (tmp_path / "tycoon" / "trace.jsonl").read_text(encoding="utf-8")
    run_report.main(argv, provider=StubProvider())
    second_lines = (tmp_path / "tycoon" / "trace.jsonl").read_text(encoding="utf-8")

    assert first_lines == second_lines
    assert first_lines.count("\n") == len(read_trace(tmp_path / "tycoon" / "trace.jsonl"))


def test_build_provider_stub_from_env(monkeypatch):
    monkeypatch.setenv("QTGAME_LAB_PROVIDER", "stub")
    assert isinstance(run_report.build_provider(), StubProvider)
