from __future__ import annotations

import os

import pytest

from lighting_scheduler.config import Config
from lighting_scheduler.exceptions import InputFileError
from lighting_scheduler.models import FixtureType, RoomType, SpaceCategory
from lighting_scheduler.parser import CadParser
from lighting_scheduler.pipeline import LightingPipeline
from lighting_scheduler.reporting import ReportWriter


def test_parser_reads_sample(sample_dxf):
    raw = CadParser().parse(sample_dxf)
    assert len(raw.polylines) >= 6
    assert len(raw.texts) >= 5
    assert raw.units_to_m == 1.0  # meters


def test_parser_rejects_missing_file():
    with pytest.raises(InputFileError):
        CadParser().parse("/no/such/file.dxf")


def test_parser_rejects_unsupported_extension(tmp_path):
    bad = tmp_path / "x.txt"
    bad.write_text("nope")
    with pytest.raises(InputFileError):
        CadParser().parse(str(bad))


def test_end_to_end_schedule(sample_dxf):
    schedule = LightingPipeline().run(sample_dxf)
    assert len(schedule.spaces) == 6
    assert schedule.total_fixtures > 0

    assert any(s.room_type == RoomType.PARKING for s in schedule.spaces)
    assert any(s.room_type == RoomType.ELECTRICAL_ROOM for s in schedule.spaces)

    # Open spaces -> suspended; closed -> wall mounted.
    for fx in schedule.fixtures:
        space = next(s for s in schedule.spaces if s.id == fx.space_id)
        if space.category == SpaceCategory.OPEN_SPACE:
            assert fx.fixture_type == FixtureType.SUSPENDED
        else:
            assert fx.fixture_type == FixtureType.WALL_MOUNTED


def test_schedule_rows_aggregate_quantities(sample_dxf):
    schedule = LightingPipeline().run(sample_dxf)
    total_from_rows = sum(r.quantity for r in schedule.rows)
    assert total_from_rows == schedule.total_fixtures
    assert [r.serial for r in schedule.rows] == list(range(1, len(schedule.rows) + 1))


def test_reports_written(sample_dxf, tmp_path):
    pipeline = LightingPipeline()
    schedule, outputs = pipeline.run_and_report(
        sample_dxf, str(tmp_path), formats=["pdf", "csv", "xlsx"], write_dxf=True
    )
    for key in ("pdf", "csv", "xlsx", "dxf"):
        assert os.path.exists(outputs[key])
        assert os.path.getsize(outputs[key]) > 0


def test_dataframe_columns(sample_dxf):
    schedule = LightingPipeline().run(sample_dxf)
    df = ReportWriter().to_dataframe(schedule)
    assert list(df.columns) == ["S.No", "Description", "Room Tag", "Quantity"]


def test_custom_spacing_increases_fixture_count(sample_dxf):
    base = LightingPipeline(Config(open_space_spacing_m=3.0)).run(sample_dxf)
    dense = LightingPipeline(Config(open_space_spacing_m=1.5)).run(sample_dxf)
    assert dense.total_fixtures > base.total_fixtures
