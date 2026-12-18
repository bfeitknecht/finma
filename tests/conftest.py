import shutil
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).parent.parent / "example"


@pytest.fixture
def ledger_path(tmp_path: Path) -> Path:
    """A writable copy of the example ledger."""
    shutil.copytree(EXAMPLE, tmp_path / "ledger")
    return tmp_path / "ledger" / "main.beancount"
