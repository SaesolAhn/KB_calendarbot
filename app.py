"""
CalendarBot - Separate Calendar Management Application
Main Streamlit application entry point.
"""
import streamlit as st
from pathlib import Path
from datetime import date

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
from frontend.pages.overview import render_overview_page
from frontend.pages.calendar_management import render_calendar_management
from backend.database import DatabaseManager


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
    
    # Additional inline styles for the new design
    st.markdown("""
    <style>
    /* Main container */
    .main .block-container {
        padding-top: 1.5rem;
        padding-bottom: 2rem;
        max-width: 100%;
    }
    
    /* Hide Streamlit branding */
    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    
    /* Sidebar styling */
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #1a1a2e 0%, #16213e 100%);
    }
    
    [data-testid="stSidebar"] .stMarkdown {
        color: #e8e8e8;
    }
    
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        color: #ffffff;
    }
    
    /* Button styling */
    .stButton > button {
        border-radius: 6px;
        font-weight: 500;
        transition: all 0.2s ease;
    }
    
    .stButton > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.15);
    }
    
    /* Metric cards */
    [data-testid="stMetricValue"] {
        font-size: 1.8rem;
        font-weight: 600;
    }
    
    /* Expander styling */
    .streamlit-expanderHeader {
        font-weight: 600;
        font-size: 1rem;
    }
    
    /* Checkbox styling in sidebar */
    [data-testid="stSidebar"] .stCheckbox label {
        color: #e8e8e8;
    }
    
    /* Tab styling */
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    
    .stTabs [data-baseweb="tab"] {
        padding: 10px 20px;
        border-radius: 6px 6px 0 0;
    }
    
    /* Divider */
    hr {
        margin: 1rem 0;
        border-color: rgba(255, 255, 255, 0.1);
    }
    
    /* Form styling */
    .stForm {
        background: #f8f9fa;
        padding: 1.5rem;
        border-radius: 8px;
        border: 1px solid #e0e0e0;
    }
    
    /* Select box */
    .stSelectbox > div > div {
        border-radius: 6px;
    }
    
    /* Number input */
    .stNumberInput > div > div > input {
        border-radius: 6px;
    }
    
    /* Text input */
    .stTextInput > div > div > input {
        border-radius: 6px;
    }
    
    /* Download button */
    .stDownloadButton > button {
        background: linear-gradient(135deg, #4A90E2 0%, #357ABD 100%);
        color: white;
        border: none;
    }
    
    .stDownloadButton > button:hover {
        background: linear-gradient(135deg, #357ABD 0%, #2E5A8E 100%);
    }
    </style>
    """, unsafe_allow_html=True)


def init_session_state(db: DatabaseManager):
    """Initialize session state with defaults."""
    # Get user settings
    settings = db.get_user_settings()
    
    # Page navigation
    if "current_page" not in st.session_state:
        st.session_state.current_page = "calendar"
    
    # Calendar selection
    if "selected_calendars" not in st.session_state:
        st.session_state.selected_calendars = []
    
    # App launch date (set once when app first launches in this session)
    if "app_launch_date" not in st.session_state:
        st.session_state.app_launch_date = date.today()
    
    # Date navigation - use app launch date as initial date
    if "current_date" not in st.session_state:
        st.session_state.current_date = st.session_state.app_launch_date
    
    # View settings
    if "calendar_view" not in st.session_state:
        st.session_state.calendar_view = settings.default_view
    
    if "num_weeks" not in st.session_state:
        st.session_state.num_weeks = settings.default_weeks
    
    if "show_weekends" not in st.session_state:
        st.session_state.show_weekends = settings.show_weekends
    
    if "start_hour" not in st.session_state:
        st.session_state.start_hour = settings.working_hours_start
    
    if "end_hour" not in st.session_state:
        st.session_state.end_hour = settings.working_hours_end
    
    # Preset selection
    if "selected_preset" not in st.session_state:
        st.session_state.selected_preset = "visible"
    
    # Overview settings
    if "overview_mode" not in st.session_state:
        overview_state = db.get_overview_state()
        st.session_state.overview_mode = overview_state.display_mode


def main():
    """Main application entry point."""
    # Load custom styles
    load_custom_css()
    
    # Initialize database
    db = get_db()
    
    # Initialize session state
    init_session_state(db)
    
    # Render sidebar
    render_sidebar(db)
    
    # Main content area based on current page
    current_page = st.session_state.get("current_page", "calendar")
    
    if current_page == "calendar":
        render_calendar_view(db)
    elif current_page == "overview":
        render_overview_page(db)
    elif current_page == "manage":
        render_calendar_management(db)
    else:
        render_calendar_view(db)


if __name__ == "__main__":
    main()
