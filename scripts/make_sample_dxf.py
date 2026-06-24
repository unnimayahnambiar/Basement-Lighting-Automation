"""Generate a synthetic basement DXF for demos and tests.

Units are meters ($INSUNITS = 6). The drawing contains a mix of open areas
(parking, driveway) and closed rooms (service, electrical, storage, utility),
each labelled with TEXT placed inside its boundary, plus a couple of rooms that
rely on layer names only (no text) to exercise the layer-based classifier.
"""

from __future__ import annotations

import argparse
import os

import ezdxf


def _add_room(msp, x0, y0, x1, y1, layer):
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": layer})
    return ((x0 + x1) / 2.0, (y0 + y1) / 2.0)


def _label(msp, text, x, y, layer="A-ANNO-TEXT", height=0.6):
    t = msp.add_text(text, dxfattribs={"layer": layer, "height": height})
    t.set_placement((x, y))


def build(path: str) -> str:
    doc = ezdxf.new(setup=True)
    doc.header["$INSUNITS"] = 6  # meters
    for layer in (
        "A-PARK",
        "A-DRIVE",
        "A-ROOM-SERVICE",
        "A-ROOM-ELEC",
        "A-ROOM-STORE",
        "A-ROOM-UTIL",
        "A-ANNO-TEXT",
    ):
        if layer not in doc.layers:
            doc.layers.add(layer)
    msp = doc.modelspace()

    # --- Open areas --------------------------------------------------------
    cx, cy = _add_room(msp, 0, 0, 30, 20, "A-PARK")
    _label(msp, "PARKING AREA A", cx - 4, cy)

    cx, cy = _add_room(msp, 0, 21, 40, 27, "A-DRIVE")
    _label(msp, "DRIVEWAY ZONE 1", cx - 4, cy)

    # --- Closed rooms with text labels ------------------------------------
    cx, cy = _add_room(msp, 31, 0, 39, 8, "A-ROOM-SERVICE")
    _label(msp, "SERVICE ROOM 01", cx - 3, cy)

    cx, cy = _add_room(msp, 31, 9, 39, 16, "A-ROOM-ELEC")
    _label(msp, "ELECTRICAL ROOM", cx - 3, cy)

    cx, cy = _add_room(msp, 41, 0, 48, 7, "A-ROOM-STORE")
    _label(msp, "STORAGE ROOM 02", cx - 3, cy)

    # --- Closed room classified by LAYER only (no text) -------------------
    _add_room(msp, 41, 9, 48, 16, "A-ROOM-UTIL")

    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    doc.saveas(path)
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a sample basement DXF")
    parser.add_argument(
        "--out",
        default=os.path.join(
            os.path.dirname(__file__), "..", "samples", "basement_sample.dxf"
        ),
    )
    args = parser.parse_args()
    out = build(args.out)
    print(f"Wrote sample drawing: {os.path.abspath(out)}")


if __name__ == "__main__":
    main()
