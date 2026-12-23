"""Shared test helpers."""
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture
def conn():
    """Read-only connection to the committed database."""
    db = sqlite3.connect(f"{(ROOT / 'database' / 'energy.db').as_uri()}?mode=ro", uri=True)
    yield db
    db.close()


@pytest.fixture
def project_copy(tmp_path):
    """A temporary copy of the project, for code that writes files."""
    for folder in ("data", "database", "notebooks", "utils"):
        shutil.copytree(ROOT / folder, tmp_path / folder, ignore=shutil.ignore_patterns("__pycache__"))
    return tmp_path
