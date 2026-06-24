# Architecture & Design

## 1. Component / data-flow diagram

```
                 ┌──────────────────────────────────────────────────────────┐
                 │                     LightingPipeline                       │
                 │                      (orchestrator)                        │
                 └──────────────────────────────────────────────────────────┘
                                          │
   input.dwg/.dxf                         ▼
        │                       ┌───────────────────┐
        └──────────────────────▶│     CadParser     │  ezdxf (+ ODA for DWG)
                                 │  parser.py        │
                                 └───────────────────┘
                                          │  RawDrawing
                                          │  (polylines, texts, blocks,
                                          │   layers, units_to_m)
                                          ▼
                                 ┌───────────────────┐
                                 │  GeometryEngine   │  shapely
                                 │  geometry.py      │  • closed-region detection
                                 └───────────────────┘  • label/block association
                                          │  list[Space] (polygons + metadata)
                                          ▼
                                 ┌───────────────────┐
                                 │ SpaceClassifier   │  text > block > layer
                                 │ classification.py │  > geometry > ML
                                 └───────────────────┘
                                          │  Space.room_type / category
                                          ▼
                                 ┌───────────────────┐
                                 │ LightingPlanner   │  Rule 1 / 2 / 3
                                 │ placement.py      │  • grid (open)
                                 └───────────────────┘  • perimeter (closed)
                                          │  list[Fixture]
                                          ▼
                                 ┌───────────────────┐
                                 │ ScheduleBuilder + │  aggregate by
                                 │ ReportWriter      │  (room_tag, fixture)
                                 │ reporting.py      │
                                 └───────────────────┘
                                          │
              ┌───────────────┬───────────┼───────────────┬───────────────┐
              ▼               ▼           ▼                ▼               ▼
            PDF             CSV         XLSX          DXF (optional)   LightingSchedule
          reportlab       pandas      openpyxl          ezdxf          (in-memory)
```

## 2. Domain model (class design)

```
FixtureType(Enum)      WALL_MOUNTED | SUSPENDED | …(extensible)
SpaceCategory(Enum)    CLOSED_ROOM | OPEN_SPACE | UNKNOWN
RoomType(Enum)         SERVICE_ROOM | STORAGE_ROOM | UTILITY_ROOM |
                       ELECTRICAL_ROOM | PARKING | CIRCULATION |
                       OPEN_BASEMENT | UNKNOWN
ClassificationMethod   TEXT_LABEL | BLOCK | LAYER | GEOMETRY |
                       MACHINE_LEARNING | DEFAULT

Space                  id, polygon(shapely), tag, room_type, category,
                       layer, labels[], block_names[], classification_method,
                       confidence, units_to_m
                       └─ area_m2, perimeter_m, centroid, display_tag()

Fixture                id, fixture_type, x, y, space_id, room_tag
ScheduleRow            serial, description, room_tag, quantity
LightingSchedule       spaces[], fixtures[], rows[], source_file, total_fixtures
```

### Engine classes

| Class | File | Responsibility |
|-------|------|----------------|
| `CadParser` | parser.py | Read DXF/DWG → `RawDrawing` (units, polylines, texts, blocks) |
| `GeometryEngine` | geometry.py | Build/validate polygons, associate labels, grid & perimeter placement |
| `SpaceClassifier` | classification.py | Assign `RoomType`/`SpaceCategory` by priority |
| `MLClassifier` | ml_classifier.py | Optional fallback; `predict()` + `features()` |
| `LightingPlanner` | placement.py | Apply lighting rules, emit `Fixture`s |
| `ScheduleBuilder` | reporting.py | Aggregate fixtures → ordered `ScheduleRow`s |
| `ReportWriter` | reporting.py | Render PDF/CSV/XLSX/DXF |
| `LightingPipeline` | pipeline.py | Wire everything; `run()` / `run_and_report()` |

## 3. Why this decomposition

* **Backend isolation** — only `parser.py` (and DXF export in `reporting.py`)
  touches `ezdxf`. Swapping CAD libraries means touching one module.
* **Pure domain models** — geometry/classification/placement operate on plain
  dataclasses + shapely, so they are trivially unit-testable without CAD files.
* **Config-driven** — spacing, unit factors, keyword maps and the fixture
  catalogue live in `config.py`; behaviour changes need no code edits.
* **Auditability** — every `Space` records *how* it was classified and with what
  confidence, which is essential in an engineering QA workflow.

## 4. Units handling

Coordinates are kept in native drawing units throughout; conversion to meters
happens only where physically meaningful (areas, spacing). The factor comes from
the DXF `$INSUNITS` header (`config.INSUNITS_TO_METERS`) and can be overridden
via `Config.units_to_m` / `--units-to-m`. This avoids precision loss from
rescaling all geometry.

## 5. Testing strategy

| Level | What | Files |
|-------|------|-------|
| Unit | closed-region detection, unit→m², grid/perimeter math | `test_geometry.py` |
| Unit | classification priority + every room type + geometry fallback | `test_classification.py` |
| Unit | rule selection, 3 m spacing, mm drawings, unique IDs | `test_placement.py` |
| Integration | parse → schedule, aggregation, all report files written | `test_pipeline.py` |

A deterministic synthetic drawing (`scripts/make_sample_dxf.py`) is the fixture,
so tests need no binary assets and run in <1 s. CI (`.github/workflows/ci.yml`)
runs ruff + pytest on Python 3.10–3.12.

Recommended additions for a field deployment: golden-file tests against a few
real anonymised project DXFs, property-based tests (hypothesis) for placement
spacing invariants, and regression tests on fixture counts per drawing.

## 6. Sample execution workflow

```
1. Engineer exports basement plan as DXF (or DWG + ODA converter).
2. Run: python -m lighting_scheduler.cli plan.dxf -o out --dxf
3. Pipeline classifies spaces, places fixtures, writes out/plan_lighting.{pdf,csv,xlsx,dxf}.
4. Engineer reviews the PDF schedule + the marked-up DXF, adjusts Config
   (spacing/keywords) if a project uses non-standard conventions, and re-runs.
```
