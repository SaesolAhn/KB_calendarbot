"""
CalendarBot Calendar View Page
Main interactive calendar display with work-week timetable view.
"""
import streamlit as st
from datetime import date, datetime, timedelta
from typing import Optional
import io

from backend.database import DatabaseManager
from backend.matplotlib_exporter import export_from_database, collect_display_days
from frontend.components.workweek_grid import (
    render_workweek_grid,
    collect_display_days as grid_collect_days,
    get_events_for_display
)
from config import DEFAULT_START_HOUR, DEFAULT_END_HOUR, NUMBER_OF_WEEKS


def render_calendar_view(db: DatabaseManager):
    """
    Render the main calendar view page.
    
    Args:
        db: Database manager instance
    """
    # Page header
    st.markdown("""
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; font-size: 2rem; font-weight: 600;">Calendar View</h1>
        <p style="margin: 0.5rem 0 0 0; color: #666;">
            Work-week timetable view of your calendars
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Get user settings
    settings = db.get_user_settings()
    
    # Get all calendars and events
    calendars = db.get_all_calendars()
    visible_calendars = [c for c in calendars if c.visible]
    
    # Quick stats
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Calendars", len(calendars))
    with col2:
        st.metric("Visible", len(visible_calendars))
    with col3:
        events, _, _ = get_events_for_display(db)
        st.metric("Total Events", len(events))
    with col4:
        today_events = sum(1 for e in events if _is_today(e))
        st.metric("Today's Events", today_events)
    
    st.divider()
    
    # Navigation and controls
    render_navigation_controls(db, settings)
    
    # Get display parameters - use app launch date as default
    app_launch_date = st.session_state.get("app_launch_date", date.today())
    current_date = st.session_state.get("current_date", app_launch_date)
    num_weeks = st.session_state.get("num_weeks", settings.default_weeks)
    show_weekends = st.session_state.get("show_weekends", settings.show_weekends)
    start_hour = st.session_state.get("start_hour", settings.working_hours_start)
    end_hour = st.session_state.get("end_hour", settings.working_hours_end)
    
    # Collect display days
    working_days = settings.get_working_days() if not show_weekends else list(range(7))
    display_days = grid_collect_days(current_date, num_weeks, working_days, show_weekends)
    
    if not display_days:
        st.warning("No days to display with current settings.")
        return
    
    # Get visible calendar IDs
    visible_ids = [c.id for c in visible_calendars]
    
    if not visible_ids:
        st.info("No calendars visible. Use the sidebar to show calendars or import new ones.")
        render_empty_grid(display_days, start_hour, end_hour)
        return
    
    # Get events for display
    events, calendar_colors, calendar_names = get_events_for_display(db, visible_ids)
    
    if not events:
        st.info("No events to display for the selected calendars and date range.")
        render_empty_grid(display_days, start_hour, end_hour)
    else:
        # Render the work-week grid
        calendar_response = render_workweek_grid(
            events=events,
            display_days=display_days,
            start_hour=start_hour,
            end_hour=end_hour,
            height=650,
            calendar_colors=calendar_colors,
            calendar_names=calendar_names
        )
        
        # Handle calendar interactions
        if calendar_response:
            handle_calendar_interaction(calendar_response, events)
    
    # Event details section
    if st.session_state.get("selected_event"):
        render_event_details(st.session_state.selected_event)
    
    # Legend
    render_calendar_legend(visible_calendars)


def render_navigation_controls(db: DatabaseManager, settings):
    """Render date navigation and export controls."""
    col1, col2, col3, col4, col5 = st.columns([1, 1, 2, 1, 1])
    
    # Use app launch date as default
    app_launch_date = st.session_state.get("app_launch_date", date.today())
    current_date = st.session_state.get("current_date", app_launch_date)
    num_weeks = st.session_state.get("num_weeks", settings.default_weeks)
    
    with col1:
        if st.button("Prev", use_container_width=True, key="nav_prev"):
            current_date = current_date - timedelta(weeks=num_weeks)
            st.session_state.current_date = current_date
            st.rerun()
    
    with col2:
        if st.button("Today", use_container_width=True, key="nav_today"):
            st.session_state.current_date = date.today()
            st.rerun()
    
    with col3:
        # Date display
        days_since_monday = current_date.weekday()
        week_start = current_date - timedelta(days=days_since_monday)
        week_end = week_start + timedelta(weeks=num_weeks) - timedelta(days=1)
        date_str = f"{week_start.strftime('%b %d')} - {week_end.strftime('%b %d, %Y')}"
        
        st.markdown(
            f'<h3 style="text-align: center; margin: 0; padding: 0.5rem 0;">{date_str}</h3>',
            unsafe_allow_html=True
        )
    
    with col4:
        if st.button("Next", use_container_width=True, key="nav_next"):
            current_date = current_date + timedelta(weeks=num_weeks)
            st.session_state.current_date = current_date
            st.rerun()
    
    with col5:
        if st.button("Export", use_container_width=True, key="export_btn", help="Export calendar to image"):
            st.session_state.show_export_dialog = True
            st.rerun()
    
    # Export dialog
    if st.session_state.get("show_export_dialog"):
        render_export_dialog(db, settings)


def render_export_dialog(db: DatabaseManager, settings):
    """Render the export dialog."""
    with st.expander("Export Options", expanded=True):
        col1, col2 = st.columns(2)
        
        with col1:
            export_format = st.selectbox(
                "Format",
                options=["jpg", "pdf"],
                format_func=lambda x: x.upper(),
                index=0 if settings.export_format == "jpg" else 1,
                key="export_format_select"
            )
        
        with col2:
            export_weeks = st.selectbox(
                "Weeks",
                options=[1, 2, 3, 4],
                index=st.session_state.get("num_weeks", settings.default_weeks) - 1,
                key="export_weeks_select"
            )
        
        include_changes = st.checkbox(
            "Include change log",
            value=settings.export_include_changes,
            key="export_include_changes"
        )
        
        col1, col2 = st.columns(2)
        
        with col1:
            if st.button("Generate Export", type="primary", use_container_width=True, key="generate_export"):
                with st.spinner("Generating export..."):
                    try:
                        # Get visible calendar IDs
                        calendars = db.get_all_calendars()
                        visible_ids = [c.id for c in calendars if c.visible]
                        
                        if not visible_ids:
                            st.error("No visible calendars to export.")
                            return
                        
                        # Generate export - use app launch date if current_date not set
                        app_launch_date = st.session_state.get("app_launch_date", date.today())
                        current_date = st.session_state.get("current_date", app_launch_date)
                        
                        # Get calendar name(s) for filename
                        if len(visible_ids) == 1:
                            cal = db.get_calendar(visible_ids[0])
                            calendar_name = cal.name if cal else "calendar"
                        else:
                            calendar_name = "calendars"
                        
                        image_bytes = export_from_database(
                            db=db,
                            calendar_ids=visible_ids,
                            start_date=current_date,
                            num_weeks=export_weeks,
                            format=export_format,
                            include_changes=include_changes
                        )
                        
                        # Store for download with calendar name and date
                        st.session_state.export_data = image_bytes
                        st.session_state.export_format = export_format
                        st.session_state.export_calendar_name = calendar_name
                        st.success("Export generated!")
                        
                    except Exception as e:
                        st.error(f"Export failed: {str(e)}")
        
        with col2:
            if st.button("Cancel", use_container_width=True, key="cancel_export"):
                st.session_state.show_export_dialog = False
                st.rerun()
        
        # Download button if export is ready
        if st.session_state.get("export_data"):
            export_format = st.session_state.get("export_format", "jpg")
            calendar_name = st.session_state.get("export_calendar_name", "calendar")
            
            # Format filename as {calendar_name}_{MMDD}.{format}
            today_mmdd = date.today().strftime("%m%d")
            # Sanitize calendar name for filename
            safe_name = "".join(c for c in calendar_name if c.isalnum() or c in " -_").strip()[:50]
            if not safe_name:
                safe_name = "calendar"
            filename = f"{safe_name}_{today_mmdd}.{export_format}"
            
            st.download_button(
                label=f"Download {export_format.upper()}",
                data=st.session_state.export_data,
                file_name=filename,
                mime=f"image/{'jpeg' if export_format == 'jpg' else 'pdf'}",
                use_container_width=True,
                key="download_export"
            )


def render_empty_grid(display_days, start_hour, end_hour):
    """Render an empty grid placeholder."""
    render_workweek_grid(
        events=[],
        display_days=display_days,
        start_hour=start_hour,
        end_hour=end_hour,
        height=650
    )


def handle_calendar_interaction(response: dict, events: list):
    """
    Handle interactions from the calendar component.
    
    Args:
        response: Response dictionary from the component
        events: List of all events
    """
    if not isinstance(response, dict):
        return
    
    interaction_type = response.get("type")
    
    if interaction_type == "eventClick":
        # Find the full event data
        event_id = response.get("id")
        for event in events:
            if event.get("id") == event_id:
                st.session_state.selected_event = {
                    **event,
                    "calendarName": response.get("calendarName"),
                    "calendarId": response.get("calendarId")
                }
                break
    
    elif interaction_type == "dateClick":
        clicked_date = response.get("date")
        if clicked_date:
            st.session_state.clicked_date = clicked_date


def render_event_details(event: dict):
    """
    Render event details panel.
    
    Args:
        event: Event dictionary
    """
    st.divider()
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        st.markdown("### Event Details")
    
    with col2:
        if st.button("Close", key="close_event_details"):
            st.session_state.selected_event = None
            st.rerun()
    
    # Event info
    st.markdown(f"**{event.get('title', 'No Title')}**")
    
    # Calendar name
    calendar_name = event.get("calendarName") or event.get("extendedProps", {}).get("calendar_name")
    if calendar_name:
        st.caption(f"Calendar: {calendar_name}")
    
    if event.get("allDay"):
        st.markdown("All-day event")
    else:
        start = event.get("start")
        end = event.get("end")
        if start:
            try:
                start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
                st.markdown(f"Start: {start_dt.strftime('%Y-%m-%d %H:%M')}")
            except:
                st.markdown(f"Start: {start}")
        if end:
            try:
                end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
                st.markdown(f"End: {end_dt.strftime('%Y-%m-%d %H:%M')}")
            except:
                st.markdown(f"End: {end}")
    
    # Description
    description = event.get("extendedProps", {}).get("description")
    if description:
        st.markdown("**Description:**")
        st.markdown(description)
    
    # Location
    location = event.get("extendedProps", {}).get("location")
    if location:
        st.markdown(f"**Location:** {location}")


def render_calendar_legend(calendars: list):
    """
    Render calendar color legend.
    
    Args:
        calendars: List of visible calendar objects
    """
    if not calendars:
        return
    
    st.divider()
    st.markdown("### Legend")
    
    cols = st.columns(min(len(calendars), 4))
    
    for i, calendar in enumerate(calendars):
        col_index = i % 4
        with cols[col_index]:
            st.markdown(
                f'<div style="display: flex; align-items: center; gap: 8px;">'
                f'<span style="width: 16px; height: 16px; border-radius: 4px; '
                f'background: {calendar.color}; display: inline-block;"></span>'
                f'<span>{calendar.name}</span>'
                f'</div>',
                unsafe_allow_html=True
            )


def _is_today(event: dict) -> bool:
    """Check if an event occurs today."""
    today = date.today()
    start = event.get("start")
    if not start:
        return False
    try:
        if isinstance(start, str):
            start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
            return start_dt.date() == today
    except:
        pass
    return False
