"""
CalendarBot - Interactive Calendar Application
Main Streamlit application entry point.
"""
import streamlit as st
from pathlib import Path

# Page configuration - must be first Streamlit command
st.set_page_config(
    page_title="CalendarBot",
    page_icon="📅",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Import components after page config
from frontend.components.sidebar import render_sidebar
from frontend.pages.calendar_view import render_calendar_view
from frontend.pages.all_calendars_view import render_all_calendars_view
from frontend.pages.diff_view import render_diff_view
from frontend.pages.availability_view import render_availability_view
from frontend.pages.settings_view import render_settings_view
from backend.database import DatabaseManager

# Initialize database
@st.cache_resource
def get_db():
    """Get or create database manager instance."""
    return DatabaseManager()

def load_custom_css():
    """Load custom CSS styles."""
    css_path = Path(__file__).parent / "frontend" / "styles" / "custom.css"
    if css_path.exists():
        with open(css_path) as f:
            st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

def main():
    """Main application entry point."""
    # Load custom styles
    load_custom_css()

    # Initialize database
    db = get_db()

    # Initialize session state
    if "current_page" not in st.session_state:
        st.session_state.current_page = "calendar"
    if "selected_calendars" not in st.session_state:
        st.session_state.selected_calendars = []
    if "current_date" not in st.session_state:
        from datetime import date
        st.session_state.current_date = date.today()
    if "calendar_view" not in st.session_state:
        st.session_state.calendar_view = "dayGridMonth"

    # Render sidebar and get navigation
    render_sidebar(db)

    # Main content area - route to appropriate page
    if st.session_state.current_page == "calendar":
        render_calendar_view(db)
    elif st.session_state.current_page == "all_calendars":
        render_all_calendars_view(db)
    elif st.session_state.current_page == "diff":
        render_diff_view(db)
    elif st.session_state.current_page == "availability":
        render_availability_view(db)
    elif st.session_state.current_page == "settings":
        render_settings_view(db)
    else:
        render_calendar_view(db)


if __name__ == "__main__":
    main()

