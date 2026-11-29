"""共享测试夹具。"""

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def story_fixture() -> Path:
    path = REPO_ROOT / "tests" / "fixtures" / "story.json"
    assert path.exists(), f"缺少 fixture: {path}"
    return path
