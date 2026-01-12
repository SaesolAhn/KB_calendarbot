"""
CalendarBot All Calendars View Page
Display each calendar independently in separate sections.
"""
import streamlit as st
from datetime import date, datetime, timedelta
from typing import Optional

from backend.database import DatabaseManager
from frontend.components.fullcalendar import render_fullcalendar, get_visible_events


def render_all_calendars_view(db: DatabaseManager):
    """
    Render the all calendars view page showing each calendar independently.
    
    Args:
        db: Database manager instance
    """
    # Page header
    st.markdown("""
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; font-size: 2rem; font-weight: 600;">📚 All Calendars</h1>
        <p style="margin: 0.5rem 0 0 0; color: #666;">
            View each calendar independently
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Get all calendars
    calendars = db.get_all_calendars()
    
    if not calendars:
        st.info(
            "📭 No calendars imported yet. "
            "Import calendars using the sidebar to get started!"
        )
        return
    
    # Display each calendar in its own section
    for calendar in calendars:
        render_single_calendar_section(db, calendar)
        st.divider()


def render_single_calendar_section(db: DatabaseManager, calendar):
    """
    Render a single calendar section with its events.
    
    Args:
        db: Database manager instance
        calendar: Calendar object from database
    """
    # Calendar header with status
    col1, col2, col3 = st.columns([0.1, 0.7, 0.2])
    
    with col1:
        # Color indicator
        st.markdown(
            f'<div style="width:20px; height:20px; border-radius:50%; '
            f'background-color:{calendar.color}; margin-top:8px;"></div>',
            unsafe_allow_html=True
        )
    
    with col2:
        st.markdown(f"### {calendar.name}")
        
        # Status bar
        status_text = ""
        if calendar.change_status == "has_changes":
            parts = []
            if calendar.added_count > 0:
                parts.append(f"+{calendar.added_count}")
            if calendar.deleted_count > 0:
                parts.append(f"-{calendar.deleted_count}")
            if calendar.modified_count > 0:
                parts.append(f"{calendar.modified_count} modified")
            if parts:
                status_text = " | ".join(parts)
            if calendar.last_change_date:
                status_text += f" ({calendar.last_change_date.strftime('%Y-%m-%d')})"
        
        if status_text:
            st.caption(f"📊 {status_text}")
        else:
            st.caption("No changes")
    
    with col3:
        # Visibility toggle
        visible = st.checkbox(
            "Visible",
            value=calendar.visible,
            key=f"all_cal_visible_{calendar.id}"
        )
        if visible != calendar.visible:
            db.update_calendar(calendar.id, visible=visible)
            st.rerun()
    
    # Get events for this calendar only
    events = get_calendar_events(db, calendar.id)
    
    if not events:
        st.info(f"No events in '{calendar.name}'")
    else:
        # Render calendar for this calendar only
        calendar_response = render_fullcalendar(
            events=events,
            initial_view=st.session_state.get("calendar_view", "dayGridMonth"),
            initial_date=st.session_state.get("current_date", date.today()).isoformat(),
            show_weekends=st.session_state.get("show_weekends", True),
            height=500
        )
        
        # Handle calendar interactions
        if calendar_response:
            handle_calendar_interaction(calendar_response, events, calendar.id)
        
        # Event count
        st.caption(f"Total events: {len(events)}")


def get_calendar_events(db: DatabaseManager, calendar_id: int):
    """
    Get all events for a specific calendar in FullCalendar format.
    
    Args:
        db: Database manager instance
        calendar_id: Calendar ID
        
    Returns:
        List of events in FullCalendar format
    """
    from backend.database import Event
    
    events = db.get_events_for_calendar(calendar_id)
    calendar = db.get_calendar(calendar_id)
    
    if not calendar:
        return []
    
    fullcalendar_events = []
    for event in events:
        fullcalendar_events.append(event.to_fullcalendar_event(color=calendar.color))
    
    return fullcalendar_events


def handle_calendar_interaction(response: dict, events: list, calendar_id: int):
    """
    Handle interactions from the FullCalendar component.
    
    Args:
        response: Response dictionary from the component
        events: List of all events
        calendar_id: Calendar ID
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
                st.session_state.selected_calendar_id = calendar_id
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

