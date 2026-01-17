"""
CalendarBot Work-Week Grid Component
Custom timetable-style calendar view matching the reference image.
"""
import streamlit as st
import streamlit.components.v1 as components
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
import json

from config import (
    DEFAULT_START_HOUR, DEFAULT_END_HOUR, NUMBER_OF_WEEKS,
    DEFAULT_WORKING_DAYS, CALENDAR_COLORS
)


def get_korean_weekday(weekday_index: int) -> str:
    """Get Korean weekday character from index (0=Monday)."""
    weekdays = ["월", "화", "수", "목", "금", "토", "일"]
    return weekdays[weekday_index % 7]


def collect_display_days(
    start_date: date,
    num_weeks: int = 3,
    working_days: List[int] = None,
    include_weekends: bool = False
) -> List[date]:
    """
    Collect days to display in the grid.
    
    Args:
        start_date: Starting date (will be adjusted to Monday)
        num_weeks: Number of weeks to display
        working_days: List of weekday indices to include (0=Monday)
        include_weekends: If True, include Sat/Sun
        
    Returns:
        List of dates to display
    """
    if working_days is None:
        working_days = DEFAULT_WORKING_DAYS if not include_weekends else list(range(7))
    
    # Adjust to Monday of the start week
    days_since_monday = start_date.weekday()
    week_start = start_date - timedelta(days=days_since_monday)
    
    days = []
    current = week_start
    for _ in range(num_weeks):
        for i in range(7):
            d = current + timedelta(days=i)
            if d.weekday() in working_days:
                days.append(d)
        current += timedelta(days=7)
    
    return days


def time_to_y_position(dt: datetime, start_hour: int, end_hour: int) -> float:
    """Convert datetime to Y position (0-100 percentage)."""
    total_hours = end_hour - start_hour
    hour_decimal = dt.hour + dt.minute / 60.0 + dt.second / 3600.0
    clamped_hour = max(start_hour, min(end_hour, hour_decimal))
    return ((clamped_hour - start_hour) / total_hours) * 100


def calculate_event_tracks(
    events: List[Dict[str, Any]],
    day: date,
    start_hour: int,
    end_hour: int
) -> List[Tuple[Dict[str, Any], int, int]]:
    """
    Calculate track assignments for overlapping events.
    
    Returns:
        List of tuples (event, track_index, total_tracks)
    """
    # Filter events for this day and time range
    day_events = []
    for event in events:
        event_start = event.get("start_dt")
        event_end = event.get("end_dt")
        
        if not event_start or not event_end:
            continue
        
        # Check if event overlaps with this day
        if event_start.date() <= day <= event_end.date():
            # For timed events, check if within display hours
            if not event.get("allDay", False):
                start_num = event_start.hour + event_start.minute / 60.0
                end_num = event_end.hour + event_end.minute / 60.0
                
                # Skip if entirely outside display range
                if end_num <= start_hour or start_num >= end_hour:
                    continue
            
            day_events.append(event)
    
    if not day_events:
        return []
    
    # Sort by start time
    day_events.sort(key=lambda e: (e.get("allDay", False), e.get("start_dt")))
    
    # Assign tracks using a greedy interval scheduling approach
    tracks = []  # List of lists of (start, end) intervals
    assignments = []
    
    for event in day_events:
        event_start = event.get("start_dt")
        event_end = event.get("end_dt")
        
        if event.get("allDay", False):
            # All-day events span the full day
            start_num = start_hour
            end_num = end_hour
        else:
            start_num = max(start_hour, event_start.hour + event_start.minute / 60.0)
            end_num = min(end_hour, event_end.hour + event_end.minute / 60.0)
        
        # Find a track that doesn't overlap
        assigned_track = -1
        for track_idx, track in enumerate(tracks):
            overlaps = any(start_num < e[1] and end_num > e[0] for e in track)
            if not overlaps:
                assigned_track = track_idx
                track.append((start_num, end_num))
                break
        
        if assigned_track == -1:
            # Create new track
            assigned_track = len(tracks)
            tracks.append([(start_num, end_num)])
        
        assignments.append((event, assigned_track))
    
    # Convert to final format with total track count
    total_tracks = len(tracks)
    return [(event, track_idx, total_tracks) for event, track_idx in assignments]


def render_workweek_grid(
    events: List[Dict[str, Any]],
    display_days: List[date],
    start_hour: int = DEFAULT_START_HOUR,
    end_hour: int = DEFAULT_END_HOUR,
    height: int = 700,
    show_grid_lines: bool = True,
    calendar_colors: Optional[Dict[int, str]] = None,
    calendar_names: Optional[Dict[int, str]] = None,
    on_event_click: bool = True
) -> Optional[Dict[str, Any]]:
    """
    Render a work-week timetable grid.
    
    Args:
        events: List of events with start_dt, end_dt, title, calendar_id, etc.
        display_days: List of dates to display as columns
        start_hour: First hour to display (e.g., 7 for 07:00)
        end_hour: Last hour to display (e.g., 18 for 18:00)
        height: Grid height in pixels
        show_grid_lines: Whether to show horizontal grid lines
        calendar_colors: Dict mapping calendar_id to color
        calendar_names: Dict mapping calendar_id to name
        on_event_click: Enable click events
        
    Returns:
        Event data if an event was clicked
    """
    if calendar_colors is None:
        calendar_colors = {}
    if calendar_names is None:
        calendar_names = {}
    
    # Pre-process events to add datetime objects
    processed_events = []
    for event in events:
        evt = event.copy()
        
        # Parse start time
        start = event.get("start")
        if isinstance(start, str):
            try:
                evt["start_dt"] = datetime.fromisoformat(start.replace("Z", "+00:00"))
            except:
                continue
        elif isinstance(start, datetime):
            evt["start_dt"] = start
        else:
            continue
        
        # Parse end time
        end = event.get("end")
        if isinstance(end, str):
            try:
                evt["end_dt"] = datetime.fromisoformat(end.replace("Z", "+00:00"))
            except:
                evt["end_dt"] = evt["start_dt"] + timedelta(hours=1)
        elif isinstance(end, datetime):
            evt["end_dt"] = end
        else:
            evt["end_dt"] = evt["start_dt"] + timedelta(hours=1)
        
        processed_events.append(evt)
    
    # Calculate week breaks for vertical separators
    week_breaks = []
    for i, day in enumerate(display_days):
        if i > 0 and day.weekday() == 0:  # Monday = start of new week
            week_breaks.append(i)
    
    # Generate time slots
    time_slots = []
    for h in range(start_hour, end_hour + 1):
        for m in [0, 30]:
            if h == end_hour and m > 0:
                break
            time_slots.append(f"{h:02d}:{m:02d}")
    
    # Build events by day
    events_by_day = {}
    for day in display_days:
        track_assignments = calculate_event_tracks(processed_events, day, start_hour, end_hour)
        events_by_day[day.isoformat()] = track_assignments
    
    # Build HTML
    days_json = json.dumps([d.isoformat() for d in display_days])
    events_json = json.dumps({
        day_iso: [
            {
                "id": evt.get("id", ""),
                "title": evt.get("title", "No Title"),
                "start": evt.get("start_dt").isoformat() if evt.get("start_dt") else "",
                "end": evt.get("end_dt").isoformat() if evt.get("end_dt") else "",
                "allDay": evt.get("allDay", False),
                "color": calendar_colors.get(evt.get("extendedProps", {}).get("calendar_id"), "#4A90E2"),
                "calendarName": calendar_names.get(evt.get("extendedProps", {}).get("calendar_id"), ""),
                "calendarId": evt.get("extendedProps", {}).get("calendar_id"),
                "trackIndex": track_idx,
                "totalTracks": total_tracks
            }
            for evt, track_idx, total_tracks in assignments
        ]
        for day_iso, assignments in events_by_day.items()
    })
    
    week_breaks_json = json.dumps(week_breaks)
    
    # Day headers with Korean weekday
    day_headers = []
    for day in display_days:
        day_headers.append({
            "date": day.isoformat(),
            "label": f"{day.strftime('%m-%d')}({get_korean_weekday(day.weekday())})"
        })
    day_headers_json = json.dumps(day_headers)
    
    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            * {{
                box-sizing: border-box;
                margin: 0;
                padding: 0;
            }}
            
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Malgun Gothic', 'Apple SD Gothic Neo', sans-serif;
                background: #fff;
            }}
            
            .grid-container {{
                display: flex;
                flex-direction: column;
                height: {height}px;
                border: 1px solid #000;
                overflow: hidden;
            }}
            
            .header-row {{
                display: flex;
                background: #f8f9fa;
                border-bottom: 2px solid #000;
                flex-shrink: 0;
            }}
            
            .time-label-header {{
                width: 60px;
                min-width: 60px;
                border-right: 1px solid #ccc;
                background: #f0f0f0;
            }}
            
            .day-headers {{
                display: flex;
                flex: 1;
            }}
            
            .day-header {{
                flex: 1;
                text-align: center;
                padding: 8px 4px;
                font-weight: bold;
                font-size: 12px;
                border-right: 1px solid #ccc;
                background: #f8f9fa;
            }}
            
            .day-header.week-start {{
                border-left: 2px solid #000;
            }}
            
            .day-header:last-child {{
                border-right: none;
            }}
            
            .grid-body {{
                display: flex;
                flex: 1;
                overflow-y: auto;
            }}
            
            .time-labels {{
                width: 60px;
                min-width: 60px;
                background: #f8f9fa;
                border-right: 1px solid #ccc;
            }}
            
            .time-label {{
                height: {(height - 40) / len(time_slots)}px;
                min-height: 20px;
                padding: 2px 4px;
                font-size: 10px;
                color: #666;
                text-align: right;
                border-bottom: 1px solid #eee;
            }}
            
            .time-label.hour {{
                border-bottom: 1px solid #ccc;
                font-weight: 500;
            }}
            
            .day-columns {{
                display: flex;
                flex: 1;
                position: relative;
            }}
            
            .day-column {{
                flex: 1;
                position: relative;
                border-right: 1px solid #ddd;
            }}
            
            .day-column.week-start {{
                border-left: 2px solid #000;
            }}
            
            .day-column:last-child {{
                border-right: none;
            }}
            
            .grid-lines {{
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                pointer-events: none;
            }}
            
            .grid-line {{
                position: absolute;
                left: 0;
                right: 0;
                height: 1px;
                background: #eee;
            }}
            
            .grid-line.hour {{
                background: #ccc;
            }}
            
            .grid-line.lunch {{
                background: #000;
                height: 2px;
            }}
            
            .event-block {{
                position: absolute;
                background: #4A90E2;
                border: 1px solid rgba(0,0,0,0.2);
                border-radius: 3px;
                padding: 2px 4px;
                font-size: 9px;
                overflow: hidden;
                cursor: pointer;
                transition: transform 0.1s, box-shadow 0.1s;
                z-index: 1;
            }}
            
            .event-block:hover {{
                transform: scale(1.02);
                box-shadow: 0 2px 8px rgba(0,0,0,0.2);
                z-index: 10;
            }}
            
            .event-title {{
                font-weight: 500;
                color: #000;
                white-space: nowrap;
                overflow: hidden;
                text-overflow: ellipsis;
            }}
            
            .event-time {{
                font-size: 8px;
                color: rgba(0,0,0,0.7);
                margin-top: 1px;
            }}
            
            .event-block.all-day {{
                top: 0 !important;
                bottom: 0 !important;
                height: auto !important;
            }}
            
            /* Tooltip */
            .tooltip {{
                position: fixed;
                background: #1a1a2e;
                color: white;
                padding: 10px 14px;
                border-radius: 6px;
                font-size: 12px;
                max-width: 280px;
                z-index: 1000;
                box-shadow: 0 4px 16px rgba(0,0,0,0.3);
                pointer-events: none;
                opacity: 0;
                transition: opacity 0.15s;
            }}
            
            .tooltip.visible {{
                opacity: 1;
            }}
            
            .tooltip-title {{
                font-weight: 600;
                margin-bottom: 6px;
            }}
            
            .tooltip-time {{
                opacity: 0.85;
                font-size: 11px;
            }}
            
            .tooltip-calendar {{
                opacity: 0.7;
                font-size: 10px;
                margin-top: 4px;
                padding-top: 4px;
                border-top: 1px solid rgba(255,255,255,0.2);
            }}
        </style>
    </head>
    <body>
        <div class="grid-container">
            <div class="header-row">
                <div class="time-label-header"></div>
                <div class="day-headers" id="dayHeaders"></div>
            </div>
            <div class="grid-body">
                <div class="time-labels" id="timeLabels"></div>
                <div class="day-columns" id="dayColumns"></div>
            </div>
        </div>
        <div class="tooltip" id="tooltip"></div>
        
        <script>
            const days = {days_json};
            const dayHeaders = {day_headers_json};
            const eventsByDay = {events_json};
            const weekBreaks = {week_breaks_json};
            const startHour = {start_hour};
            const endHour = {end_hour};
            const totalHours = endHour - startHour;
            
            // Build day headers
            const headersContainer = document.getElementById('dayHeaders');
            dayHeaders.forEach((dh, idx) => {{
                const header = document.createElement('div');
                header.className = 'day-header' + (weekBreaks.includes(idx) ? ' week-start' : '');
                header.textContent = dh.label;
                headersContainer.appendChild(header);
            }});
            
            // Build time labels
            const timeLabelsContainer = document.getElementById('timeLabels');
            for (let h = startHour; h <= endHour; h++) {{
                for (let m of [0, 30]) {{
                    if (h === endHour && m > 0) break;
                    const label = document.createElement('div');
                    label.className = 'time-label' + (m === 0 ? ' hour' : '');
                    label.textContent = m === 0 ? h.toString().padStart(2, '0') + ':00' : '';
                    timeLabelsContainer.appendChild(label);
                }}
            }}
            
            // Build day columns
            const columnsContainer = document.getElementById('dayColumns');
            days.forEach((dayIso, idx) => {{
                const column = document.createElement('div');
                column.className = 'day-column' + (weekBreaks.includes(idx) ? ' week-start' : '');
                
                // Grid lines
                const gridLines = document.createElement('div');
                gridLines.className = 'grid-lines';
                for (let h = startHour; h <= endHour; h++) {{
                    for (let m of [0, 30]) {{
                        if (h === endHour && m > 0) break;
                        const line = document.createElement('div');
                        const hourDecimal = h + m / 60;
                        const yPercent = ((hourDecimal - startHour) / totalHours) * 100;
                        line.className = 'grid-line' + (m === 0 ? ' hour' : '');
                        if ((h === 11 && m === 0) || (h === 13 && m === 0)) {{
                            line.classList.add('lunch');
                        }}
                        line.style.top = yPercent + '%';
                        gridLines.appendChild(line);
                    }}
                }}
                column.appendChild(gridLines);
                
                // Events
                const dayEvents = eventsByDay[dayIso] || [];
                dayEvents.forEach(evt => {{
                    const block = document.createElement('div');
                    block.className = 'event-block' + (evt.allDay ? ' all-day' : '');
                    block.style.backgroundColor = evt.color;
                    
                    // Calculate position
                    const startDt = new Date(evt.start);
                    const endDt = new Date(evt.end);
                    
                    let startNum, endNum;
                    if (evt.allDay) {{
                        startNum = startHour;
                        endNum = endHour;
                    }} else {{
                        startNum = Math.max(startHour, startDt.getHours() + startDt.getMinutes() / 60);
                        endNum = Math.min(endHour, endDt.getHours() + endDt.getMinutes() / 60);
                    }}
                    
                    const topPercent = ((startNum - startHour) / totalHours) * 100;
                    const heightPercent = ((endNum - startNum) / totalHours) * 100;
                    
                    // Track-based horizontal positioning
                    const trackWidth = 100 / evt.totalTracks;
                    const leftPercent = evt.trackIndex * trackWidth + 1;
                    const widthPercent = trackWidth - 2;
                    
                    block.style.top = topPercent + '%';
                    block.style.height = heightPercent + '%';
                    block.style.left = leftPercent + '%';
                    block.style.width = widthPercent + '%';
                    
                    // Content
                    const title = document.createElement('div');
                    title.className = 'event-title';
                    title.textContent = evt.title;
                    block.appendChild(title);
                    
                    if (!evt.allDay) {{
                        const time = document.createElement('div');
                        time.className = 'event-time';
                        time.textContent = startDt.getHours().toString().padStart(2, '0') + ':' + 
                                          startDt.getMinutes().toString().padStart(2, '0');
                        block.appendChild(time);
                    }}
                    
                    // Tooltip events
                    block.addEventListener('mouseenter', (e) => {{
                        const tooltip = document.getElementById('tooltip');
                        let timeStr = evt.allDay ? '종일' : 
                            startDt.getHours().toString().padStart(2, '0') + ':' + 
                            startDt.getMinutes().toString().padStart(2, '0') + ' - ' +
                            endDt.getHours().toString().padStart(2, '0') + ':' + 
                            endDt.getMinutes().toString().padStart(2, '0');
                        
                        tooltip.innerHTML = `
                            <div class="tooltip-title">${{evt.title}}</div>
                            <div class="tooltip-time">${{timeStr}}</div>
                            ${{evt.calendarName ? `<div class="tooltip-calendar">${{evt.calendarName}}</div>` : ''}}
                        `;
                        tooltip.classList.add('visible');
                    }});
                    
                    block.addEventListener('mouseleave', () => {{
                        document.getElementById('tooltip').classList.remove('visible');
                    }});
                    
                    block.addEventListener('mousemove', (e) => {{
                        const tooltip = document.getElementById('tooltip');
                        tooltip.style.left = (e.clientX + 15) + 'px';
                        tooltip.style.top = (e.clientY + 15) + 'px';
                    }});
                    
                    // Click event
                    block.addEventListener('click', () => {{
                        window.parent.postMessage({{
                            type: 'streamlit:setComponentValue',
                            value: {{
                                type: 'eventClick',
                                id: evt.id,
                                title: evt.title,
                                start: evt.start,
                                end: evt.end,
                                calendarId: evt.calendarId,
                                calendarName: evt.calendarName
                            }}
                        }}, '*');
                    }});
                    
                    column.appendChild(block);
                }});
                
                columnsContainer.appendChild(column);
            }});
        </script>
    </body>
    </html>
    """
    
    # Render component
    component_value = components.html(html_content, height=height, scrolling=False)
    
    return component_value


def render_calendar_badge(calendar_name: str, color: str, count: int = None) -> str:
    """Generate HTML for a calendar badge."""
    count_html = f'<span style="margin-left:8px;opacity:0.7;">({count})</span>' if count is not None else ''
    return f'''
        <div style="display:flex;align-items:center;gap:8px;padding:4px 0;">
            <div style="width:12px;height:12px;border-radius:3px;background:{color};"></div>
            <span>{calendar_name}</span>
            {count_html}
        </div>
    '''


def get_events_for_display(
    db,
    calendar_ids: Optional[List[int]] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None
) -> Tuple[List[Dict[str, Any]], Dict[int, str], Dict[int, str]]:
    """
    Get events formatted for the work-week grid display.
    
    Args:
        db: Database manager
        calendar_ids: List of calendar IDs to include (None = all visible)
        start_date: Start of date range
        end_date: End of date range
        
    Returns:
        Tuple of (events_list, calendar_colors_dict, calendar_names_dict)
    """
    all_events = db.get_all_events_with_calendar_info(calendar_ids)
    
    # Build color and name mappings
    calendars = db.get_all_calendars()
    colors = {cal.id: cal.color for cal in calendars}
    names = {cal.id: cal.name for cal in calendars}
    
    # Filter by date range if specified
    if start_date and end_date:
        filtered = []
        for event in all_events:
            start = event.get("start")
            if start:
                try:
                    event_date = datetime.fromisoformat(start.replace("Z", "+00:00")).date()
                    if start_date <= event_date <= end_date:
                        filtered.append(event)
                except:
                    pass
        return filtered, colors, names
    
    return all_events, colors, names
