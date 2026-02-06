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

# Ensure directories exist
DATA_DIR.mkdir(exist_ok=True)
UPLOADS_DIR.mkdir(exist_ok=True)

# Database
DATABASE_PATH = DATA_DIR / "calendarbot.db"
DATABASE_URL = f"sqlite:///{DATABASE_PATH}"

# Calendar display settings
DEFAULT_START_HOUR = 7
DEFAULT_END_HOUR = 18
DEFAULT_TIMEZONE = "Asia/Seoul"
NUMBER_OF_WEEKS = 3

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
]

# PDF Export settings
A3_WIDTH_INCHES = 16.53
A3_HEIGHT_INCHES = 11.69

# Font settings
TIMED_EVENT_TEXT_SIZE = 10
ALL_DAY_EVENT_TEXT_SIZE = 8
TIME_LABEL_FONT_SIZE = 10
DAY_LABEL_FONT_SIZE = 12

# =============================================================================
# Telegram Bot Configuration (v2.0)
# =============================================================================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")

# Comma-separated list of allowed chat IDs (empty = allow all for dev)
TELEGRAM_ALLOWED_CHAT_IDS = os.getenv("TELEGRAM_ALLOWED_CHAT_IDS", "")

# =============================================================================
# Availability Finder Configuration (v2.0)
# =============================================================================
DEFAULT_WORK_START_HOUR = 7   # 7 AM
DEFAULT_WORK_END_HOUR = 18    # 6 PM
DEFAULT_SLOT_DURATION = 60    # 1 hour default
EXCLUDE_WEEKENDS = True

# =============================================================================
# API Configuration (v2.0)
# =============================================================================
API_HOST = os.getenv("API_HOST", "0.0.0.0")
API_PORT = int(os.getenv("API_PORT", "8000"))

