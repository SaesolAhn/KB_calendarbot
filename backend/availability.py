"""
CalendarBot Availability Finder
Find available time slots for analysts based on their calendar events.
"""
from dataclasses import dataclass
from datetime import datetime, date, time, timedelta
from typing import List, Optional, Tuple
from zoneinfo import ZoneInfo

from backend.database import DatabaseManager, Event
from config import DEFAULT_TIMEZONE


@dataclass
class TimeSlot:
    """Represents an available time slot."""
    start: datetime
    end: datetime
    duration_minutes: int

    def to_dict(self) -> dict:
        return {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "duration_minutes": self.duration_minutes,
            "formatted": self.format_slot(),
        }

    def format_slot(self, lang: str = "en") -> str:
        """Format the slot for display."""
        start_str = self.start.strftime("%a %b %d, %H:%M")
        end_str = self.end.strftime("%H:%M")
        duration_str = f"{self.duration_minutes} min" if self.duration_minutes < 60 else f"{self.duration_minutes // 60} hour{'s' if self.duration_minutes >= 120 else ''}"
        return f"{start_str} - {end_str} ({duration_str})"

    def format_slot_korean(self) -> str:
        """Format the slot for display in Korean."""
        days_kr = ["월", "화", "수", "목", "금", "토", "일"]
        day_idx = self.start.weekday()
        date_str = self.start.strftime(f"%m/%d({days_kr[day_idx]}) %H:%M")
        end_str = self.end.strftime("%H:%M")
        return f"{date_str} - {end_str}"


@dataclass
class BusyBlock:
    """Represents a busy time block from a calendar event."""
    start: datetime
    end: datetime
    summary: str


class AvailabilityFinder:
    """
    Find available time slots for analysts.

    Analyzes all calendars linked to an analyst and finds gaps
    within working hours where meetings can be scheduled.
    """

    def __init__(
        self,
        db: DatabaseManager,
        working_hours: Tuple[int, int] = (7, 18),  # 7 AM - 6 PM
        exclude_weekends: bool = True,
        timezone: str = DEFAULT_TIMEZONE
    ):
        """
        Initialize the availability finder.

        Args:
            db: Database manager instance
            working_hours: Tuple of (start_hour, end_hour) in 24h format
            exclude_weekends: Whether to exclude Saturday and Sunday
            timezone: Timezone for calculations
        """
        self.db = db
        self.work_start_hour = working_hours[0]
        self.work_end_hour = working_hours[1]
        self.exclude_weekends = exclude_weekends
        self.tz = ZoneInfo(timezone)

    def find_free_slots(
        self,
        analyst_name: str,
        duration_minutes: int = 60,
        num_slots: int = 3,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[TimeSlot]:
        """
        Find available time slots for an analyst.

        Args:
            analyst_name: Name of the analyst (partial match supported)
            duration_minutes: Required duration in minutes
            num_slots: Maximum number of slots to return
            start_date: Start date for search (default: today)
            end_date: End date for search (default: +7 days)

        Returns:
            List of available TimeSlot objects, sorted by preference
        """
        # Default date range
        if start_date is None:
            start_date = date.today()
        if end_date is None:
            end_date = start_date + timedelta(days=7)

        # Find the analyst
        analyst = self.db.get_analyst_by_name(analyst_name)
        if not analyst:
            return []

        # Get all events for this analyst in the date range
        start_dt = datetime.combine(start_date, time.min).replace(tzinfo=self.tz)
        end_dt = datetime.combine(end_date, time.max).replace(tzinfo=self.tz)

        events = self.db.get_events_for_analyst(
            analyst.id,
            start_date=start_dt,
            end_date=end_dt
        )

        # Build busy blocks from events
        busy_blocks = self._build_busy_blocks(events)

        # Find free slots
        free_slots = self._find_gaps(
            busy_blocks,
            start_date,
            end_date,
            duration_minutes
        )

        # Score and sort slots (prefer mornings, earlier dates)
        scored_slots = self._score_slots(free_slots)

        # Return top N slots
        return scored_slots[:num_slots]

    def find_mutual_availability(
        self,
        analyst_names: List[str],
        duration_minutes: int = 60,
        num_slots: int = 3,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> List[TimeSlot]:
        """
        Find time slots where all specified analysts are available.

        Args:
            analyst_names: List of analyst names
            duration_minutes: Required duration in minutes
            num_slots: Maximum number of slots to return
            start_date: Start date for search
            end_date: End date for search

        Returns:
            List of mutually available TimeSlot objects
        """
        if not analyst_names:
            return []

        # Default date range
        if start_date is None:
            start_date = date.today()
        if end_date is None:
            end_date = start_date + timedelta(days=7)

        start_dt = datetime.combine(start_date, time.min).replace(tzinfo=self.tz)
        end_dt = datetime.combine(end_date, time.max).replace(tzinfo=self.tz)

        # Collect all busy blocks from all analysts
        all_busy_blocks: List[BusyBlock] = []

        for name in analyst_names:
            analyst = self.db.get_analyst_by_name(name)
            if not analyst:
                continue

            events = self.db.get_events_for_analyst(
                analyst.id,
                start_date=start_dt,
                end_date=end_dt
            )
            all_busy_blocks.extend(self._build_busy_blocks(events))

        # Merge overlapping busy blocks
        merged_blocks = self._merge_busy_blocks(all_busy_blocks)

        # Find gaps
        free_slots = self._find_gaps(
            merged_blocks,
            start_date,
            end_date,
            duration_minutes
        )

        # Score and return
        scored_slots = self._score_slots(free_slots)
        return scored_slots[:num_slots]

    def _build_busy_blocks(self, events: List[Event]) -> List[BusyBlock]:
        """Convert events to busy blocks."""
        blocks = []
        for event in events:
            if event.start_time and event.end_time:
                # Ensure timezone awareness
                start = event.start_time
                end = event.end_time

                if start.tzinfo is None:
                    start = start.replace(tzinfo=self.tz)
                if end.tzinfo is None:
                    end = end.replace(tzinfo=self.tz)

                blocks.append(BusyBlock(
                    start=start,
                    end=end,
                    summary=event.summary or ""
                ))

        # Sort by start time
        blocks.sort(key=lambda b: b.start)
        return blocks

    def _merge_busy_blocks(self, blocks: List[BusyBlock]) -> List[BusyBlock]:
        """Merge overlapping busy blocks."""
        if not blocks:
            return []

        # Sort by start time
        sorted_blocks = sorted(blocks, key=lambda b: b.start)
        merged = [sorted_blocks[0]]

        for block in sorted_blocks[1:]:
            last = merged[-1]
            if block.start <= last.end:
                # Overlapping - extend the last block
                merged[-1] = BusyBlock(
                    start=last.start,
                    end=max(last.end, block.end),
                    summary=f"{last.summary}, {block.summary}"
                )
            else:
                merged.append(block)

        return merged

    def _find_gaps(
        self,
        busy_blocks: List[BusyBlock],
        start_date: date,
        end_date: date,
        min_duration: int
    ) -> List[TimeSlot]:
        """Find gaps in the busy schedule within working hours."""
        free_slots = []

        # Iterate through each day
        current_date = start_date
        while current_date <= end_date:
            # Skip weekends if configured
            if self.exclude_weekends and current_date.weekday() >= 5:
                current_date += timedelta(days=1)
                continue

            # Define working hours for this day
            day_start = datetime.combine(
                current_date,
                time(self.work_start_hour, 0)
            ).replace(tzinfo=self.tz)

            day_end = datetime.combine(
                current_date,
                time(self.work_end_hour, 0)
            ).replace(tzinfo=self.tz)

            # Get busy blocks for this day
            day_blocks = [
                b for b in busy_blocks
                if b.end > day_start and b.start < day_end
            ]

            # Find gaps
            slots_for_day = self._find_gaps_in_day(
                day_start, day_end, day_blocks, min_duration
            )
            free_slots.extend(slots_for_day)

            current_date += timedelta(days=1)

        return free_slots

    def _find_gaps_in_day(
        self,
        day_start: datetime,
        day_end: datetime,
        busy_blocks: List[BusyBlock],
        min_duration: int
    ) -> List[TimeSlot]:
        """Find free slots within a single day."""
        slots = []

        # Sort blocks for this day
        sorted_blocks = sorted(busy_blocks, key=lambda b: b.start)

        # Track the end of the last busy period
        current_time = day_start

        for block in sorted_blocks:
            # Adjust block boundaries to day boundaries
            block_start = max(block.start, day_start)
            block_end = min(block.end, day_end)

            # Check for gap before this block
            if block_start > current_time:
                gap_duration = int((block_start - current_time).total_seconds() / 60)
                if gap_duration >= min_duration:
                    slots.append(TimeSlot(
                        start=current_time,
                        end=block_start,
                        duration_minutes=gap_duration
                    ))

            # Move current time past this block
            current_time = max(current_time, block_end)

        # Check for gap after the last block until day end
        if current_time < day_end:
            gap_duration = int((day_end - current_time).total_seconds() / 60)
            if gap_duration >= min_duration:
                slots.append(TimeSlot(
                    start=current_time,
                    end=day_end,
                    duration_minutes=gap_duration
                ))

        return slots

    def _score_slots(self, slots: List[TimeSlot]) -> List[TimeSlot]:
        """
        Score and sort slots by preference.

        Preferences:
        - Earlier dates preferred
        - Morning slots (before noon) preferred
        - Longer slots preferred (more flexibility)
        """
        def score(slot: TimeSlot) -> Tuple[int, int, int]:
            # Days from today (lower is better)
            days_out = (slot.start.date() - date.today()).days

            # Hour of day (lower is better for mornings)
            hour = slot.start.hour

            # Invert duration (we want longer slots, so negate)
            neg_duration = -slot.duration_minutes

            return (days_out, hour, neg_duration)

        return sorted(slots, key=score)

    def get_analyst_busy_summary(
        self,
        analyst_name: str,
        target_date: Optional[date] = None
    ) -> dict:
        """
        Get a summary of an analyst's busy schedule.

        Args:
            analyst_name: Name of the analyst
            target_date: Date to summarize (default: today)

        Returns:
            Dictionary with meeting count, total hours, etc.
        """
        if target_date is None:
            target_date = date.today()

        analyst = self.db.get_analyst_by_name(analyst_name)
        if not analyst:
            return {"error": "Analyst not found"}

        # Get events for the week
        week_start = target_date - timedelta(days=target_date.weekday())
        week_end = week_start + timedelta(days=6)

        start_dt = datetime.combine(week_start, time.min).replace(tzinfo=self.tz)
        end_dt = datetime.combine(week_end, time.max).replace(tzinfo=self.tz)

        events = self.db.get_events_for_analyst(
            analyst.id,
            start_date=start_dt,
            end_date=end_dt
        )

        # Calculate stats
        total_events = len(events)
        total_minutes = sum(
            (e.end_time - e.start_time).total_seconds() / 60
            for e in events
            if e.end_time and e.start_time
        )

        # Events per day
        events_by_day = {}
        for event in events:
            if event.start_time:
                day = event.start_time.strftime("%A")
                events_by_day[day] = events_by_day.get(day, 0) + 1

        busiest_day = max(events_by_day.items(), key=lambda x: x[1])[0] if events_by_day else None

        return {
            "analyst": analyst.name,
            "week_of": week_start.isoformat(),
            "total_meetings": total_events,
            "total_hours": round(total_minutes / 60, 1),
            "avg_per_day": round(total_events / 5, 1),  # Assuming 5 work days
            "busiest_day": busiest_day,
            "events_by_day": events_by_day,
        }
