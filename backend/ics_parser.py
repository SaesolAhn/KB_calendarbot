"""
CalendarBot ICS Parser
Parses ICS calendar files into structured event data.
Handles recurring events, exceptions, and timezone conversions.
"""
import os
import hashlib
from datetime import datetime, date, time as dt_time, timedelta
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

from icalendar import Calendar, Event as IcalEvent
from dateutil.rrule import rrulestr

from .utils import (
    TARGET_TIMEZONE,
    parse_ical_datetime,
    get_target_timezone,
)


class ICSParser:
    """
    Parser for ICS (iCalendar) files.
    Handles complex scenarios like recurring events, exceptions, and overrides.
    """
    
    def __init__(self, timezone_name: str = "Asia/Seoul"):
        """
        Initialize the ICS parser.
        
        Args:
            timezone_name: Target timezone for event times
        """
        self.target_tz = get_target_timezone(timezone_name)
    
    @staticmethod
    def get_file_hash(file_path: str) -> str:
        """
        Calculate SHA-256 hash of a file.
        
        Args:
            file_path: Path to the file
            
        Returns:
            Hex string of the file hash
        """
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    
    @staticmethod
    def _fast_name_from_path(path: str) -> str:
        """Extract filename without extension."""
        return os.path.splitext(os.path.basename(path))[0]
    
    def parse_file(
        self, 
        file_path: str, 
        start_date: Optional[date] = None,
        end_date: Optional[date] = None
    ) -> Tuple[List[Dict[str, Any]], str]:
        """
        Parse an ICS file into a list of event dictionaries.
        
        Args:
            file_path: Path to the ICS file
            start_date: Optional start date filter
            end_date: Optional end date filter
            
        Returns:
            Tuple of (events_list, calendar_name)
        """
        events_list = []
        calendar_name = "Unknown Calendar"
        
        # Set default date range if not provided
        if start_date is None:
            start_date = date.today()
        if end_date is None:
            end_date = start_date + timedelta(days=90)
        
        # Create window for filtering
        win_start = self.target_tz.localize(
            datetime.combine(start_date, dt_time.min)
        ) - timedelta(days=1)
        win_end = self.target_tz.localize(
            datetime.combine(end_date, dt_time.max)
        ) + timedelta(days=1)
        
        try:
            with open(file_path, "r", encoding="utf-8-sig", errors="replace") as f:
                cal = Calendar.from_ical(f.read())
            
            # Get calendar name
            calendar_name = str(
                cal.get("X-WR-CALNAME", cal.get("NAME", self._fast_name_from_path(file_path)))
            ).strip()
            
            # Separate base events and overrides
            base_components = []
            override_components = []
            override_map = {}
            
            for component in cal.walk():
                if component.name != "VEVENT":
                    continue
                    
                ev = IcalEvent.from_ical(component.to_ical())
                uid = str(ev.get("uid", "")).strip()
                recurid_raw = ev.get("recurrence-id")
                
                if recurid_raw:
                    recurid_dt, _ = parse_ical_datetime(recurid_raw.dt, self.target_tz)
                    if recurid_dt:
                        override_map.setdefault(uid, set()).add(recurid_dt)
                    override_components.append(ev)
                else:
                    base_components.append(ev)
            
            # Process base events (including recurring)
            for event in base_components:
                events = self._process_base_event(
                    event, win_start, win_end, start_date, end_date, override_map
                )
                events_list.extend(events)
            
            # Process override events
            for event in override_components:
                evt = self._process_override_event(event, start_date, end_date)
                if evt:
                    events_list.append(evt)
                    
        except Exception as e:
            import logging
            logging.error(f"ICS parsing failed: {e}")
            return [], calendar_name
        
        # Remove duplicates based on summary, start, and end
        seen = set()
        unique_events = []
        for evt in events_list:
            key = (evt["summary"], evt["start_time"], evt["end_time"])
            if key not in seen:
                seen.add(key)
                unique_events.append(evt)
        
        # Sort by start time
        unique_events.sort(key=lambda x: x["start_time"])
        
        return unique_events, calendar_name
    
    def _process_base_event(
        self,
        event: IcalEvent,
        win_start: datetime,
        win_end: datetime,
        viz_start: date,
        viz_end: date,
        override_map: Dict[str, set]
    ) -> List[Dict[str, Any]]:
        """Process a base (potentially recurring) event."""
        events = []
        
        uid = str(event.get("uid", "")).strip()
        summary = str(event.get("summary", "제목 없음")).strip()
        
        dtstart_raw = event.get("dtstart")
        if not dtstart_raw:
            return events
            
        start_dt, is_all_day = parse_ical_datetime(dtstart_raw.dt, self.target_tz)
        if not start_dt:
            return events
        
        # Get end time
        dtend_raw = event.get("dtend")
        end_dt = None
        if dtend_raw:
            end_dt, _ = parse_ical_datetime(dtend_raw.dt, self.target_tz)
        
        # Calculate duration
        duration = None
        if end_dt:
            duration = end_dt - start_dt
        elif event.get("duration"):
            try:
                duration = event.get("duration").dt
            except:
                pass
        if not duration:
            duration = timedelta(days=1) if is_all_day else timedelta(hours=1)
        if not end_dt:
            end_dt = start_dt + duration
        
        # Get excluded dates
        exdates = set()
        if event.get("exdate"):
            ex_items = event.get("exdate")
            if not isinstance(ex_items, list):
                ex_items = [ex_items]
            for ex in ex_items:
                for exdt in ex.dts:
                    ed, _ = parse_ical_datetime(exdt.dt, self.target_tz)
                    if ed:
                        exdates.add(ed)
        
        # Get occurrences (handle recurring events)
        occs = [start_dt]
        rrule_raw = event.get("rrule")
        if rrule_raw:
            try:
                rule = rrulestr(rrule_raw.to_ical().decode("utf-8"), dtstart=start_dt)
                occs = list(rule.between(win_start, win_end, inc=True))
            except:
                pass
        
        # Process each occurrence
        for occ_start in occs:
            # Skip excluded dates
            if occ_start in exdates:
                continue
            
            # Skip overridden occurrences
            is_overridden = False
            if uid in override_map:
                for ov_dt in override_map[uid]:
                    if ov_dt == occ_start:
                        is_overridden = True
                        break
            if is_overridden:
                continue
            
            # Calculate occurrence end
            if is_all_day:
                occ_end = occ_start + (duration if duration else timedelta(days=1))
            else:
                occ_end = occ_start + duration
            
            # Check if within visualization range
            if not (viz_start <= occ_end.date() and viz_end >= occ_start.date()):
                continue
            
            events.append({
                "uid": uid,
                "summary": summary,
                "start_time": occ_start,
                "end_time": occ_end,
                "is_all_day": is_all_day,
                "start_date": occ_start.date(),
                "end_date": (occ_end - timedelta(days=1)).date() if is_all_day else occ_end.date(),
                "raw_data": {
                    "original_start": start_dt.isoformat(),
                    "is_recurring": rrule_raw is not None,
                }
            })
        
        return events
    
    def _process_override_event(
        self,
        event: IcalEvent,
        viz_start: date,
        viz_end: date
    ) -> Optional[Dict[str, Any]]:
        """Process an override event (modified occurrence of a recurring event)."""
        uid = str(event.get("uid", "")).strip()
        summary = str(event.get("summary", "제목 없음")).strip()
        
        dtstart_raw = event.get("dtstart")
        if not dtstart_raw:
            return None
            
        o_start, is_all_day = parse_ical_datetime(dtstart_raw.dt, self.target_tz)
        if not o_start:
            return None
        
        dtend_raw = event.get("dtend")
        o_end = None
        if dtend_raw:
            o_end, _ = parse_ical_datetime(dtend_raw.dt, self.target_tz)
        
        if not o_end:
            dur = None
            if event.get("duration"):
                try:
                    dur = event.get("duration").dt
                except:
                    pass
            o_end = o_start + (dur if dur else (timedelta(days=1) if is_all_day else timedelta(hours=1)))
        
        # Check if within visualization range
        if not (viz_start <= o_end.date() and viz_end >= o_start.date()):
            return None
        
        return {
            "uid": uid,
            "summary": summary,
            "start_time": o_start,
            "end_time": o_end,
            "is_all_day": is_all_day,
            "start_date": o_start.date(),
            "end_date": (o_end - timedelta(days=1)).date() if is_all_day else o_end.date(),
            "raw_data": {
                "is_override": True,
            }
        }
    
    def parse_file_to_dict_by_uid(self, file_path: str) -> Dict[str, IcalEvent]:
        """
        Parse an ICS file and return events indexed by UID.
        Used for diff comparison.
        
        Args:
            file_path: Path to the ICS file
            
        Returns:
            Dictionary mapping UID to event component
        """
        events = {}
        try:
            with open(file_path, "rb") as f:
                cal = Calendar.from_ical(f.read())
            
            for component in cal.walk("VEVENT"):
                uid = str(component.get("UID", ""))
                if uid:
                    events[uid] = component
        except Exception as e:
            import logging
            logging.error(f"Failed to parse ICS for diff: {e}")
        
        return events

