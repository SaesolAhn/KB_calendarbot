"""
CalendarBot Backend Package
Contains core logic for ICS parsing, diff engine, database operations, and PDF export.
"""
from .database import DatabaseManager, Calendar, Event, Snapshot
from .ics_parser import ICSParser
from .diff_engine import DiffEngine, DiffType, DiffEntry, DiffReport
from .pdf_exporter import PDFExporter, generate_calendar_pdf, generate_diff_pdf
from .utils import (
    get_korean_weekday,
    get_target_timezone,
    format_time_only,
    format_date_korean,
    parse_ical_datetime,
    time_to_numerical,
    get_event_start,
    sanitize_filename,
    TARGET_TIMEZONE,
)

__all__ = [
    # Database
    "DatabaseManager",
    "Calendar",
    "Event", 
    "Snapshot",
    # Parser
    "ICSParser",
    # Diff Engine
    "DiffEngine",
    "DiffType",
    "DiffEntry",
    "DiffReport",
    # PDF Export
    "PDFExporter",
    "generate_calendar_pdf",
    "generate_diff_pdf",
    # Utilities
    "get_korean_weekday",
    "get_target_timezone",
    "format_time_only",
    "format_date_korean",
    "parse_ical_datetime",
    "time_to_numerical",
    "get_event_start",
    "sanitize_filename",
    "TARGET_TIMEZONE",
]
