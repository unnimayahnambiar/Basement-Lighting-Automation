from __future__ import annotations

from shapely.geometry import Polygon

from lighting_scheduler.classification import SpaceClassifier
from lighting_scheduler.config import Config
from lighting_scheduler.models import (
    ClassificationMethod,
    RoomType,
    Space,
    SpaceCategory,
)


def _space(area=10.0, **kw):
    side = area**0.5
    poly = Polygon([(0, 0), (side, 0), (side, side), (0, side)])
    return Space(id="01", polygon=poly, units_to_m=1.0, **kw)


def test_text_label_priority_over_layer():
    s = _space(labels=["ELECTRICAL ROOM"], layer="A-PARK")
    SpaceClassifier().classify(s)
    assert s.room_type == RoomType.ELECTRICAL_ROOM
    assert s.category == SpaceCategory.CLOSED_ROOM
    assert s.classification_method == ClassificationMethod.TEXT_LABEL
    assert s.tag == "ELECTRICAL ROOM"


def test_block_used_when_no_text():
    s = _space(block_names=["STORAGE-TAG"], layer="0")
    SpaceClassifier().classify(s)
    assert s.room_type == RoomType.STORAGE_ROOM
    assert s.classification_method == ClassificationMethod.BLOCK


def test_layer_used_when_no_text_or_block():
    s = _space(layer="A-ROOM-SERVICE")
    SpaceClassifier().classify(s)
    assert s.room_type == RoomType.SERVICE_ROOM
    assert s.classification_method == ClassificationMethod.LAYER


def test_parking_is_open_space():
    s = _space(labels=["PARKING AREA A"])
    SpaceClassifier().classify(s)
    assert s.category == SpaceCategory.OPEN_SPACE
    assert s.room_type == RoomType.PARKING


def test_geometry_fallback_large_is_open():
    cfg = Config(open_space_area_threshold_m2=60.0)
    s = _space(area=100.0)
    SpaceClassifier(cfg).classify(s)
    assert s.category == SpaceCategory.OPEN_SPACE
    assert s.classification_method == ClassificationMethod.GEOMETRY


def test_geometry_fallback_small_is_closed():
    cfg = Config(open_space_area_threshold_m2=60.0)
    s = _space(area=10.0)
    SpaceClassifier(cfg).classify(s)
    assert s.category == SpaceCategory.CLOSED_ROOM
    assert s.classification_method == ClassificationMethod.GEOMETRY


def test_circulation_keyword_driveway():
    s = _space(labels=["DRIVEWAY ZONE 1"])
    SpaceClassifier().classify(s)
    assert s.room_type == RoomType.CIRCULATION
    assert s.category == SpaceCategory.OPEN_SPACE
