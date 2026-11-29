"""Judgment 校验：证据步引用必须真实存在，字段缺失必须报错。"""

import pytest

from qtgame_lab.judge import Finding, Judgment, build_judgment
from qtgame_lab.trace import StepRecord


def _trace() -> list[StepRecord]:
    return [
        StepRecord(
            step=1,
            observation={"prompt": "门口", "choices": ["推门", "转身"]},
            action="推门",
            reaction="风铃轻响。",
        ),
        StepRecord(
            step=2,
            observation={"prompt": "桌边", "choices": ["坐下", "离开"]},
            action="离开",
            reaction="你走出两步。",
        ),
    ]


def test_validate_passes_for_real_evidence_steps():
    judgment = Judgment(
        findings=[
            Finding(
                issue="选择犹豫",
                attribution="风险偏好保守",
                evidence_steps=[1, 2],
                emotion="紧张",
            )
        ]
    )
    judgment.validate(_trace())  # 不抛即通过


def test_validate_rejects_evidence_step_not_in_trace():
    judgment = Judgment(
        findings=[
            Finding(
                issue="问题",
                attribution="归因",
                evidence_steps=[99],
                emotion="困惑",
            )
        ]
    )
    with pytest.raises(ValueError, match="不存在"):
        judgment.validate(_trace())


def test_validate_rejects_empty_issue():
    judgment = Judgment(
        findings=[
            Finding(issue="  ", attribution="归因", evidence_steps=[1], emotion="困惑")
        ]
    )
    with pytest.raises(ValueError, match="issue"):
        judgment.validate(_trace())


def test_validate_rejects_missing_evidence_steps():
    judgment = Judgment(
        findings=[Finding(issue="问题", attribution="归因", evidence_steps=[], emotion="困惑")]
    )
    with pytest.raises(ValueError, match="evidence_steps"):
        judgment.validate(_trace())


def test_finding_from_dict_rejects_missing_field():
    with pytest.raises(ValueError, match="缺字段"):
        Finding.from_dict({"issue": "问题", "attribution": "归因", "evidence_steps": [1]})


def test_judgment_to_dict_from_dict_roundtrip():
    judgment = Judgment(
        findings=[
            Finding(
                issue="问题",
                attribution="归因",
                evidence_steps=[2],
                emotion="困惑",
            )
        ]
    )
    restored = Judgment.from_dict(judgment.to_dict())
    restored.validate(_trace())
    assert restored.to_dict() == judgment.to_dict()


def test_build_judgment_passes_validate_on_played_trace():
    trace = _trace()
    judgment = build_judgment(trace, completed=True)
    judgment.validate(trace)  # 不抛即通过
