import importlib.util
import pathlib

import pytest

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "stream-christmas.py"


@pytest.fixture(scope="session")
def xmas():
    spec = importlib.util.spec_from_file_location("xmas", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
