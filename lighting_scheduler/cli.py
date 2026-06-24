"""Command-line interface.

Examples
--------
    python -m lighting_scheduler.cli input.dxf --outdir out
    python -m lighting_scheduler.cli plan.dwg --outdir out --formats pdf csv xlsx --dxf
    python -m lighting_scheduler.cli plan.dxf --spacing 3.0 --wall-spacing 4.0
"""

from __future__ import annotations

import argparse
import logging
import sys

from .config import Config
from .exceptions import LightingSchedulerError
from .pipeline import DEFAULT_FORMATS, LightingPipeline


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lighting_scheduler",
        description="Generate a lighting schedule from a basement DWG/DXF.",
    )
    p.add_argument("input", help="Path to the input .dxf or .dwg file")
    p.add_argument("--outdir", "-o", default="output", help="Output directory")
    p.add_argument(
        "--base-name", default=None, help="Base file name for the generated reports"
    )
    p.add_argument(
        "--formats",
        nargs="+",
        default=list(DEFAULT_FORMATS),
        help="Report formats: pdf csv xlsx (default: all three)",
    )
    p.add_argument(
        "--dxf",
        action="store_true",
        help="Also write an updated DXF with fixtures inserted",
    )
    p.add_argument(
        "--spacing",
        type=float,
        default=None,
        help="Open-area fixture spacing in meters (Rule 3, default 3.0)",
    )
    p.add_argument(
        "--wall-spacing",
        type=float,
        default=None,
        help="Wall-mounted fixture spacing in meters (default 4.0)",
    )
    p.add_argument(
        "--units-to-m",
        type=float,
        default=None,
        help="Override drawing-unit -> meter factor (e.g. 0.001 for mm)",
    )
    p.add_argument(
        "--enable-ml",
        action="store_true",
        help="Enable ML classification fallback for unresolved spaces",
    )
    p.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=getattr(logging, args.log_level),
        format="%(levelname)s %(name)s: %(message)s",
    )

    config = Config()
    if args.spacing is not None:
        config.open_space_spacing_m = args.spacing
    if args.wall_spacing is not None:
        config.wall_fixture_spacing_m = args.wall_spacing
    if args.units_to_m is not None:
        config.units_to_m = args.units_to_m
    if args.enable_ml:
        config.enable_ml_fallback = True

    try:
        pipeline = LightingPipeline(config)
        schedule, outputs = pipeline.run_and_report(
            args.input,
            args.outdir,
            base_name=args.base_name,
            formats=args.formats,
            write_dxf=args.dxf,
        )
    except LightingSchedulerError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Detected {len(schedule.spaces)} spaces, {schedule.total_fixtures} fixtures.")
    print("\nLighting schedule:")
    print(f"{'S.No':<5}{'Description':<22}{'Room Tag':<24}{'Qty':>5}")
    print("-" * 56)
    for row in schedule.rows:
        print(
            f"{row.serial:<5}{row.description:<22}{row.room_tag:<24}{row.quantity:>5}"
        )
    print("-" * 56)
    print(f"{'':<51}{sum(r.quantity for r in schedule.rows):>5}")

    print("\nGenerated files:")
    for fmt, path in outputs.items():
        print(f"  {fmt:<5} -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
