"""
CalendarBot Matplotlib Exporter
Generates high-fidelity calendar images matching the reference timetable style.
Ported and adapted from CALENDARBOT_v8.py.
"""
import os
import io
import logging
from datetime import datetime, date, time as dt_time, timedelta
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

import matplotlib
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import matplotlib.font_manager as fm

from config import (
    A3_WIDTH_INCHES, A3_HEIGHT_INCHES, EXPORT_DPI,
    DEFAULT_START_HOUR, DEFAULT_END_HOUR, NUMBER_OF_WEEKS,
    TIMED_EVENT_TEXT_SIZE, ALL_DAY_EVENT_TEXT_SIZE,
    TIME_LABEL_FONT_SIZE, DAY_LABEL_FONT_SIZE, TITLE_FONT_SIZE,
    SPACE_BELOW_DATELABEL, DATE_LABEL_AREA_HEIGHT,
    SPACE_BELOW_ALLDAY_BAND, ALL_DAY_DISPLAY_HEIGHT,
    MINIMUM_ALL_DAY_BAND_HEIGHT, ALL_DAY_BAND_INTERNAL_PADDING_Y,
    TOP_MARGIN_Y, EXPORTS_DIR
)

logging.getLogger('fontTools').setLevel(logging.WARNING)
logging.getLogger('matplotlib').setLevel(logging.WARNING)


def get_korean_font():
    """Get an available Korean font."""
    priority = ['NanumGothic', 'Malgun Gothic', 'AppleGothic', 'Apple SD Gothic Neo', 'Arial Unicode MS']
    available = {f.name for f in fm.fontManager.ttflist}
    for name in priority:
        if name in available:
            return name
    return 'sans-serif'


# Set up matplotlib for Korean text
plt.rcParams['font.family'] = get_korean_font()
plt.rcParams['axes.unicode_minus'] = False


def get_korean_weekday(weekday_index: int) -> str:
    """Get Korean weekday character from index (0=Monday)."""
    return ["월", "화", "수", "목", "금", "토", "일"][weekday_index % 7]


def time_to_numerical(dt_obj: datetime) -> float:
    """Convert datetime to numerical hour value."""
    if dt_obj is None:
        return 0
    return dt_obj.hour + dt_obj.minute / 60.0 + dt_obj.second / 3600.0


def collect_display_days(start_date: date, num_weeks: int = 3, include_weekends: bool = False) -> List[date]:
    """Collect working days for display."""
    days_since_monday = start_date.weekday()
    week_start = start_date - timedelta(days=days_since_monday)
    
    days = []
    current = week_start
    for _ in range(num_weeks):
        for i in range(7):
            d = current + timedelta(days=i)
            if include_weekends or d.weekday() < 5:
                days.append(d)
        current += timedelta(days=7)
    
    return days


def _get_renderer(fig):
    """Get matplotlib renderer."""
    try:
        return fig.canvas.get_renderer()
    except:
        fig.canvas.draw()
        return fig.canvas.get_renderer()


def wrap_to_pixel_width(ax, text: str, max_width_px: float, fontsize: int) -> str:
    """Wrap text to fit within pixel width."""
    words = text.split()
    lines, cur = [], ""
    rend = _get_renderer(ax.figure)
    
    while words:
        trial = (cur + " " + words[0]).strip() if cur else words[0]
        t = ax.text(0, 0, trial, fontsize=fontsize)
        bb = t.get_window_extent(renderer=rend)
        t.remove()
        
        if bb.width <= max_width_px:
            cur = trial
            words.pop(0)
        else:
            if cur:
                lines.append(cur)
                cur = ""
            else:
                # Word too long, truncate
                lines.append(trial[:max(1, int(len(trial) * max_width_px / max(bb.width, 1)))] + "...")
                words.pop(0)
    
    if cur:
        lines.append(cur)
    
    return "\n".join(lines)


def autosize_text_in_box(ax, rect_patch, text: str, max_font: int = 12, min_font: int = 6) -> Tuple[int, str]:
    """Auto-size text to fit within a rectangle."""
    fig = ax.figure
    rend = _get_renderer(fig)
    
    try:
        (x0, y0) = rect_patch.get_xy()
    except AttributeError:
        bbox = rect_patch.get_bbox()
        x0, y0 = bbox.x0, bbox.y0
    
    w, h = rect_patch.get_width(), rect_patch.get_height()
    p0 = ax.transData.transform((x0, y0))
    p1 = ax.transData.transform((x0 + w, y0 + h))
    box_w_px = abs(p1[0] - p0[0]) * 0.96
    box_h_px = abs(p1[1] - p0[1]) * 0.92
    
    best = None
    fs = max_font
    
    while fs >= min_font:
        wrapped = wrap_to_pixel_width(ax, text, box_w_px, fs)
        tmp = ax.text(0, 0, wrapped, fontsize=fs)
        bb = tmp.get_window_extent(renderer=rend)
        tmp.remove()
        
        if bb.height <= box_h_px:
            best = (fs, wrapped)
            break
        fs -= 1
    
    if best is None:
        best = (min_font, text)
    
    return best


def create_calendar_visualization(
    events: List[Dict[str, Any]],
    display_days: List[date],
    calendar_name: str = "Calendar",
    start_hour: int = DEFAULT_START_HOUR,
    end_hour: int = DEFAULT_END_HOUR,
    change_logs: Optional[List[str]] = None,
    calendar_colors: Optional[Dict[int, str]] = None,
    show_calendar_badge: bool = True
) -> Tuple[plt.Figure, plt.Axes]:
    """
    Create a matplotlib calendar visualization matching the reference image.
    
    Args:
        events: List of event dictionaries with start_time, end_time, summary, etc.
        display_days: List of dates to display
        calendar_name: Name to show in title
        start_hour: First hour to display
        end_hour: Last hour to display
        change_logs: Optional list of change log lines
        calendar_colors: Optional dict mapping calendar_id to color
        show_calendar_badge: Whether to show calendar name badge
        
    Returns:
        Tuple of (figure, axes)
    """
    if not display_days:
        raise ValueError("No display days provided")
    
    if calendar_colors is None:
        calendar_colors = {}
    
    # Separate all-day and timed events
    all_day_events = []
    timed_events = []
    
    for event in events:
        if event.get("is_all_day", False):
            all_day_events.append(event)
        else:
            timed_events.append(event)
    
    # Calculate all-day band height
    daily_all_day_counts = {d: 0 for d in display_days}
    for event in all_day_events:
        start_date = event.get("start_date")
        end_date = event.get("end_date", start_date)
        if start_date and end_date:
            for d in display_days:
                if start_date <= d <= end_date:
                    daily_all_day_counts[d] += 1
    
    max_all_day = max(daily_all_day_counts.values()) if daily_all_day_counts else 0
    content_h = max_all_day * ALL_DAY_DISPLAY_HEIGHT
    all_day_band_h = max(content_h + ALL_DAY_BAND_INTERNAL_PADDING_Y, MINIMUM_ALL_DAY_BAND_HEIGHT)
    
    # Vertical anchors
    timed_top_y = start_hour
    date_label_text_y = timed_top_y - SPACE_BELOW_DATELABEL - (DATE_LABEL_AREA_HEIGHT / 2)
    date_label_area_top_y = timed_top_y - SPACE_BELOW_DATELABEL
    all_day_bottom_y = date_label_area_top_y - SPACE_BELOW_ALLDAY_BAND
    all_day_top_y = all_day_bottom_y - (all_day_band_h * 0.25)
    y_axis_top_limit = all_day_top_y - TOP_MARGIN_Y
    
    # Create figure
    fig, ax = plt.subplots()
    fig.set_size_inches(A3_WIDTH_INCHES, A3_HEIGHT_INCHES)
    ax.set_xlim(-0.5, len(display_days) - 0.5)
    ax.set_ylim(end_hour, y_axis_top_limit)
    
    # Day to X mapping
    day_to_x = {d: i for i, d in enumerate(display_days)}
    
    # Y-axis ticks (30-minute intervals)
    hour_ticks = [h + i * 0.5 for h in range(start_hour, end_hour) for i in range(2)]
    if end_hour not in hour_ticks:
        hour_ticks.append(end_hour)
    hour_ticks.sort()
    
    ax.set_yticks(hour_ticks)
    ax.set_yticklabels([f"{int(t):02}:{int((t - int(t)) * 60):02}" for t in hour_ticks], fontsize=TIME_LABEL_FONT_SIZE + 2)
    ax.set_ylabel("시간", fontsize=13)
    ax.yaxis.tick_left()
    ax.yaxis.set_label_position("left")
    
    # Vertical grid lines (bold after Friday = week separator)
    for i in range(len(display_days) + 1):
        is_week_end = i > 0 and display_days[i - 1].weekday() == 4
        color = 'black' if is_week_end else 'lightgray'
        lw = 2.0 if is_week_end else 1.0
        ax.plot([i - 0.5, i - 0.5], [y_axis_top_limit, end_hour], color=color, linewidth=lw, zorder=0.5)
    
    # Horizontal grid lines
    for t in hour_ticks:
        is_lunch = t in (11.0, 13.0)
        lw = 2.0 if is_lunch else 0.5
        color = 'black' if is_lunch else 'lightgray'
        ax.axhline(t, color=color, linewidth=lw, zorder=0)
    
    ax.axhline(timed_top_y, color='black', linewidth=1.0, zorder=1)
    ax.axhline(all_day_bottom_y, color='black', linewidth=1.0, zorder=1)
    
    # Day labels
    for idx, day in enumerate(display_days):
        label = day.strftime("%m-%d") + f"({get_korean_weekday(day.weekday())})"
        ax.text(idx, date_label_text_y, label, ha='center', va='center', fontsize=DAY_LABEL_FONT_SIZE, fontweight='bold')
    
    # Track assignments for overlapping events
    tracks_per_day = {d: [] for d in display_days}
    pad_x = 0.05
    
    # Sort timed events by start time
    timed_events.sort(key=lambda e: e.get("start_time", datetime.min))
    
    # Render timed events
    for event in timed_events:
        start_dt = event.get("start_time")
        end_dt = event.get("end_time")
        
        if not start_dt or not end_dt:
            continue
        
        d = start_dt.date() if isinstance(start_dt, datetime) else start_dt
        if d not in day_to_x:
            continue
        
        idx = day_to_x[d]
        
        start_num = max(time_to_numerical(start_dt), start_hour)
        end_num = min(time_to_numerical(end_dt), end_hour)
        
        if end_num <= start_num:
            continue
        
        # Track assignment
        day_tracks = tracks_per_day[d]
        assigned = -1
        
        for t_idx, intervals in enumerate(day_tracks):
            if not any(start_num < e and end_num > s for (s, e) in intervals):
                assigned = t_idx
                intervals.append((start_num, end_num))
                break
        
        if assigned == -1:
            assigned = len(day_tracks)
            day_tracks.append([(start_num, end_num)])
        
        tracks_per_day[d] = day_tracks
        
        # Calculate position
        cur_tracks = len(tracks_per_day[d])
        track_w = 1.0 / cur_tracks if cur_tracks else 1.0
        x_st = idx - 0.5 + (assigned * track_w) + pad_x
        h = end_num - start_num
        
        # Get color
        cal_id = event.get("calendar_id")
        color = calendar_colors.get(cal_id, "#4A90E2")
        
        # Check if "available" event (outline only)
        summary = str(event.get("summary", ""))
        is_avail = "가능" in summary
        
        # Create rectangle
        rect = patches.FancyBboxPatch(
            (x_st, start_num), track_w - 2 * pad_x, h,
            boxstyle="round,pad=0.02",
            facecolor="none" if is_avail else color,
            edgecolor=color if is_avail else "#000000",
            linewidth=1.8 if is_avail else 1.2,
            alpha=0.85,
            mutation_scale=0.1
        )
        ax.add_patch(rect)
        
        # Clipping indicators
        if start_num < start_hour:
            ax.text(x_st + (track_w - 2 * pad_x) / 2, start_num + 0.05, "▲", ha='center', va='bottom', fontsize=TIMED_EVENT_TEXT_SIZE)
        if end_num > end_hour:
            ax.text(x_st + (track_w - 2 * pad_x) / 2, start_num + h - 0.05, "▼", ha='center', va='top', fontsize=TIMED_EVENT_TEXT_SIZE)
        
        # Event text
        if is_avail:
            raw_label = summary.strip()
        else:
            time_str = start_dt.strftime('%H:%M') if isinstance(start_dt, datetime) else ""
            raw_label = f"{summary}\n{time_str}"
        
        fs, fitted = autosize_text_in_box(ax, rect, raw_label, max_font=10 if not is_avail else 8, min_font=6)
        txt_y = start_num + h * 0.15 if is_avail else start_num + h / 2
        txt = ax.text(x_st + (track_w - 2 * pad_x) / 2, txt_y, fitted, ha='center', va='center', fontsize=fs, color='black')
        txt.set_clip_path(rect)
    
    # Render all-day events
    all_day_stack = {d: 0 for d in display_days}
    all_day_events.sort(key=lambda e: (e.get("start_date", date.min), e.get("end_date", date.min)))
    
    for event in all_day_events:
        start_date = event.get("start_date")
        end_date = event.get("end_date", start_date)
        
        if not start_date:
            continue
        
        span = [d for d in display_days if start_date <= d <= end_date]
        
        for d in span:
            idx = day_to_x[d]
            stack = all_day_stack[d]
            total = max(daily_all_day_counts[d], 1)
            tw = 1.0 / total
            x_st = idx - 0.5 + (stack * tw) + pad_x
            
            cal_id = event.get("calendar_id")
            color = calendar_colors.get(cal_id, "#4A90E2")
            
            rect = patches.FancyBboxPatch(
                (x_st, start_hour), tw - 2 * pad_x, end_hour - start_hour,
                boxstyle="round,pad=0.02",
                facecolor=color,
                edgecolor="#000000",
                linewidth=1.2,
                alpha=0.85,
                mutation_scale=0.1
            )
            ax.add_patch(rect)
            
            ax.text(x_st + (tw - 2 * pad_x) / 2, start_hour + (end_hour - start_hour) - 0.05, "▼", ha='center', va='top', fontsize=TIMED_EVENT_TEXT_SIZE)
            
            summary = str(event.get("summary", ""))
            fs, fitted = autosize_text_in_box(ax, rect, summary, max_font=10, min_font=6)
            txt = ax.text(x_st + (tw - 2 * pad_x) / 2, start_hour + (end_hour - start_hour) / 2, fitted, ha='center', va='center', fontsize=fs, color='black')
            txt.set_clip_path(rect)
            
            all_day_stack[d] += 1
    
    # Title
    date_range_str = f"{display_days[0].strftime('%Y-%m-%d')} ~ {display_days[-1].strftime('%Y-%m-%d')}"
    title = f"{calendar_name}\n{date_range_str} 주간 일정 ({start_hour:02d}:00 - {end_hour:02d}:00)"
    plt.title(title, fontsize=TITLE_FONT_SIZE, fontweight='bold', pad=40)
    
    # Calendar badge
    if show_calendar_badge:
        ax.text(-0.48, y_axis_top_limit + 0.1, f"캘린더: {calendar_name}", fontsize=10, va='bottom', ha='left',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='white', edgecolor='gray', alpha=0.9))
    
    # Change logs
    if change_logs:
        base_text_list = ["변경 내역", "-" * 20]
        overlay_text_list = [" ", " "]
        
        count = 0
        for line in change_logs:
            if count >= 20:
                base_text_list.append("...더보기")
                overlay_text_list.append(" ")
                break
            
            if line.startswith("[") or line.startswith("변경사항 없음"):
                base_text_list.append(line)
                overlay_text_list.append(" ")
            else:
                base_text_list.append(" ")
                overlay_text_list.append(line)
            count += 1
        
        full_text_str = "\n".join(base_text_list)
        overlay_text_str = "\n".join(overlay_text_list)
        
        ax.text(0.75, 1.02, full_text_str, transform=ax.transAxes, fontsize=9,
                color='yellow', fontweight='bold', va='bottom', ha='left',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='black', alpha=0.7, edgecolor='none'),
                zorder=998)
        
        ax.text(0.75, 1.02, overlay_text_str, transform=ax.transAxes, fontsize=9,
                color='#FF8C00', fontweight='bold', va='bottom', ha='left',
                zorder=999)
    
    # Clean up axes
    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.9])
    ax.set_xticks([])
    ax.tick_params(axis='x', which='both', bottom=False, top=False, labelbottom=False)
    
    return fig, ax


def export_calendar_image(
    events: List[Dict[str, Any]],
    display_days: List[date],
    calendar_name: str = "Calendar",
    output_path: Optional[str] = None,
    format: str = "jpg",
    start_hour: int = DEFAULT_START_HOUR,
    end_hour: int = DEFAULT_END_HOUR,
    change_logs: Optional[List[str]] = None,
    calendar_colors: Optional[Dict[int, str]] = None,
    dpi: int = EXPORT_DPI
) -> bytes:
    """
    Export calendar to image file.
    
    Args:
        events: List of events
        display_days: Days to display
        calendar_name: Calendar name for title
        output_path: Optional path to save file
        format: Output format (jpg, pdf, png)
        start_hour: Start hour
        end_hour: End hour
        change_logs: Optional change log lines
        calendar_colors: Optional calendar color mapping
        dpi: Output DPI
        
    Returns:
        Image bytes
    """
    fig, ax = create_calendar_visualization(
        events=events,
        display_days=display_days,
        calendar_name=calendar_name,
        start_hour=start_hour,
        end_hour=end_hour,
        change_logs=change_logs,
        calendar_colors=calendar_colors
    )
    
    # Save to buffer
    buffer = io.BytesIO()
    plt.savefig(buffer, format=format, dpi=dpi, bbox_inches='tight')
    buffer.seek(0)
    image_bytes = buffer.getvalue()
    buffer.close()
    
    # Save to file if path provided
    if output_path:
        os.makedirs(os.path.dirname(output_path) or '.', exist_ok=True)
        with open(output_path, 'wb') as f:
            f.write(image_bytes)
    
    plt.close(fig)
    
    return image_bytes


def export_from_database(
    db,
    calendar_ids: Optional[List[int]] = None,
    start_date: Optional[date] = None,
    num_weeks: int = NUMBER_OF_WEEKS,
    format: str = "jpg",
    include_changes: bool = True,
    output_path: Optional[str] = None
) -> bytes:
    """
    Export calendars from database to image.
    
    Args:
        db: Database manager
        calendar_ids: List of calendar IDs to include (None = all visible)
        start_date: Start date (default = today)
        num_weeks: Number of weeks
        format: Output format
        include_changes: Include change log
        output_path: Optional output path
        
    Returns:
        Image bytes
    """
    from backend.database import DatabaseManager
    
    if start_date is None:
        start_date = date.today()
    
    # Get settings
    settings = db.get_user_settings()
    start_hour = settings.working_hours_start
    end_hour = settings.working_hours_end
    
    # Collect display days
    display_days = collect_display_days(start_date, num_weeks, include_weekends=settings.show_weekends)
    
    # Get calendars
    if calendar_ids:
        calendars = [db.get_calendar(cid) for cid in calendar_ids]
        calendars = [c for c in calendars if c is not None]
    else:
        calendars = [c for c in db.get_all_calendars() if c.visible]
    
    if not calendars:
        raise ValueError("No calendars to export")
    
    # Build calendar name
    if len(calendars) == 1:
        calendar_name = calendars[0].name
    else:
        calendar_name = f"{len(calendars)} Calendars"
    
    # Collect events
    events = []
    calendar_colors = {}
    
    for cal in calendars:
        calendar_colors[cal.id] = cal.color
        
        cal_events = db.get_events_for_calendar(cal.id)
        for event in cal_events:
            events.append({
                "summary": event.summary,
                "start_time": event.start_time,
                "end_time": event.end_time,
                "start_date": event.start_time.date() if event.start_time else None,
                "end_date": event.end_time.date() if event.end_time else None,
                "is_all_day": event.is_all_day,
                "calendar_id": cal.id
            })
    
    # Get change logs if requested
    change_logs = None
    if include_changes and len(calendars) == 1:
        diff_summary = db.get_latest_diff_summary(calendars[0].id)
        if diff_summary:
            import json
            details = json.loads(diff_summary.change_details) if diff_summary.change_details else []
            change_logs = []
            for detail in details[:20]:
                diff_type = detail.get("diff_type", "")
                summary = detail.get("summary", "")
                event_date = detail.get("event_date", "")
                
                if diff_type == "added":
                    change_logs.append(f"[추가] {summary}")
                elif diff_type == "deleted":
                    change_logs.append(f"[삭제] {summary}")
                elif diff_type in ("time_changed", "title_changed"):
                    change_logs.append(f"[변경] {summary}")
    
    # Generate output path if not provided
    if output_path is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = "".join(c for c in calendar_name if c.isalnum() or c in " -_")[:50]
        output_path = str(EXPORTS_DIR / f"{safe_name}_{timestamp}.{format}")
    
    return export_calendar_image(
        events=events,
        display_days=display_days,
        calendar_name=calendar_name,
        output_path=output_path,
        format=format,
        start_hour=start_hour,
        end_hour=end_hour,
        change_logs=change_logs,
        calendar_colors=calendar_colors
    )
