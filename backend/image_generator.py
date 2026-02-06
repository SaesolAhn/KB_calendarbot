"""
CalendarBot Image Generator
Generate calendar images (PNG) for Telegram and other uses.
Uses matplotlib for simple, reliable image generation.
"""
import io
from datetime import date, datetime, time, timedelta
from typing import List, Optional, Tuple
from zoneinfo import ZoneInfo

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np

from backend.database import DatabaseManager, Event, Calendar
from config import DEFAULT_TIMEZONE, CALENDAR_COLORS


class CalendarImageGenerator:
    """
    Generate calendar images for analysts.

    Creates week view images showing events color-coded by calendar,
    with optional highlighting of available time slots.
    """

    def __init__(
        self,
        db: DatabaseManager,
        working_hours: Tuple[int, int] = (7, 18),
        timezone: str = DEFAULT_TIMEZONE
    ):
        """
        Initialize the image generator.

        Args:
            db: Database manager instance
            working_hours: Tuple of (start_hour, end_hour)
            timezone: Timezone for display
        """
        self.db = db
        self.work_start = working_hours[0]
        self.work_end = working_hours[1]
        self.tz = ZoneInfo(timezone)

        # Colors
        self.bg_color = "#FFFFFF"
        self.grid_color = "#E0E0E0"
        self.text_color = "#333333"
        self.today_color = "#E3F2FD"
        self.header_color = "#1a1a2e"

    def generate_week_view(
        self,
        analyst_id: int,
        analyst_name: str,
        center_date: Optional[date] = None,
        highlight_slots: Optional[List] = None,
        show_weekends: bool = False
    ) -> bytes:
        """
        Generate a week view calendar image.

        Args:
            analyst_id: ID of the analyst
            analyst_name: Name of the analyst (for title)
            center_date: Center date for the week (default: today)
            highlight_slots: Optional list of TimeSlot objects to highlight
            show_weekends: Whether to include Saturday/Sunday

        Returns:
            PNG image as bytes
        """
        if center_date is None:
            center_date = date.today()

        # Calculate week boundaries (Monday to Friday/Sunday)
        week_start = center_date - timedelta(days=center_date.weekday())
        num_days = 7 if show_weekends else 5
        week_end = week_start + timedelta(days=num_days - 1)

        # Get events for this analyst in the date range
        start_dt = datetime.combine(week_start, time.min).replace(tzinfo=self.tz)
        end_dt = datetime.combine(week_end, time.max).replace(tzinfo=self.tz)

        events = self.db.get_events_for_analyst(
            analyst_id,
            start_date=start_dt,
            end_date=end_dt
        )

        # Get calendar colors
        calendars = self.db.get_calendars_for_analyst(analyst_id)
        calendar_colors = {cal.id: cal.color for cal in calendars}

        # Create figure
        fig, ax = self._create_week_grid(
            week_start,
            num_days,
            analyst_name
        )

        # Plot events
        self._plot_events(ax, events, week_start, num_days, calendar_colors)

        # Highlight available slots if provided
        if highlight_slots:
            self._highlight_slots(ax, highlight_slots, week_start, num_days)

        # Highlight today
        self._highlight_today(ax, week_start, num_days)

        # Add legend
        self._add_legend(ax, calendars)

        # Convert to bytes
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150, bbox_inches='tight',
                    facecolor=self.bg_color, edgecolor='none')
        plt.close(fig)
        buf.seek(0)

        return buf.read()

    def _create_week_grid(
        self,
        week_start: date,
        num_days: int,
        title: str
    ) -> Tuple[plt.Figure, plt.Axes]:
        """Create the base week grid."""
        # Figure size
        fig_width = 2.5 * num_days
        fig_height = 10

        fig, ax = plt.subplots(figsize=(fig_width, fig_height))
        ax.set_facecolor(self.bg_color)

        # Hours on y-axis (inverted so morning is at top)
        hours = list(range(self.work_start, self.work_end + 1))
        num_hours = len(hours) - 1

        # Set axis limits
        ax.set_xlim(0, num_days)
        ax.set_ylim(num_hours, 0)  # Inverted

        # Draw grid
        for i in range(num_days + 1):
            ax.axvline(x=i, color=self.grid_color, linewidth=1)

        for i in range(num_hours + 1):
            ax.axhline(y=i, color=self.grid_color, linewidth=0.5)

        # Day headers
        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        for i in range(num_days):
            day = week_start + timedelta(days=i)
            day_name = day_names[day.weekday()]
            header_text = f"{day_name}\n{day.strftime('%m/%d')}"

            ax.text(
                i + 0.5, -0.3, header_text,
                ha='center', va='bottom',
                fontsize=10, fontweight='bold',
                color=self.text_color
            )

        # Hour labels
        for i, hour in enumerate(hours[:-1]):
            ax.text(
                -0.1, i + 0.5, f"{hour:02d}:00",
                ha='right', va='center',
                fontsize=8, color=self.text_color
            )

        # Title
        ax.set_title(
            f"📅 {title}'s Schedule\n{week_start.strftime('%B %d')} - {(week_start + timedelta(days=num_days-1)).strftime('%B %d, %Y')}",
            fontsize=14, fontweight='bold', pad=20,
            color=self.header_color
        )

        # Remove axis spines
        for spine in ax.spines.values():
            spine.set_visible(False)

        ax.set_xticks([])
        ax.set_yticks([])

        return fig, ax

    def _plot_events(
        self,
        ax: plt.Axes,
        events: List[Event],
        week_start: date,
        num_days: int,
        calendar_colors: dict
    ):
        """Plot events on the grid."""
        for event in events:
            if not event.start_time or not event.end_time:
                continue

            # Ensure timezone awareness
            start = event.start_time
            end = event.end_time

            if start.tzinfo is None:
                start = start.replace(tzinfo=self.tz)
            if end.tzinfo is None:
                end = end.replace(tzinfo=self.tz)

            # Skip all-day events for now (could add a separate band)
            if event.is_all_day:
                continue

            # Calculate position
            day_offset = (start.date() - week_start).days

            if day_offset < 0 or day_offset >= num_days:
                continue

            # Calculate y position (hours from work_start)
            start_hour = start.hour + start.minute / 60.0 - self.work_start
            end_hour = end.hour + end.minute / 60.0 - self.work_start

            # Clamp to visible range
            start_hour = max(0, start_hour)
            end_hour = min(self.work_end - self.work_start, end_hour)

            if end_hour <= start_hour:
                continue

            # Get color
            color = calendar_colors.get(event.calendar_id, CALENDAR_COLORS[0])

            # Draw event rectangle
            rect = FancyBboxPatch(
                (day_offset + 0.05, start_hour),
                0.9, end_hour - start_hour,
                boxstyle="round,pad=0.02,rounding_size=0.1",
                facecolor=color,
                edgecolor='white',
                linewidth=1,
                alpha=0.85
            )
            ax.add_patch(rect)

            # Add event text (truncate if needed)
            event_title = event.summary or "No Title"
            if len(event_title) > 20:
                event_title = event_title[:18] + "..."

            # Only add text if event is tall enough
            if end_hour - start_hour > 0.4:
                ax.text(
                    day_offset + 0.5, start_hour + 0.15,
                    event_title,
                    ha='center', va='top',
                    fontsize=7, color='white',
                    fontweight='bold',
                    wrap=True
                )

                # Add time
                time_str = start.strftime("%H:%M")
                ax.text(
                    day_offset + 0.5, start_hour + (end_hour - start_hour) - 0.1,
                    time_str,
                    ha='center', va='bottom',
                    fontsize=6, color='white',
                    alpha=0.9
                )

    def _highlight_slots(
        self,
        ax: plt.Axes,
        slots: List,
        week_start: date,
        num_days: int
    ):
        """Highlight available time slots in green."""
        for slot in slots:
            start = slot.start
            end = slot.end

            day_offset = (start.date() - week_start).days

            if day_offset < 0 or day_offset >= num_days:
                continue

            start_hour = start.hour + start.minute / 60.0 - self.work_start
            end_hour = end.hour + end.minute / 60.0 - self.work_start

            start_hour = max(0, start_hour)
            end_hour = min(self.work_end - self.work_start, end_hour)

            if end_hour <= start_hour:
                continue

            # Draw green highlight
            rect = FancyBboxPatch(
                (day_offset + 0.05, start_hour),
                0.9, end_hour - start_hour,
                boxstyle="round,pad=0.02,rounding_size=0.1",
                facecolor='#4CAF50',
                edgecolor='#2E7D32',
                linewidth=2,
                alpha=0.3,
                linestyle='--'
            )
            ax.add_patch(rect)

    def _highlight_today(
        self,
        ax: plt.Axes,
        week_start: date,
        num_days: int
    ):
        """Highlight today's column."""
        today = date.today()
        day_offset = (today - week_start).days

        if 0 <= day_offset < num_days:
            rect = mpatches.Rectangle(
                (day_offset, 0),
                1, self.work_end - self.work_start,
                facecolor=self.today_color,
                alpha=0.3,
                zorder=-1
            )
            ax.add_patch(rect)

    def _add_legend(
        self,
        ax: plt.Axes,
        calendars: List[Calendar]
    ):
        """Add a legend showing calendar colors."""
        if not calendars:
            return

        legend_patches = []
        for cal in calendars[:5]:  # Limit to 5 calendars
            patch = mpatches.Patch(
                facecolor=cal.color,
                edgecolor='white',
                label=cal.name[:20]  # Truncate long names
            )
            legend_patches.append(patch)

        if legend_patches:
            ax.legend(
                handles=legend_patches,
                loc='upper left',
                bbox_to_anchor=(1.02, 1),
                fontsize=8,
                frameon=True,
                fancybox=True,
                shadow=False
            )

    def generate_day_view(
        self,
        analyst_id: int,
        analyst_name: str,
        target_date: Optional[date] = None
    ) -> bytes:
        """
        Generate a single day view calendar image.

        Args:
            analyst_id: ID of the analyst
            analyst_name: Name of the analyst
            target_date: Date to display (default: today)

        Returns:
            PNG image as bytes
        """
        if target_date is None:
            target_date = date.today()

        # Get events for this day
        start_dt = datetime.combine(target_date, time.min).replace(tzinfo=self.tz)
        end_dt = datetime.combine(target_date, time.max).replace(tzinfo=self.tz)

        events = self.db.get_events_for_analyst(
            analyst_id,
            start_date=start_dt,
            end_date=end_dt
        )

        calendars = self.db.get_calendars_for_analyst(analyst_id)
        calendar_colors = {cal.id: cal.color for cal in calendars}

        # Create figure (single column)
        fig, ax = plt.subplots(figsize=(4, 10))
        ax.set_facecolor(self.bg_color)

        hours = list(range(self.work_start, self.work_end + 1))
        num_hours = len(hours) - 1

        ax.set_xlim(0, 1)
        ax.set_ylim(num_hours, 0)

        # Grid
        for i in range(num_hours + 1):
            ax.axhline(y=i, color=self.grid_color, linewidth=0.5)

        # Hour labels
        for i, hour in enumerate(hours[:-1]):
            ax.text(
                -0.05, i + 0.5, f"{hour:02d}:00",
                ha='right', va='center',
                fontsize=9, color=self.text_color
            )

        # Plot events
        self._plot_events(ax, events, target_date, 1, calendar_colors)

        # Title
        day_names = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        ax.set_title(
            f"📅 {analyst_name}\n{day_names[target_date.weekday()]}, {target_date.strftime('%B %d, %Y')}",
            fontsize=12, fontweight='bold', pad=15,
            color=self.header_color
        )

        for spine in ax.spines.values():
            spine.set_visible(False)
        ax.set_xticks([])
        ax.set_yticks([])

        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=150, bbox_inches='tight',
                    facecolor=self.bg_color, edgecolor='none')
        plt.close(fig)
        buf.seek(0)

        return buf.read()
