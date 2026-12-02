from datetime import UTC, datetime

import pytest

from mini_vcs.repository import Repository


@pytest.fixture
def root(tmp_path):
    result = tmp_path / "scratch"
    result.mkdir()
    return result


@pytest.fixture
def repository(root):
    result = Repository(root, clock=lambda: datetime(2026, 12, 1, 12, 0, tzinfo=UTC))
    result.init()
    return result
