"""
CalendarBot Configuration
Central configuration file for the application.
"""
import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).parent.resolve()
DATA_DIR = BASE_DIR / "data"
UPLOADS_DIR = BASE_DIR / "uploads"
EXPORTS_DIR = BASE_DIR / "exports"

# Ensure directories exist
DATA_DIR.mkdir(exist_ok=True)
UPLOADS_DIR.mkdir(exist_ok=True)
EXPORTS_DIR.mkdir(exist_ok=True)

# Database
DATABASE_PATH = DATA_DIR / "calendarbot.db"
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

# Calendar display settings
DEFAULT_START_HOUR = 7
DEFAULT_END_HOUR = 18
DEFAULT_TIMEZONE = "Asia/Seoul"
NUMBER_OF_WEEKS = 3
DEFAULT_WORKING_DAYS = [0, 1, 2, 3, 4]  # Monday to Friday (0=Monday)

# Calendar Types
CALENDAR_TYPES = [
    {"id": "analyst", "name": "Analyst", "icon": "👤", "color": "#4A90E2"},
    {"id": "client", "name": "Client", "icon": "🏢", "color": "#7ED321"},
    {"id": "internal", "name": "Internal", "icon": "🏠", "color": "#F5A623"},
    {"id": "personal", "name": "Personal", "icon": "🎯", "color": "#9013FE"},
    {"id": "other", "name": "Other", "icon": "📅", "color": "#4A4A4A"},
]

# Color palette for calendars
CALENDAR_COLORS = [
    "#4A90E2",  # Blue
    "#7ED321",  # Green
    "#F5A623",  # Orange
    "#D0021B",  # Red
    "#9013FE",  # Purple
    "#50E3C2",  # Teal
    "#F8E71C",  # Yellow
    "#BD10E0",  # Magenta
    "#4A4A4A",  # Gray
    "#417505",  # Dark Green
    "#E91E63",  # Pink
    "#00BCD4",  # Cyan
    "#FF5722",  # Deep Orange
    "#795548",  # Brown
    "#607D8B",  # Blue Gray
]

# Export settings
A3_WIDTH_INCHES = 16.53
A3_HEIGHT_INCHES = 11.69
EXPORT_DPI = 300

# Font settings for matplotlib export
TIMED_EVENT_TEXT_SIZE = 10
ALL_DAY_EVENT_TEXT_SIZE = 8
TIME_LABEL_FONT_SIZE = 10
DAY_LABEL_FONT_SIZE = 12
TITLE_FONT_SIZE = 16

# Grid layout settings
SPACE_BELOW_DATELABEL = 0.3
DATE_LABEL_AREA_HEIGHT = 0.6
SPACE_BELOW_ALLDAY_BAND = 0.5
ALL_DAY_DISPLAY_HEIGHT = 0.5
MINIMUM_ALL_DAY_BAND_HEIGHT = 0.5
ALL_DAY_BAND_INTERNAL_PADDING_Y = 0.2
TOP_MARGIN_Y = 0.001

# Change status indicators
CHANGE_STATUS = {
    "no_changes": {"label": "No Changes", "color": "#4A4A4A", "icon": "—"},
    "has_changes": {"label": "Has Changes", "color": "#F5A623", "icon": "⚠️"},
    "updated": {"label": "Updated", "color": "#7ED321", "icon": "✓"},
}

# Diff types
DIFF_TYPES = {
    "added": {"label": "Added", "color": "#7ED321", "icon": "➕"},
    "deleted": {"label": "Deleted", "color": "#D0021B", "icon": "➖"},
    "time_changed": {"label": "Time Changed", "color": "#F5A623", "icon": "🕐"},
    "title_changed": {"label": "Title Changed", "color": "#9013FE", "icon": "✏️"},
}