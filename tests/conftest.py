"""Shared pytest fixtures."""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from scripts.make_sample_dxf import build  # noqa: E402


@pytest.fixture(scope="session")
def sample_dxf(tmp_path_factory) -> str:
    path = tmp_path_factory.mktemp("cad") / "basement_sample.dxf"
    return build(str(path))
