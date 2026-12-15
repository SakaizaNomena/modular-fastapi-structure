import sys

import pytest


@pytest.fixture(autouse=True)
def _use_current_python(monkeypatch):
    monkeypatch.setenv("MODULAR_PYTHON", sys.executable)
