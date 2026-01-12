"""
CalendarBot Calendar View Page
Main interactive calendar display with multi-calendar support.
"""
import streamlit as st
from datetime import date, datetime, timedelta
from typing import Optional

from backend.database import DatabaseManager
from frontend.components.fullcalendar import render_fullcalendar, get_visible_events


def render_calendar_view(db: DatabaseManager):
    """
    Render the main calendar view page.
    
    Args:
        db: Database manager instance
    """
    # Page header
    st.markdown("""
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; font-size: 2rem; font-weight: 600;">📅 Calendar View</h1>
        <p style="margin: 0.5rem 0 0 0; color: #666;">
            View and manage your calendars in one place
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Get all visible events
    events = get_visible_events(db)
    
    # Quick stats
    calendars = db.get_all_calendars()
    visible_calendars = [c for c in calendars if c.visible]
    
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Calendars", len(calendars))
    with col2:
        st.metric("Visible", len(visible_calendars))
    with col3:
        st.metric("Total Events", len(events))
    with col4:
        today_events = sum(1 for e in events if _is_today(e))
        st.metric("Today's Events", today_events)
    
    st.divider()
    
    # Navigation controls
    render_navigation_controls()
    
    # Calendar component
    if not events:
        st.info(
            "📭 No events to display. "
            "Import a calendar using the sidebar to get started!"
        )
        
        # Show placeholder calendar anyway
        render_fullcalendar(
            events=[],
            initial_view=st.session_state.get("calendar_view", "dayGridMonth"),
            initial_date=st.session_state.get("current_date", date.today()).isoformat(),
            show_weekends=st.session_state.get("show_weekends", True),
            height=650
        )
    else:
        # Render the interactive calendar
        calendar_response = render_fullcalendar(
            events=events,
            initial_view=st.session_state.get("calendar_view", "dayGridMonth"),
            initial_date=st.session_state.get("current_date", date.today()).isoformat(),
            show_weekends=st.session_state.get("show_weekends", True),
            height=650
        )
        
        # Handle calendar interactions
        if calendar_response:
            handle_calendar_interaction(calendar_response, events)
    
    # Event details section
    if st.session_state.get("selected_event"):
        render_event_details(st.session_state.selected_event)
    
    # Legend
    render_calendar_legend(visible_calendars)


def render_navigation_controls():
    """Render date navigation controls."""
    col1, col2, col3, col4, col5 = st.columns([1, 1, 2, 1, 1])
    
    current_date = st.session_state.get("current_date", date.today())
    
    with col1:
        if st.button("◀ Prev", use_container_width=True):
            current_date = navigate_date(current_date, -1)
            st.session_state.current_date = current_date
            st.rerun()
    
    with col2:
        if st.button("Today", use_container_width=True):
            st.session_state.current_date = date.today()
            st.rerun()
    
    with col3:
        # Date display
        view = st.session_state.get("calendar_view", "dayGridMonth")
        if view == "dayGridMonth":
            date_str = current_date.strftime("%B %Y")
        elif view == "timeGridWeek":
            week_start = current_date - timedelta(days=current_date.weekday())
            week_end = week_start + timedelta(days=6)
            date_str = f"{week_start.strftime('%b %d')} - {week_end.strftime('%b %d, %Y')}"
        else:
            date_str = current_date.strftime("%A, %B %d, %Y")
        
        st.markdown(
            f'<h3 style="text-align: center; margin: 0; padding: 0.5rem 0;">{date_str}</h3>',
            unsafe_allow_html=True
        )
    
    with col4:
        if st.button("Next ▶", use_container_width=True):
            current_date = navigate_date(current_date, 1)
            st.session_state.current_date = current_date
            st.rerun()
    
    with col5:
        # Export button
        if st.button("📄 Export", use_container_width=True, help="Export calendar to PDF"):
            st.session_state.show_export_dialog = True


def navigate_date(current: date, direction: int) -> date:
    """
    Navigate to the next/previous period based on current view.
    
    Args:
        current: Current date
        direction: -1 for previous, 1 for next
        
    Returns:
        New date
    """
    view = st.session_state.get("calendar_view", "dayGridMonth")
    
    if view == "dayGridMonth":
        # Move by month
        if direction > 0:
            if current.month == 12:
                return current.replace(year=current.year + 1, month=1)
            else:
                return current.replace(month=current.month + 1)
        else:
            if current.month == 1:
                return current.replace(year=current.year - 1, month=12)
            else:
                return current.replace(month=current.month - 1)
    
    elif view == "timeGridWeek":
        # Move by week
        return current + timedelta(weeks=direction)
    
    else:
        # Move by day
        return current + timedelta(days=direction)


def handle_calendar_interaction(response: dict, events: list):
    """
    Handle interactions from the FullCalendar component.
    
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
                st.session_state.selected_event = event
                break
    
    elif interaction_type == "dateClick":
        # Store clicked date
        clicked_date = response.get("date")
        if clicked_date:
            st.session_state.clicked_date = clicked_date
    
    elif interaction_type == "viewChange":
        # Update view state
        new_view = response.get("view")
        if new_view and new_view != st.session_state.get("calendar_view"):
            st.session_state.calendar_view = new_view


def render_event_details(event: dict):
    """
    Render event details panel.
    
    Args:
        event: Event dictionary
    """
    st.divider()
    
    col1, col2 = st.columns([3, 1])
    
    with col1:
        st.markdown("### 📋 Event Details")
    
    with col2:
        if st.button("✕ Close", key="close_event_details"):
            st.session_state.selected_event = None
            st.rerun()
    
    # Event info
    st.markdown(f"**{event.get('title', 'No Title')}**")
    
    if event.get("allDay"):
        st.markdown("📅 All-day event")
    else:
        start = event.get("start")
        end = event.get("end")
        if start:
            try:
                start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
                st.markdown(f"🕐 Start: {start_dt.strftime('%Y-%m-%d %H:%M')}")
            except:
                st.markdown(f"🕐 Start: {start}")
        if end:
            try:
                end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
                st.markdown(f"🕑 End: {end_dt.strftime('%Y-%m-%d %H:%M')}")
            except:
                st.markdown(f"🕑 End: {end}")


def render_calendar_legend(calendars: list):
    """
    Render calendar color legend.
    
    Args:
        calendars: List of visible calendar objects
    """
    if not calendars:
        return
    
    st.divider()
    st.markdown("### 🎨 Legend")
    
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

