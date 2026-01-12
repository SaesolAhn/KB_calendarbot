"""
CalendarBot Diff Engine
Compares two calendar versions and generates structured diff reports.
"""
from datetime import date, datetime
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum

from icalendar import Calendar

from .utils import (
    TARGET_TIMEZONE,
    get_event_start,
    format_time_only,
    parse_ical_datetime,
)
from .ics_parser import ICSParser


class DiffType(Enum):
    """Types of changes detected in calendar diff."""
    ADDED = "added"
    DELETED = "deleted"
    TIME_CHANGED = "time_changed"
    TITLE_CHANGED = "title_changed"


@dataclass
class DiffEntry:
    """Represents a single change between calendar versions."""
    diff_type: DiffType
    event_uid: str
    summary: str
    event_date: date
    start_time: Optional[datetime]
    end_time: Optional[datetime]
    old_summary: Optional[str] = None
    old_start_time: Optional[datetime] = None
    old_end_time: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "diff_type": self.diff_type.value,
            "event_uid": self.event_uid,
            "summary": self.summary,
            "event_date": self.event_date.isoformat() if self.event_date else None,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "old_summary": self.old_summary,
            "old_start_time": self.old_start_time.isoformat() if self.old_start_time else None,
            "old_end_time": self.old_end_time.isoformat() if self.old_end_time else None,
        }
    
    def to_display_text(self) -> str:
        """Generate human-readable description of the change."""
        time_str = format_time_only(self.start_time)
        
        if self.diff_type == DiffType.ADDED:
            return f"[추가] {self.summary} ({time_str})"
        elif self.diff_type == DiffType.DELETED:
            return f"[삭제] {self.summary} ({time_str})"
        elif self.diff_type == DiffType.TIME_CHANGED:
            old_fmt = format_time_only(self.old_start_time)
            new_fmt = format_time_only(self.start_time)
            
            # If date also changed, include date in format
            if self.old_start_time and self.start_time:
                if self.old_start_time.date() != self.start_time.date():
                    old_fmt = self.old_start_time.strftime("%m/%d %H:%M")
                    new_fmt = self.start_time.strftime("%m/%d %H:%M")
            
            return f"[변경] {self.summary} ({old_fmt} → {new_fmt})"
        elif self.diff_type == DiffType.TITLE_CHANGED:
            return f"[제목변경] {self.old_summary} → {self.summary}"
        
        return f"[변경] {self.summary}"


@dataclass
class DiffReport:
    """Complete diff report between two calendar versions."""
    calendar_name: str
    old_file: str
    new_file: str
    diff_date: datetime
    target_start: date
    target_end: date
    entries: List[DiffEntry]
    
    @property
    def added_count(self) -> int:
        return sum(1 for e in self.entries if e.diff_type == DiffType.ADDED)
    
    @property
    def deleted_count(self) -> int:
        return sum(1 for e in self.entries if e.diff_type == DiffType.DELETED)
    
    @property
    def modified_count(self) -> int:
        return sum(1 for e in self.entries if e.diff_type in (DiffType.TIME_CHANGED, DiffType.TITLE_CHANGED))
    
    @property
    def total_changes(self) -> int:
        return len(self.entries)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "calendar_name": self.calendar_name,
            "old_file": self.old_file,
            "new_file": self.new_file,
            "diff_date": self.diff_date.isoformat() if self.diff_date else None,
            "target_start": self.target_start.isoformat() if self.target_start else None,
            "target_end": self.target_end.isoformat() if self.target_end else None,
            "entries": [e.to_dict() for e in self.entries],
            "summary": {
                "added": self.added_count,
                "deleted": self.deleted_count,
                "modified": self.modified_count,
                "total": self.total_changes,
            }
        }
    
    def to_text_lines(self) -> List[str]:
        """
        Generate text representation grouped by date.
        Compatible with original format for display.
        """
        if not self.entries:
            return ["변경사항 없음"]
        
        # Sort entries by date and time
        sorted_entries = sorted(self.entries, key=lambda e: (e.event_date, e.start_time or datetime.min))
        
        lines = []
        last_date = None
        
        for entry in sorted_entries:
            # Add date header when date changes
            if entry.event_date != last_date:
                date_header = entry.event_date.strftime("%m/%d")
                lines.append(date_header)
                last_date = entry.event_date
            
            # Add entry text
            lines.append(entry.to_display_text())
        
        return lines
    
    def get_entries_by_type(self, diff_type: DiffType) -> List[DiffEntry]:
        """Get all entries of a specific type."""
        return [e for e in self.entries if e.diff_type == diff_type]
    
    def get_entries_by_date(self, target_date: date) -> List[DiffEntry]:
        """Get all entries for a specific date."""
        return [e for e in self.entries if e.event_date == target_date]


class DiffEngine:
    """
    Engine for comparing calendar versions and generating diff reports.
    """
    
    def __init__(self):
        """Initialize the diff engine."""
        self.parser = ICSParser()
    
    def compare_files(
        self,
        old_path: str,
        new_path: str,
        target_start: date,
        target_end: date,
        calendar_name: str = "Calendar"
    ) -> DiffReport:
        """
        Compare two ICS files and generate a diff report.
        
        Args:
            old_path: Path to the old/previous ICS file
            new_path: Path to the new/current ICS file
            target_start: Start date for filtering changes
            target_end: End date for filtering changes
            calendar_name: Name to use in the report
            
        Returns:
            DiffReport containing all detected changes
        """
        entries = []
        
        try:
            # Parse both files
            with open(old_path, 'rb') as f:
                cal_old = Calendar.from_ical(f.read())
            with open(new_path, 'rb') as f:
                cal_new = Calendar.from_ical(f.read())
            
            # Index events by UID
            events_old = {str(e.get('UID')): e for e in cal_old.walk('VEVENT')}
            events_new = {str(e.get('UID')): e for e in cal_new.walk('VEVENT')}
            
            # Find added events (in new but not in old)
            added_uids = set(events_new.keys()) - set(events_old.keys())
            for uid in added_uids:
                entry = self._create_entry_for_event(
                    events_new[uid], 
                    DiffType.ADDED, 
                    target_start, 
                    target_end
                )
                if entry:
                    entries.append(entry)
            
            # Find deleted events (in old but not in new)
            deleted_uids = set(events_old.keys()) - set(events_new.keys())
            for uid in deleted_uids:
                entry = self._create_entry_for_event(
                    events_old[uid], 
                    DiffType.DELETED, 
                    target_start, 
                    target_end
                )
                if entry:
                    entries.append(entry)
            
            # Find modified events (in both, but changed)
            common_uids = set(events_new.keys()) & set(events_old.keys())
            for uid in common_uids:
                entry = self._compare_events(
                    events_old[uid],
                    events_new[uid],
                    target_start,
                    target_end
                )
                if entry:
                    entries.append(entry)
                    
        except Exception as e:
            import logging
            logging.error(f"Diff comparison failed: {e}")
        
        # Sort entries by date and time
        entries.sort(key=lambda e: (e.event_date, e.start_time or datetime.min))
        
        return DiffReport(
            calendar_name=calendar_name,
            old_file=old_path,
            new_file=new_path,
            diff_date=datetime.now(),
            target_start=target_start,
            target_end=target_end,
            entries=entries
        )
    
    def _create_entry_for_event(
        self,
        event,
        diff_type: DiffType,
        target_start: date,
        target_end: date
    ) -> Optional[DiffEntry]:
        """Create a diff entry for an added or deleted event."""
        start_dt = get_event_start(event)
        if not start_dt:
            return None
        
        event_date = start_dt.date()
        
        # Check if within target range
        if not (target_start <= event_date <= target_end):
            return None
        
        summary = str(event.get('SUMMARY', '제목없음'))
        uid = str(event.get('UID', ''))
        
        # Get end time
        end_dt = None
        dtend_raw = event.get('DTEND')
        if dtend_raw:
            end_dt, _ = parse_ical_datetime(dtend_raw.dt)
        
        return DiffEntry(
            diff_type=diff_type,
            event_uid=uid,
            summary=summary,
            event_date=event_date,
            start_time=start_dt,
            end_time=end_dt
        )
    
    def _compare_events(
        self,
        old_event,
        new_event,
        target_start: date,
        target_end: date
    ) -> Optional[DiffEntry]:
        """Compare two versions of the same event for changes."""
        old_start = get_event_start(old_event)
        new_start = get_event_start(new_event)
        
        if not new_start:
            return None
        
        event_date = new_start.date()
        
        # Check if within target range
        if not (target_start <= event_date <= target_end):
            return None
        
        old_summary = str(old_event.get('SUMMARY', ''))
        new_summary = str(new_event.get('SUMMARY', ''))
        uid = str(new_event.get('UID', ''))
        
        # Get end times
        old_end = None
        new_end = None
        if old_event.get('DTEND'):
            old_end, _ = parse_ical_datetime(old_event.get('DTEND').dt)
        if new_event.get('DTEND'):
            new_end, _ = parse_ical_datetime(new_event.get('DTEND').dt)
        
        # Check for time change
        if old_start != new_start:
            return DiffEntry(
                diff_type=DiffType.TIME_CHANGED,
                event_uid=uid,
                summary=new_summary,
                event_date=event_date,
                start_time=new_start,
                end_time=new_end,
                old_start_time=old_start,
                old_end_time=old_end
            )
        
        # Check for title change
        if old_summary != new_summary:
            return DiffEntry(
                diff_type=DiffType.TITLE_CHANGED,
                event_uid=uid,
                summary=new_summary,
                event_date=event_date,
                start_time=new_start,
                end_time=new_end,
                old_summary=old_summary
            )
        
        # No changes detected
        return None
    
    def compare_snapshots_from_db(
        self,
        old_snapshot_path: str,
        new_snapshot_path: str,
        target_start: date,
        target_end: date,
        calendar_name: str = "Calendar"
    ) -> DiffReport:
        """
        Compare two snapshot files from the database.
        Wrapper around compare_files for use with database snapshots.
        """
        return self.compare_files(
            old_snapshot_path,
            new_snapshot_path,
            target_start,
            target_end,
            calendar_name
        )

