"""Optional visualisation of classified spaces and placed fixtures.

Requires matplotlib (not a core dependency):  pip install matplotlib

Usage:
    python scripts/visualize.py samples/basement_sample.dxf --out output/plan.png
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from lighting_scheduler.models import FixtureType, SpaceCategory
from lighting_scheduler.pipeline import LightingPipeline

CATEGORY_COLOR = {
    SpaceCategory.OPEN_SPACE: "#cfe8ff",
    SpaceCategory.CLOSED_ROOM: "#ffe0b3",
    SpaceCategory.UNKNOWN: "#e0e0e0",
}
FIXTURE_STYLE = {
    FixtureType.SUSPENDED: ("o", "#1f77b4", "Suspended"),
    FixtureType.WALL_MOUNTED: ("s", "#d62728", "Wall Mounted"),
}


def main() -> None:
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MplPolygon

    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("--out", default="output/plan.png")
    args = parser.parse_args()

    schedule = LightingPipeline().run(args.input)
    fig, ax = plt.subplots(figsize=(12, 8))

    for space in schedule.spaces:
        xs, ys = space.polygon.exterior.xy
        ax.add_patch(
            MplPolygon(
                list(zip(xs, ys, strict=False)),
                closed=True,
                facecolor=CATEGORY_COLOR.get(space.category, "#e0e0e0"),
                edgecolor="black",
                linewidth=1.2,
                alpha=0.7,
            )
        )
        c = space.centroid
        ax.text(c.x, c.y, space.display_tag(), ha="center", va="center", fontsize=8, weight="bold")

    seen = set()
    for fx in schedule.fixtures:
        marker, color, label = FIXTURE_STYLE[fx.fixture_type]
        ax.scatter(
            fx.x,
            fx.y,
            marker=marker,
            c=color,
            s=28,
            edgecolors="white",
            linewidths=0.4,
            label=label if label not in seen else None,
            zorder=5,
        )
        seen.add(label)

    ax.set_aspect("equal")
    ax.autoscale_view()
    ax.set_title(
        f"Lighting plan — {len(schedule.spaces)} spaces, {schedule.total_fixtures} fixtures"
    )
    ax.legend(loc="upper right")
    fig.tight_layout()
    fig.savefig(args.out, dpi=130)
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
