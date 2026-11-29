"""demo 命令：离线可跑、stdout 尾部有结论行、轨迹落盘。"""

import io
import json
from contextlib import redirect_stdout

from qtgame_lab import demo
from qtgame_lab.trace import read_trace


def test_demo_runs_offline_and_ends_with_conclusion(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # demo_trace.jsonl 落在临时目录

    buffer = io.StringIO()
    with redirect_stdout(buffer):
        code = demo.main([])

    assert code == 0
    out = buffer.getvalue()
    lines = [line for line in out.splitlines() if line.strip()]
    assert lines[-1].startswith("结论"), f"末行应是结论行，实际: {lines[-1]!r}"

    # 轨迹落盘且评判 JSON 可解析
    trace = read_trace(tmp_path / demo.DEFAULT_TRACE)
    assert trace
    assert "评判 JSON" in out
    start = out.index("== 评判 JSON ==")
    judgment_json = out[start:].split("\n", 1)[1]
    data = json.loads(judgment_json[: judgment_json.index("\n结论")])
    assert "findings" in data


def test_demo_accepts_custom_trace_path(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    target = tmp_path / "custom" / "t.jsonl"

    with redirect_stdout(io.StringIO()):
        code = demo.main([str(target)])

    assert code == 0
    assert read_trace(target)
