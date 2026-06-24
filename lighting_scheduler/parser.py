"""DWG/DXF parser.

Reads a CAD document with ``ezdxf`` and produces a backend-agnostic
:class:`RawDrawing` that the rest of the pipeline consumes.

DXF is read natively. DWG requires the (free) ODA File Converter; when it is
installed, ``ezdxf.addons.odafc`` is used transparently. Otherwise a clear,
actionable error is raised.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass, field

import ezdxf

from .config import INSUNITS_TO_METERS, Config
from .exceptions import DwgConversionError, InputFileError, ParseError

logger = logging.getLogger(__name__)


@dataclass
class RawPolyline:
    points: list[tuple[float, float]]
    closed: bool
    layer: str


@dataclass
class RawText:
    text: str
    x: float
    y: float
    layer: str


@dataclass
class RawBlock:
    name: str
    x: float
    y: float
    layer: str
    attributes: dict[str, str] = field(default_factory=dict)


@dataclass
class RawDrawing:
    """Backend-agnostic snapshot of the entities we care about."""

    polylines: list[RawPolyline] = field(default_factory=list)
    texts: list[RawText] = field(default_factory=list)
    blocks: list[RawBlock] = field(default_factory=list)
    layers: list[str] = field(default_factory=list)
    units_to_m: float = 1.0
    source_file: str | None = None


class CadParser:
    """Parses DXF/DWG files into a :class:`RawDrawing`."""

    SUPPORTED_EXTENSIONS = (".dxf", ".dwg")

    def __init__(self, config: Config | None = None) -> None:
        self.config = config or Config()

    def parse(self, path: str) -> RawDrawing:
        if not os.path.exists(path):
            raise InputFileError(f"Input file not found: {path}")

        ext = os.path.splitext(path)[1].lower()
        if ext not in self.SUPPORTED_EXTENSIONS:
            raise InputFileError(
                f"Unsupported file type '{ext}'. Expected one of "
                f"{self.SUPPORTED_EXTENSIONS}."
            )

        doc = self._load_document(path, ext)
        raw = self._extract(doc)
        raw.source_file = path
        logger.info(
            "Parsed %s: %d polylines, %d texts, %d blocks, %d layers",
            path,
            len(raw.polylines),
            len(raw.texts),
            len(raw.blocks),
            len(raw.layers),
        )
        return raw

    # ------------------------------------------------------------------
    def _load_document(self, path: str, ext: str):
        if ext == ".dxf":
            try:
                return ezdxf.readfile(path)
            except (OSError, ezdxf.DXFError) as exc:  # type: ignore[attr-defined]
                raise ParseError(f"Failed to read DXF '{path}': {exc}") from exc

        # DWG -> needs ODA File Converter
        try:
            from ezdxf.addons import odafc
        except ImportError as exc:  # pragma: no cover - import guard
            raise DwgConversionError(
                "Reading DWG requires ezdxf's odafc add-on and the ODA File "
                "Converter. Install ODA File Converter or convert the DWG to "
                "DXF first."
            ) from exc

        try:
            return odafc.readfile(path)
        except Exception as exc:  # noqa: BLE001 - odafc raises various types
            raise DwgConversionError(
                f"Failed to convert/read DWG '{path}'. Ensure the ODA File "
                f"Converter is installed and on PATH. Original error: {exc}"
            ) from exc

    # ------------------------------------------------------------------
    def _resolve_units(self, doc) -> float:
        if self.config.units_to_m is not None:
            return self.config.units_to_m
        insunits = int(doc.header.get("$INSUNITS", 0))
        factor = INSUNITS_TO_METERS.get(insunits)
        if factor is None:
            logger.warning("Unknown $INSUNITS=%s; assuming meters", insunits)
            factor = 1.0
        if insunits == 0 and not self.config.assume_unitless_is_m:
            logger.warning("Unitless drawing; coordinates kept as-is")
        return factor

    def _extract(self, doc) -> RawDrawing:
        try:
            msp = doc.modelspace()
        except Exception as exc:  # noqa: BLE001
            raise ParseError(f"Document has no modelspace: {exc}") from exc

        raw = RawDrawing(units_to_m=self._resolve_units(doc))
        raw.layers = [layer.dxf.name for layer in doc.layers]

        for entity in msp:
            dtype = entity.dxftype()
            try:
                if dtype == "LWPOLYLINE":
                    self._add_lwpolyline(entity, raw)
                elif dtype == "POLYLINE":
                    self._add_polyline(entity, raw)
                elif dtype in ("TEXT", "MTEXT"):
                    self._add_text(entity, raw)
                elif dtype == "INSERT":
                    self._add_insert(entity, raw)
            except Exception as exc:  # noqa: BLE001 - skip malformed entities
                logger.debug("Skipping %s entity: %s", dtype, exc)
        return raw

    @staticmethod
    def _add_lwpolyline(entity, raw: RawDrawing) -> None:
        points = [(float(p[0]), float(p[1])) for p in entity.get_points()]
        raw.polylines.append(
            RawPolyline(points=points, closed=bool(entity.closed), layer=entity.dxf.layer)
        )

    @staticmethod
    def _add_polyline(entity, raw: RawDrawing) -> None:
        points = [
            (float(v.dxf.location.x), float(v.dxf.location.y))
            for v in entity.vertices
        ]
        raw.polylines.append(
            RawPolyline(
                points=points,
                closed=bool(entity.is_closed),
                layer=entity.dxf.layer,
            )
        )

    @staticmethod
    def _add_text(entity, raw: RawDrawing) -> None:
        if entity.dxftype() == "MTEXT":
            text = entity.plain_text()
            insert = entity.dxf.insert
        else:
            text = entity.dxf.text
            insert = entity.dxf.insert
        text = (text or "").strip()
        if not text:
            return
        raw.texts.append(
            RawText(text=text, x=float(insert.x), y=float(insert.y), layer=entity.dxf.layer)
        )

    @staticmethod
    def _add_insert(entity, raw: RawDrawing) -> None:
        attribs: dict[str, str] = {}
        for attrib in entity.attribs:
            tag = attrib.dxf.tag
            value = (attrib.dxf.text or "").strip()
            if tag:
                attribs[tag] = value
        insert = entity.dxf.insert
        raw.blocks.append(
            RawBlock(
                name=entity.dxf.name,
                x=float(insert.x),
                y=float(insert.y),
                layer=entity.dxf.layer,
                attributes=attribs,
            )
        )
