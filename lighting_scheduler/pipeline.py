"""Pipeline orchestrator.

Wires the engines together:

    parse -> build geometry -> classify -> place -> aggregate -> report
"""

from __future__ import annotations

import logging
import os

from .classification import SpaceClassifier
from .config import Config
from .exceptions import LightingSchedulerError
from .geometry import GeometryEngine
from .ml_classifier import MLClassifier
from .models import LightingSchedule
from .parser import CadParser
from .placement import LightingPlanner
from .reporting import ReportWriter, ScheduleBuilder

logger = logging.getLogger(__name__)

DEFAULT_FORMATS = ("pdf", "csv", "xlsx")


class LightingPipeline:
    def __init__(self, config: Config | None = None) -> None:
        self.config = config or Config()
        self.parser = CadParser(self.config)
        self.geometry = GeometryEngine(self.config)
        self.classifier = SpaceClassifier(
            self.config,
            ml_classifier=MLClassifier() if self.config.enable_ml_fallback else None,
        )
        self.planner = LightingPlanner(self.config, self.geometry)
        self.schedule_builder = ScheduleBuilder(self.config)
        self.report_writer = ReportWriter(self.config)

    # ------------------------------------------------------------------
    def run(self, input_path: str) -> LightingSchedule:
        """Run the analysis and return the lighting schedule (no files)."""
        raw = self.parser.parse(input_path)
        spaces = self.geometry.build_spaces(raw)
        if not spaces:
            logger.warning("No closed spaces detected in %s", input_path)
        self.classifier.classify_all(spaces)
        fixtures = self.planner.place_all(spaces)
        schedule = self.schedule_builder.build(spaces, fixtures, source_file=input_path)
        logger.info(
            "Pipeline complete: %d spaces, %d fixtures, %d schedule rows",
            len(schedule.spaces),
            schedule.total_fixtures,
            len(schedule.rows),
        )
        return schedule

    # ------------------------------------------------------------------
    def generate_reports(
        self,
        schedule: LightingSchedule,
        outdir: str,
        base_name: str = "lighting_schedule",
        formats=DEFAULT_FORMATS,
        write_dxf: bool = False,
    ) -> dict[str, str]:
        os.makedirs(outdir, exist_ok=True)
        outputs: dict[str, str] = {}
        fmts = {f.lower() for f in formats}

        if "pdf" in fmts:
            outputs["pdf"] = self.report_writer.write_pdf(
                schedule, os.path.join(outdir, f"{base_name}.pdf")
            )
        if "csv" in fmts:
            outputs["csv"] = self.report_writer.write_csv(
                schedule, os.path.join(outdir, f"{base_name}.csv")
            )
        if {"xlsx", "excel"} & fmts:
            outputs["xlsx"] = self.report_writer.write_excel(
                schedule, os.path.join(outdir, f"{base_name}.xlsx")
            )
        if write_dxf or "dxf" in fmts:
            outputs["dxf"] = self.report_writer.write_dxf(
                schedule,
                os.path.join(outdir, f"{base_name}.dxf"),
                source_file=schedule.source_file,
            )
        return outputs

    def run_and_report(
        self,
        input_path: str,
        outdir: str,
        base_name: str | None = None,
        formats=DEFAULT_FORMATS,
        write_dxf: bool = False,
    ) -> tuple[LightingSchedule, dict[str, str]]:
        schedule = self.run(input_path)
        if base_name is None:
            base_name = os.path.splitext(os.path.basename(input_path))[0] + "_lighting"
        outputs = self.generate_reports(
            schedule, outdir, base_name=base_name, formats=formats, write_dxf=write_dxf
        )
        return schedule, outputs


def analyze(input_path: str, outdir: str, **kwargs) -> tuple[LightingSchedule, dict]:
    """Convenience one-shot entry point."""
    config = kwargs.pop("config", None) or Config()
    try:
        pipeline = LightingPipeline(config)
        return pipeline.run_and_report(input_path, outdir, **kwargs)
    except LightingSchedulerError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise LightingSchedulerError(f"Unexpected pipeline failure: {exc}") from exc
