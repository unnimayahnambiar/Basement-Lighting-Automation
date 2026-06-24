# Basement Lighting Schedule Automation

Production-ready Python system that analyses an AutoCAD **DWG/DXF** basement
layout, classifies each space, places lighting fixtures according to engineering
rules, and emits a **lighting schedule** as PDF, CSV and Excel (plus an optional
updated DXF with fixtures inserted).

```
DWG/DXF  ─▶  Parser  ─▶  Geometry  ─▶  Classification  ─▶  Placement  ─▶  Reporting
                                                                          ├─ PDF
                                                                          ├─ CSV
                                                                          ├─ XLSX
                                                                          └─ DXF (optional)
```

---

## 1. Lighting rules implemented

| Rule | Spaces | Fixture | Logic |
|------|--------|---------|-------|
| **1. Closed rooms** | service, storage, utility, electrical | **Wall Mounted Light** | placed along the room perimeter, offset inward |
| **2. Open spaces** | parking, vehicle circulation, open basement | **Suspended Light** | grid placement |
| **3. Spacing** | pathways, parking, open circulation | — | fixtures on a **3 m** grid; count derived from geometry |

Spacing and offsets are configurable (`Config`), and the fixture catalogue is
extensible (add a value to `FixtureType` + a description in `Config`).

---

## 2. Architecture

The system is a linear pipeline of single-responsibility engines. Each engine
is independently unit-testable and depends only on the plain-Python domain
models (`models.py`), never on the CAD library directly (except the parser).

```
lighting_scheduler/
├── models.py          # Domain models: Space, Fixture, ScheduleRow, enums
├── config.py          # All tunables: spacing, unit factors, keyword maps
├── exceptions.py      # Typed exception hierarchy
├── parser.py          # CadParser: DXF (native) / DWG (ODA) -> RawDrawing
├── geometry.py        # GeometryEngine: closed-region detection + placement math
├── classification.py  # SpaceClassifier: text > block > layer > geometry > ML
├── ml_classifier.py   # Optional ML fallback hook (stub + feature extraction)
├── placement.py       # LightingPlanner: applies Rules 1–3
├── reporting.py       # ScheduleBuilder + ReportWriter (PDF/CSV/XLSX/DXF)
├── pipeline.py        # LightingPipeline: orchestrates the whole flow
└── cli.py             # argparse command-line entry point
```

See [`docs/architecture.md`](docs/architecture.md) for the data-flow diagram and
class design.

---

## 3. Installation

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
# or: pip install -e ".[dev]"
```

### DWG support
`ezdxf` reads **DXF** natively. **DWG** requires the free
[ODA File Converter](https://www.opendesign.com/guestfiles/oda_file_converter).
Once installed, `pip install "ezdxf[odafc]"` enables transparent DWG reading.
If unavailable, convert the DWG to DXF first — the rest of the pipeline is
identical.

---

## 4. Usage

### CLI

```bash
# Generate the synthetic sample drawing
python scripts/make_sample_dxf.py

# Run the full pipeline (PDF + CSV + XLSX, plus an updated DXF)
python -m lighting_scheduler.cli samples/basement_sample.dxf --outdir output --dxf

# Override spacing / units
python -m lighting_scheduler.cli plan.dxf -o out --spacing 3.0 --wall-spacing 4.0
python -m lighting_scheduler.cli plan.dxf -o out --units-to-m 0.001   # mm drawing
```

### Library

```python
from lighting_scheduler import Config
from lighting_scheduler.pipeline import LightingPipeline

pipeline = LightingPipeline(Config(open_space_spacing_m=3.0))
schedule, outputs = pipeline.run_and_report(
    "samples/basement_sample.dxf", outdir="output",
    formats=["pdf", "csv", "xlsx"], write_dxf=True,
)
print(schedule.total_fixtures, outputs)
```

### Sample output

| S.No | Description        | Room Tag        | Quantity |
| ---- | ------------------ | --------------- | -------- |
| 1    | Suspended Light    | PARKING AREA A  | 70       |
| 2    | Suspended Light    | DRIVEWAY ZONE 1 | 26       |
| 3    | Wall Mounted Light | SERVICE ROOM 01 | 8        |
| 4    | Wall Mounted Light | ELECTRICAL ROOM | 8        |
| …    | …                  | …               | …        |

---

## 5. Space-classification algorithm

Evidence is consulted in strict priority order; the first match wins and the
method/confidence are recorded on the `Space` for auditability:

1. **Text labels** inside the polygon (e.g. `"ELECTRICAL ROOM"`) — conf 0.95
2. **Block** names / attributes — conf 0.85
3. **Layer** name (e.g. `A-ROOM-ELEC`) — conf 0.75
4. **Geometry heuristic** — large area ⇒ open, small ⇒ closed — conf 0.3–0.4
5. **ML fallback** (`--enable-ml`, only when 1–4 are inconclusive) — conf 0.5

Keyword → room-type maps live in `config.py` and are easy to extend per project.

## 6. Lighting-placement algorithm

* **Open spaces** → `grid_points()` lays a grid at `open_space_spacing_m` (3 m),
  centred in the bounding box so wall margins are even; only points inside the
  polygon are kept. Fixture count = number of interior grid points.
* **Closed rooms** → `perimeter_points()` walks the polygon boundary at
  `wall_fixture_spacing_m`, offsetting each point inward by `wall_offset_m`,
  with a configurable minimum count.

All spacing values are in **meters** and converted to drawing units via the
detected `$INSUNITS` factor (override with `--units-to-m`).

---

## 7. Error handling

A typed hierarchy (`exceptions.py`) makes failures actionable:
`InputFileError`, `DwgConversionError`, `ParseError`, `GeometryError`,
`ClassificationError`, `ReportingError` — all under `LightingSchedulerError`.
Malformed individual entities are skipped (logged at DEBUG) so one bad polyline
never aborts a whole drawing. The CLI converts known errors into a clean
non-zero exit with a message instead of a traceback.

## 8. Testing

```bash
pytest -q          # 29 unit + integration tests
ruff check .       # lint
```

Coverage spans geometry (closed-region detection, unit conversion, grid/
perimeter math), classification (priority order, each room type), placement
(rule selection, spacing, mm drawings), parsing, and a full end-to-end pipeline
run that verifies every output file is produced. Strategy details in
[`docs/architecture.md`](docs/architecture.md#testing-strategy).

## 9. Scalability & extensibility

* **New fixture types** — add to `FixtureType` + a description in `Config`.
* **New room types / keywords** — edit the maps in `config.py` only.
* **New report formats** — add a `write_*` method to `ReportWriter`.
* **Large drawings** — geometry uses Shapely (GEOS); for very dense plans a
  `STRtree` spatial index can replace the linear point-in-polygon scan.
* **Batch / parallel** — the pipeline is stateless per file, so many drawings
  can be processed across processes; the engines hold no global state.
* **ML** — `ml_classifier.py` exposes a `predict()` hook and feature extractor
  ready for a trained model, used only when CAD metadata is inconclusive.

---

## 10. Project layout

```
basement-lighting-automation/
├── lighting_scheduler/      # the package (see Architecture)
├── scripts/make_sample_dxf.py
├── samples/                 # generated sample drawing
├── tests/                   # pytest suite
├── docs/architecture.md
├── requirements*.txt
├── pyproject.toml
└── .github/workflows/ci.yml
```
