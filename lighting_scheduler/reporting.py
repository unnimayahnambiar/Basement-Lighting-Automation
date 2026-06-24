"""Reporting engine.

Aggregates placed fixtures into a lighting schedule and renders it to PDF, CSV
and Excel. Optionally writes an updated DXF with the fixtures inserted.

Schedule table columns (per requirement):

    | Serial Number | Description | Room Tag | Quantity |
"""

from __future__ import annotations

import logging
import os
from collections import OrderedDict

import ezdxf
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from .config import Config
from .exceptions import ReportingError
from .models import Fixture, LightingSchedule, ScheduleRow, Space

logger = logging.getLogger(__name__)

FIXTURE_LAYER = "L-LIGHTING-FIXTURES"


class ScheduleBuilder:
    """Aggregates fixtures into ordered schedule rows."""

    def __init__(self, config: Config | None = None) -> None:
        self.config = config or Config()

    def build(
        self,
        spaces: list[Space],
        fixtures: list[Fixture],
        source_file: str | None = None,
    ) -> LightingSchedule:
        # Group by (room_tag, fixture_type) preserving first-seen order.
        groups: OrderedDict[tuple[str, str], dict] = OrderedDict()
        for fx in fixtures:
            description = self.config.description_for(fx.fixture_type)
            key = (fx.room_tag, description)
            if key not in groups:
                groups[key] = {"count": 0}
            groups[key]["count"] += 1

        rows: list[ScheduleRow] = []
        for serial, ((room_tag, description), data) in enumerate(groups.items(), 1):
            rows.append(
                ScheduleRow(
                    serial=serial,
                    description=description,
                    room_tag=room_tag,
                    quantity=data["count"],
                )
            )

        return LightingSchedule(
            spaces=spaces, fixtures=fixtures, rows=rows, source_file=source_file
        )


class ReportWriter:
    """Renders a :class:`LightingSchedule` to multiple formats."""

    def __init__(self, config: Config | None = None) -> None:
        self.config = config or Config()

    # ------------------------------------------------------------------
    def to_dataframe(self, schedule: LightingSchedule) -> pd.DataFrame:
        return pd.DataFrame(
            [
                {
                    "S.No": r.serial,
                    "Description": r.description,
                    "Room Tag": r.room_tag,
                    "Quantity": r.quantity,
                }
                for r in schedule.rows
            ],
            columns=["S.No", "Description", "Room Tag", "Quantity"],
        )

    def write_csv(self, schedule: LightingSchedule, path: str) -> str:
        self._ensure_dir(path)
        try:
            self.to_dataframe(schedule).to_csv(path, index=False)
        except OSError as exc:
            raise ReportingError(f"Failed to write CSV '{path}': {exc}") from exc
        logger.info("Wrote CSV report: %s", path)
        return path

    def write_excel(self, schedule: LightingSchedule, path: str) -> str:
        self._ensure_dir(path)
        try:
            with pd.ExcelWriter(path, engine="openpyxl") as writer:
                self.to_dataframe(schedule).to_excel(
                    writer, index=False, sheet_name="Lighting Schedule"
                )
        except OSError as exc:
            raise ReportingError(f"Failed to write Excel '{path}': {exc}") from exc
        logger.info("Wrote Excel report: %s", path)
        return path

    def write_pdf(
        self, schedule: LightingSchedule, path: str, title: str = "Lighting Schedule"
    ) -> str:
        self._ensure_dir(path)
        try:
            self._render_pdf(schedule, path, title)
        except Exception as exc:  # noqa: BLE001 - reportlab raises broadly
            raise ReportingError(f"Failed to write PDF '{path}': {exc}") from exc
        logger.info("Wrote PDF report: %s", path)
        return path

    def write_dxf(
        self,
        schedule: LightingSchedule,
        path: str,
        source_file: str | None = None,
        marker_radius_m: float = 0.25,
    ) -> str:
        """Write an updated DXF with fixtures inserted as circles + labels."""
        self._ensure_dir(path)
        try:
            doc = self._load_or_new(source_file)
            self._insert_fixtures(doc, schedule, marker_radius_m)
            doc.saveas(path)
        except Exception as exc:  # noqa: BLE001
            raise ReportingError(f"Failed to write DXF '{path}': {exc}") from exc
        logger.info("Wrote updated DXF: %s", path)
        return path

    # ------------------------------------------------------------------
    def _render_pdf(self, schedule: LightingSchedule, path: str, title: str) -> None:
        doc = SimpleDocTemplate(
            path,
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
        )
        styles = getSampleStyleSheet()
        elements = [Paragraph(title, styles["Title"])]
        if schedule.source_file:
            elements.append(
                Paragraph(
                    f"Source drawing: {os.path.basename(schedule.source_file)}",
                    styles["Normal"],
                )
            )
        elements.append(
            Paragraph(
                f"Total spaces: {len(schedule.spaces)} &nbsp;&nbsp; "
                f"Total fixtures: {schedule.total_fixtures}",
                styles["Normal"],
            )
        )
        elements.append(Spacer(1, 8 * mm))

        header = ["S.No", "Description", "Room Tag", "Quantity"]
        data = [header] + [
            [str(r.serial), r.description, r.room_tag, str(r.quantity)]
            for r in schedule.rows
        ]
        total_qty = sum(r.quantity for r in schedule.rows)
        data.append(["", "", "Total", str(total_qty)])

        table = Table(data, repeatRows=1, hAlign="LEFT")
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3b57")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -2), [colors.white, colors.HexColor("#eef2f6")]),
                    ("ALIGN", (0, 0), (0, -1), "CENTER"),
                    ("ALIGN", (3, 0), (3, -1), "CENTER"),
                    ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                    ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#dce6f0")),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        elements.append(table)
        doc.build(elements)

    def _load_or_new(self, source_file: str | None):
        if source_file and source_file.lower().endswith(".dxf") and os.path.exists(
            source_file
        ):
            return ezdxf.readfile(source_file)
        return ezdxf.new(setup=True)

    def _insert_fixtures(
        self, doc, schedule: LightingSchedule, marker_radius_m: float
    ) -> None:
        if FIXTURE_LAYER not in doc.layers:
            doc.layers.add(FIXTURE_LAYER, color=2)
        msp = doc.modelspace()
        # Convert marker radius from meters to drawing units using the space
        # conversion factor (fixtures inherit their space's units).
        units_to_m = schedule.spaces[0].units_to_m if schedule.spaces else 1.0
        radius = marker_radius_m / (units_to_m or 1.0)
        for fx in schedule.fixtures:
            msp.add_circle(
                (fx.x, fx.y), radius=radius, dxfattribs={"layer": FIXTURE_LAYER}
            )
            msp.add_text(
                fx.fixture_type.value[:1].upper(),
                dxfattribs={"layer": FIXTURE_LAYER, "height": radius},
            ).set_placement((fx.x + radius, fx.y + radius))

    @staticmethod
    def _ensure_dir(path: str) -> None:
        directory = os.path.dirname(os.path.abspath(path))
        os.makedirs(directory, exist_ok=True)
