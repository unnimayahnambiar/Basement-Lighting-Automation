"""Custom exceptions for the lighting scheduler pipeline."""

from __future__ import annotations


class LightingSchedulerError(Exception):
    """Base class for all lighting scheduler errors."""


class InputFileError(LightingSchedulerError):
    """Raised when the input file is missing, unreadable, or unsupported."""


class DwgConversionError(InputFileError):
    """Raised when a DWG file cannot be converted to DXF."""


class ParseError(LightingSchedulerError):
    """Raised when the CAD document cannot be parsed."""


class GeometryError(LightingSchedulerError):
    """Raised when geometry cannot be constructed or is invalid."""


class ClassificationError(LightingSchedulerError):
    """Raised when space classification fails unrecoverably."""


class ReportingError(LightingSchedulerError):
    """Raised when a report cannot be generated."""
