"""
CalendarBot Utility Functions
Timezone helpers, Korean locale support, and common utilities.
"""
from datetime import datetime, date, time as dt_time
from typing import Optional, Tuple
import pytz

# Default timezone
DEFAULT_TIMEZONE_NAME = "Asia/Seoul"


def get_target_timezone(tzname: str = DEFAULT_TIMEZONE_NAME) -> pytz.BaseTzInfo:
    """
    Get a pytz timezone object, defaulting to Asia/Seoul.
    
    Args:
        tzname: Timezone name string (e.g., 'Asia/Seoul', 'UTC')
        
    Returns:
        pytz timezone object
    """
    try:
        return pytz.timezone(tzname)
    except pytz.UnknownTimeZoneError:
        return pytz.timezone(DEFAULT_TIMEZONE_NAME)


# Pre-initialized target timezone
TARGET_TIMEZONE = get_target_timezone()


def get_korean_weekday(weekday_index: int) -> str:
    """
    Get Korean weekday name from weekday index (0=Monday).
    
    Args:
        weekday_index: 0-6 representing Monday-Sunday
        
    Returns:
        Korean weekday character
    """
    weekdays = ["월", "화", "수", "목", "금", "토", "일"]
    return weekdays[weekday_index % 7]


def format_time_only(dt: Optional[datetime]) -> str:
    """
    Format a datetime to time-only string (HH:MM).
    
    Args:
        dt: datetime object or None
        
    Returns:
        Formatted time string or "종일" for all-day events
    """
    if isinstance(dt, datetime):
        return dt.strftime("%H:%M")
    return "종일"


def format_date_korean(d: date) -> str:
    """
    Format a date with Korean weekday.
    
    Args:
        d: date object
        
    Returns:
        Formatted string like "01-15(월)"
    """
    return f"{d.strftime('%m-%d')}({get_korean_weekday(d.weekday())})"


def parse_ical_datetime(
    ical_dt, 
    default_tz: pytz.BaseTzInfo = TARGET_TIMEZONE
) -> Tuple[Optional[datetime], bool]:
    """
    Parse an iCalendar datetime value to a timezone-aware datetime.
    
    Args:
        ical_dt: The datetime value from icalendar (can be date or datetime)
        default_tz: Default timezone if none specified
        
    Returns:
        Tuple of (datetime, is_all_day)
    """
    if isinstance(ical_dt, date) and not isinstance(ical_dt, datetime):
        # All-day event (date only)
        dt_start = default_tz.localize(datetime.combine(ical_dt, dt_time.min))
        return dt_start, True
    elif isinstance(ical_dt, datetime):
        obj = ical_dt
        if obj.tzinfo is None:
            obj = default_tz.localize(obj)
        else:
            obj = obj.astimezone(default_tz)
        return obj, False
    return None, False


def time_to_numerical(dt_obj: Optional[datetime]) -> Optional[float]:
    """
    Convert datetime to numerical hour value for plotting.
    
    Args:
        dt_obj: datetime object
        
    Returns:
        Float representing hour (e.g., 14.5 for 14:30)
    """
    if dt_obj is None:
        return None
    local = dt_obj.astimezone(TARGET_TIMEZONE)
    return local.hour + local.minute / 60.0 + local.second / 3600.0


def get_event_start(evt, target_tz: pytz.BaseTzInfo = TARGET_TIMEZONE) -> Optional[datetime]:
    """
    Extract and normalize the start datetime from an iCalendar event.
    
    Args:
        evt: iCalendar event component
        target_tz: Target timezone for conversion
        
    Returns:
        Timezone-aware datetime or None
    """
    if not evt:
        return None
    dt_raw = evt.get('DTSTART')
    if not dt_raw:
        return None
    dt = dt_raw.dt
    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            dt = target_tz.localize(dt)
        else:
            dt = dt.astimezone(target_tz)
    elif isinstance(dt, date):
        dt = target_tz.localize(datetime.combine(dt, dt_time.min))
    return dt


def sanitize_filename(name: str) -> str:
    """
    Sanitize a string for use as a filename.
    
    Args:
        name: Original string
        
    Returns:
        Sanitized string safe for filenames
    """
    return "".join(c for c in name if c.isalnum() or c in (' ', '-', '_')).strip()

