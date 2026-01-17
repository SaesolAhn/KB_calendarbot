"""
CalendarBot Analyst Overview Page
Multi-analyst view with change tracking and comparison modes.
"""
import streamlit as st
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional, Tuple
import json

from backend.database import DatabaseManager, CALENDAR_TYPES
from frontend.components.workweek_grid import (
    render_workweek_grid,
    collect_display_days,
    get_korean_weekday
)
from config import (
    DEFAULT_START_HOUR, DEFAULT_END_HOUR, NUMBER_OF_WEEKS,
    CALENDAR_TYPES as CONFIG_CALENDAR_TYPES, DIFF_TYPES
)


def get_type_info(type_id: str) -> dict:
    """Get calendar type info by ID."""
    for t in CONFIG_CALENDAR_TYPES:
        if t["id"] == type_id:
            return t
    return {"id": "other", "name": "Other", "icon": "calendar", "color": "#4A4A4A"}


def render_overview_page(db: DatabaseManager):
    """
    Render the analyst overview page.
    
    Args:
        db: Database manager instance
    """
    st.markdown("""
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; font-size: 2rem; font-weight: 600;">Analyst Overview</h1>
        <p style="margin: 0.5rem 0 0 0; color: #666;">
            Monitor multiple calendars and track changes since last review
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Get overview state
    overview_state = db.get_overview_state()
    
    # Get all analyst-type calendars (or all calendars if none are analyst type)
    all_calendars = db.get_all_calendars()
    analyst_calendars = [c for c in all_calendars if c.calendar_type == "analyst"]
    if not analyst_calendars:
        analyst_calendars = all_calendars
    
    if not analyst_calendars:
        st.info("No calendars available. Import calendars using the sidebar.")
        return
    
    # Controls row
    render_overview_controls(db, analyst_calendars, overview_state)
    
    st.divider()
    
    # Main content area
    col1, col2 = st.columns([0.25, 0.75])
    
    with col1:
        render_analyst_list(db, analyst_calendars, overview_state)
    
    with col2:
        render_overview_grid(db, analyst_calendars, overview_state)


def render_overview_controls(db: DatabaseManager, calendars: List, overview_state):
    """Render the overview control panel."""
    col1, col2, col3, col4 = st.columns([0.25, 0.25, 0.25, 0.25])
    
    with col1:
        # Date range - use app launch date as default
        app_launch_date = st.session_state.get("app_launch_date", date.today())
        start_date = st.date_input(
            "Start Date",
            value=st.session_state.get("overview_start_date", app_launch_date),
            key="overview_start"
        )
        st.session_state.overview_start_date = start_date
    
    with col2:
        # Number of weeks
        num_weeks = st.selectbox(
            "Weeks",
            options=[1, 2, 3, 4],
            index=st.session_state.get("overview_weeks", 3) - 1,
            key="overview_weeks_select"
        )
        st.session_state.overview_weeks = num_weeks
    
    with col3:
        # Display mode
        mode_options = {"overlay": "Overlay", "lanes": "Lanes"}
        current_mode = st.session_state.get("overview_mode", overview_state.display_mode)
        
        display_mode = st.selectbox(
            "Display Mode",
            options=list(mode_options.keys()),
            format_func=lambda x: mode_options[x],
            index=list(mode_options.keys()).index(current_mode) if current_mode in mode_options else 0,
            key="overview_mode_select"
        )
        st.session_state.overview_mode = display_mode
    
    with col4:
        # Change filter
        change_options = {"all": "All Events", "new": "New Only", "modified": "Modified Only", "deleted": "Deleted Only"}
        current_filter = st.session_state.get("overview_change_filter", "all")
        current_index = list(change_options.keys()).index(current_filter) if current_filter in change_options else 0
        change_filter = st.selectbox(
            "Show Changes",
            options=list(change_options.keys()),
            format_func=lambda x: change_options[x],
            index=current_index,
            key="overview_change_filter"
        )
    
    # Second row: Mark as reviewed button and last checked info
    col1, col2 = st.columns([0.7, 0.3])
    
    with col1:
        if overview_state.last_checked_at:
            last_checked_str = overview_state.last_checked_at.strftime("%Y-%m-%d %H:%M")
            st.caption(f"Last reviewed: {last_checked_str}")
        else:
            st.caption("Never reviewed")
    
    with col2:
        if st.button("Mark All as Reviewed", type="primary", use_container_width=True, key="mark_reviewed"):
            db.mark_overview_as_reviewed()
            st.success("Marked as reviewed!")
            st.rerun()


def render_analyst_list(db: DatabaseManager, calendars: List, overview_state):
    """Render the analyst list panel."""
    st.markdown("### Analysts")
    
    # Select/deselect all
    col1, col2 = st.columns(2)
    with col1:
        if st.button("All", use_container_width=True, key="select_all_analysts"):
            st.session_state.selected_analysts = [c.id for c in calendars]
            st.rerun()
    with col2:
        if st.button("None", use_container_width=True, key="deselect_all_analysts"):
            st.session_state.selected_analysts = []
            st.rerun()
    
    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
    
    # Initialize selected analysts
    if "selected_analysts" not in st.session_state:
        st.session_state.selected_analysts = [c.id for c in calendars if c.visible]
    
    # Analyst list with change indicators
    for calendar in calendars:
        render_analyst_item(db, calendar, overview_state)


def render_analyst_item(db: DatabaseManager, calendar, overview_state):
    """Render a single analyst item in the list."""
    is_selected = calendar.id in st.session_state.get("selected_analysts", [])
    
    # Get event count
    events = db.get_events_for_calendar(calendar.id)
    event_count = len(events)
    
    # Get change count since last review
    change_count = 0
    if overview_state.last_checked_at:
        changes = db.get_events_modified_since(overview_state.last_checked_at, [calendar.id])
        change_count = len(changes)
    
    # Build the row
    col1, col2 = st.columns([0.15, 0.85])
    
    with col1:
        # Color indicator
        st.markdown(
            f'<div style="width:16px;height:16px;border-radius:4px;background:{calendar.color};margin-top:4px;"></div>',
            unsafe_allow_html=True
        )
    
    with col2:
        # Checkbox with name
        new_selected = st.checkbox(
            calendar.name,
            value=is_selected,
            key=f"analyst_{calendar.id}"
        )
        
        # Update selection
        if new_selected != is_selected:
            if new_selected:
                st.session_state.selected_analysts.append(calendar.id)
            else:
                st.session_state.selected_analysts.remove(calendar.id)
            st.rerun()
        
        # Stats row
        stats_html = f'<span style="color:#666;font-size:11px;">{event_count} events</span>'
        
        if change_count > 0:
            stats_html += f' <span style="color:#F5A623;font-size:11px;margin-left:8px;">({change_count} changes)</span>'
        
        if calendar.change_status == "has_changes":
            changes = []
            if calendar.added_count > 0:
                changes.append(f"+{calendar.added_count}")
            if calendar.deleted_count > 0:
                changes.append(f"-{calendar.deleted_count}")
            if calendar.modified_count > 0:
                changes.append(f"~{calendar.modified_count}")
            if changes:
                stats_html += f' <span style="color:#D0021B;font-size:11px;">{" ".join(changes)}</span>'
        
        st.markdown(stats_html, unsafe_allow_html=True)


def render_overview_grid(db: DatabaseManager, calendars: List, overview_state):
    """Render the main overview grid."""
    selected_ids = st.session_state.get("selected_analysts", [])
    
    if not selected_ids:
        st.info("Select at least one analyst from the list to view their calendar.")
        return
    
    # Get display parameters - use app launch date as default
    app_launch_date = st.session_state.get("app_launch_date", date.today())
    start_date = st.session_state.get("overview_start_date", app_launch_date)
    num_weeks = st.session_state.get("overview_weeks", 3)
    display_mode = st.session_state.get("overview_mode", "overlay")
    change_filter = st.session_state.get("overview_change_filter", "all")
    
    # Get settings
    settings = db.get_user_settings()
    start_hour = settings.working_hours_start
    end_hour = settings.working_hours_end
    working_days = settings.get_working_days()
    
    # Collect display days
    display_days = collect_display_days(
        start_date,
        num_weeks,
        working_days,
        include_weekends=st.session_state.get("show_weekends", False)
    )
    
    if not display_days:
        st.warning("No days to display with current settings.")
        return
    
    # Get selected calendars
    selected_calendars = [c for c in calendars if c.id in selected_ids]
    
    if display_mode == "overlay":
        render_overlay_mode(db, selected_calendars, display_days, start_hour, end_hour, overview_state, change_filter)
    else:
        render_lanes_mode(db, selected_calendars, display_days, start_hour, end_hour, overview_state, change_filter)


def render_overlay_mode(
    db: DatabaseManager,
    calendars: List,
    display_days: List[date],
    start_hour: int,
    end_hour: int,
    overview_state,
    change_filter: str
):
    """Render overlay mode - all analysts on single grid."""
    # Collect all events from selected calendars
    all_events = []
    calendar_colors = {}
    calendar_names = {}
    
    for calendar in calendars:
        calendar_colors[calendar.id] = calendar.color
        calendar_names[calendar.id] = calendar.name
        
        events = db.get_events_for_calendar(calendar.id)
        for event in events:
            # Apply change filter
            if change_filter != "all":
                if not should_show_event(event, overview_state, change_filter):
                    continue
            
            all_events.append(event.to_fullcalendar_event(
                color=calendar.color,
                calendar_name=calendar.name
            ))
    
    if not all_events:
        st.info("No events to display for the selected analysts and filters.")
        return
    
    # Render the grid
    render_workweek_grid(
        events=all_events,
        display_days=display_days,
        start_hour=start_hour,
        end_hour=end_hour,
        height=600,
        calendar_colors=calendar_colors,
        calendar_names=calendar_names
    )
    
    # Legend
    render_calendar_legend(calendars)
    
    # Changes summary
    render_changes_summary(db, calendars, overview_state, display_days)


def render_lanes_mode(
    db: DatabaseManager,
    calendars: List,
    display_days: List[date],
    start_hour: int,
    end_hour: int,
    overview_state,
    change_filter: str
):
    """Render lanes mode - each analyst in separate horizontal band."""
    st.markdown("### Calendar Lanes")
    
    for calendar in calendars:
        with st.expander(f"{calendar.name}", expanded=True):
            # Get events for this calendar
            events = db.get_events_for_calendar(calendar.id)
            
            # Apply change filter
            filtered_events = []
            for event in events:
                if change_filter != "all":
                    if not should_show_event(event, overview_state, change_filter):
                        continue
                filtered_events.append(event.to_fullcalendar_event(
                    color=calendar.color,
                    calendar_name=calendar.name
                ))
            
            if not filtered_events:
                st.caption("No events for this period")
                continue
            
            # Render mini grid for this calendar
            render_workweek_grid(
                events=filtered_events,
                display_days=display_days,
                start_hour=start_hour,
                end_hour=end_hour,
                height=300,
                calendar_colors={calendar.id: calendar.color},
                calendar_names={calendar.id: calendar.name}
            )
            
            # Change summary for this calendar
            if calendar.change_status == "has_changes":
                changes = []
                if calendar.added_count > 0:
                    changes.append(f"+{calendar.added_count} added")
                if calendar.deleted_count > 0:
                    changes.append(f"-{calendar.deleted_count} deleted")
                if calendar.modified_count > 0:
                    changes.append(f"~{calendar.modified_count} modified")
                if changes:
                    st.caption(f"Changes: {', '.join(changes)}")


def should_show_event(event, overview_state, change_filter: str) -> bool:
    """Determine if an event should be shown based on change filter."""
    if change_filter == "all":
        return True
    
    last_checked = overview_state.last_checked_at
    if not last_checked:
        return True
    
    # Check if event was modified since last check
    event_modified = event.last_modified_at
    if not event_modified:
        return change_filter == "all"
    
    is_new_or_modified = event_modified > last_checked
    
    if change_filter == "new":
        # This is a simplification - ideally we'd track creation vs modification separately
        return is_new_or_modified
    elif change_filter == "modified":
        return is_new_or_modified
    
    return True


def render_calendar_legend(calendars: List):
    """Render calendar color legend."""
    st.markdown("### Legend")
    
    cols = st.columns(min(len(calendars), 4))
    for i, calendar in enumerate(calendars):
        col_idx = i % 4
        with cols[col_idx]:
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:8px;margin:4px 0;">'
                f'<div style="width:14px;height:14px;border-radius:3px;background:{calendar.color};"></div>'
                f'<span style="font-size:12px;">{calendar.name}</span>'
                f'</div>',
                unsafe_allow_html=True
            )


def render_changes_summary(db: DatabaseManager, calendars: List, overview_state, display_days: List[date]):
    """Render a summary of changes since last review."""
    if not overview_state.last_checked_at:
        return
    
    st.markdown("### Recent Changes")
    
    # Collect changes from all selected calendars
    all_changes = []
    
    for calendar in calendars:
        # Get diff summary
        diff_summary = db.get_latest_diff_summary(calendar.id)
        if diff_summary:
            change_details = json.loads(diff_summary.change_details) if diff_summary.change_details else []
            for change in change_details:
                change["calendar_name"] = calendar.name
                change["calendar_color"] = calendar.color
                all_changes.append(change)
    
    if not all_changes:
        st.caption("No recent changes detected")
        return
    
    # Group by date
    changes_by_date = {}
    for change in all_changes:
        event_date = change.get("event_date", "Unknown")
        if event_date not in changes_by_date:
            changes_by_date[event_date] = []
        changes_by_date[event_date].append(change)
    
    # Sort dates
    sorted_dates = sorted(changes_by_date.keys())
    
    # Display changes
    for date_str in sorted_dates[:10]:  # Limit to 10 dates
        changes = changes_by_date[date_str]
        
        with st.expander(f"{date_str} ({len(changes)} changes)"):
            for change in changes:
                diff_type = change.get("diff_type", "")
                summary = change.get("summary", "Unknown")
                calendar_name = change.get("calendar_name", "")
                calendar_color = change.get("calendar_color", "#666")
                
                # Style based on diff type
                type_info = DIFF_TYPES.get(diff_type, {"label": "Changed", "color": "#666"})
                
                st.markdown(
                    f'<div style="display:flex;align-items:center;gap:8px;padding:4px 0;border-left:3px solid {type_info["color"]};padding-left:8px;margin:4px 0;">'
                    f'<span style="color:{type_info["color"]};font-weight:500;font-size:11px;">[{type_info["label"]}]</span>'
                    f'<span>{summary}</span>'
                    f'<span style="color:{calendar_color};font-size:11px;margin-left:auto;">{calendar_name}</span>'
                    f'</div>',
                    unsafe_allow_html=True
                )
