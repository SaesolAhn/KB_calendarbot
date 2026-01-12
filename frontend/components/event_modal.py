"""
CalendarBot Event Modal Component
Display event details in a modal dialog.
"""
import streamlit as st
from datetime import datetime
from typing import Dict, Any, Optional


def render_event_modal(event: Dict[str, Any], on_close: Optional[callable] = None):
    """
    Render an event details modal.
    
    Args:
        event: Event dictionary with details
        on_close: Optional callback when modal is closed
    """
    # Modal container
    with st.container():
        st.markdown("""
        <div style="
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            border-radius: 12px;
            padding: 1.5rem;
            margin: 1rem 0;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.15);
        ">
        """, unsafe_allow_html=True)
        
        # Header with close button
        col1, col2 = st.columns([4, 1])
        
        with col1:
            st.markdown(f"""
            <h2 style="color: white; margin: 0;">📅 {event.get('title', 'Event Details')}</h2>
            """, unsafe_allow_html=True)
        
        with col2:
            if st.button("✕", key="close_modal", help="Close"):
                if on_close:
                    on_close()
                st.session_state.selected_event = None
                st.rerun()
        
        st.markdown("<hr style='border-color: rgba(255,255,255,0.2);'>", unsafe_allow_html=True)
        
        # Event details
        details = []
        
        # Time information
        if event.get('allDay'):
            details.append(("📆", "Duration", "All-day event"))
        else:
            start = event.get('start')
            end = event.get('end')
            
            if start:
                try:
                    start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
                    details.append(("🕐", "Start", start_dt.strftime("%Y-%m-%d %H:%M")))
                except:
                    details.append(("🕐", "Start", start))
            
            if end:
                try:
                    end_dt = datetime.fromisoformat(end.replace('Z', '+00:00'))
                    details.append(("🕑", "End", end_dt.strftime("%Y-%m-%d %H:%M")))
                except:
                    details.append(("🕑", "End", end))
        
        # Calendar info
        extended = event.get('extendedProps', {})
        if extended.get('calendar_id'):
            details.append(("📚", "Calendar ID", str(extended['calendar_id'])))
        
        if extended.get('uid'):
            details.append(("🔑", "Event UID", extended['uid'][:20] + "..." if len(extended.get('uid', '')) > 20 else extended.get('uid', '')))
        
        # Render details
        for icon, label, value in details:
            st.markdown(f"""
            <div style="
                display: flex;
                align-items: center;
                padding: 0.5rem 0;
                color: rgba(255,255,255,0.9);
            ">
                <span style="font-size: 1.2rem; margin-right: 12px;">{icon}</span>
                <div>
                    <div style="font-size: 0.8rem; color: rgba(255,255,255,0.6);">{label}</div>
                    <div style="font-size: 1rem;">{value}</div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        
        st.markdown("</div>", unsafe_allow_html=True)


def show_event_popup(event: Dict[str, Any]):
    """
    Show event details in a popup/expander.
    
    Args:
        event: Event dictionary
    """
    with st.expander(f"📅 {event.get('title', 'Event')}", expanded=True):
        col1, col2 = st.columns(2)
        
        with col1:
            if event.get('allDay'):
                st.info("📆 All-day event")
            else:
                start = event.get('start')
                if start:
                    try:
                        start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
                        st.write(f"**Start:** {start_dt.strftime('%Y-%m-%d %H:%M')}")
                    except:
                        st.write(f"**Start:** {start}")
        
        with col2:
            end = event.get('end')
            if end and not event.get('allDay'):
                try:
                    end_dt = datetime.fromisoformat(end.replace('Z', '+00:00'))
                    st.write(f"**End:** {end_dt.strftime('%Y-%m-%d %H:%M')}")
                except:
                    st.write(f"**End:** {end}")
        
        # Additional props
        extended = event.get('extendedProps', {})
        if extended:
            with st.expander("Additional Info"):
                for key, value in extended.items():
                    st.write(f"**{key}:** {value}")

