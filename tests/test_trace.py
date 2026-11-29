"""轨迹 JSONL 的追加写与读回。"""

from qtgame_lab.trace import StepRecord, TraceWriter, read_trace


def _records() -> list[StepRecord]:
    return [
        StepRecord(
            step=1,
            observation={"prompt": "雨夜的门口", "choices": ["推门", "转身"]},
            action="推门",
            reaction="风铃轻响。",
        ),
        StepRecord(step=2, observation={"prompt": "窗边", "choices": ["坐下"]}, action="坐下", reaction=""),
    ]


def test_append_then_read_back(tmp_path):
    path = tmp_path / "trace.jsonl"
    writer = TraceWriter(path)
    original = _records()
    for record in original:
        writer.append(record)

    restored = read_trace(path)
    assert [r.to_dict() for r in restored] == [r.to_dict() for r in original]
    assert len(path.read_text(encoding="utf-8").splitlines()) == len(original)


def test_append_is_incremental(tmp_path):
    path = tmp_path / "trace.jsonl"
    writer = TraceWriter(path)
    writer.append(_records()[0])
    assert len(read_trace(path)) == 1
    writer.append(_records()[1])
    assert len(read_trace(path)) == 2


def test_read_missing_file_returns_empty(tmp_path):
    assert read_trace(tmp_path / "absent.jsonl") == []
