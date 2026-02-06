"""
CalendarBot Sidebar Component
Calendar management, visibility toggles, and navigation.
"""
import streamlit as st
from pathlib import Path
import shutil
from datetime import datetime, date, timedelta
import hashlib
import zipfile
import tempfile
from typing import List, Dict, Any, Optional

from backend.database import DatabaseManager
from backend.ics_parser import ICSParser
from backend.diff_engine import DiffEngine
from config import UPLOADS_DIR, CALENDAR_COLORS


def render_sidebar(db: DatabaseManager):
    """
    Render the sidebar with calendar management and navigation.
    
    Args:
        db: Database manager instance
    """
    with st.sidebar:
        # App header
        st.markdown("""
        <div style="text-align: center; padding: 1rem 0;">
            <h1 style="margin: 0; font-size: 1.8rem;">📅 CalendarBot</h1>
            <p style="margin: 0.5rem 0 0 0; opacity: 0.7; font-size: 0.9rem;">Multi-Calendar Manager</p>
        </div>
        """, unsafe_allow_html=True)
        
        st.divider()
        
        # Navigation
        st.markdown("### 🧭 Navigation")

        # Row 1: Calendar views
        col1, col2 = st.columns(2)
        with col1:
            if st.button("📅 Calendar", use_container_width=True,
                        type="primary" if st.session_state.current_page == "calendar" else "secondary"):
                st.session_state.current_page = "calendar"
                st.rerun()
        with col2:
            if st.button("📚 All", use_container_width=True,
                        type="primary" if st.session_state.current_page == "all_calendars" else "secondary"):
                st.session_state.current_page = "all_calendars"
                st.rerun()

        # Row 2: Tools
        col1, col2 = st.columns(2)
        with col1:
            if st.button("🔍 Availability", use_container_width=True,
                        type="primary" if st.session_state.current_page == "availability" else "secondary"):
                st.session_state.current_page = "availability"
                st.rerun()
        with col2:
            if st.button("📊 Diff", use_container_width=True,
                        type="primary" if st.session_state.current_page == "diff" else "secondary"):
                st.session_state.current_page = "diff"
                st.rerun()

        # Row 3: Settings
        if st.button("⚙️ Settings", use_container_width=True,
                    type="primary" if st.session_state.current_page == "settings" else "secondary"):
            st.session_state.current_page = "settings"
            st.rerun()
        
        st.divider()
        
        # Calendar list
        st.markdown("### 📚 My Calendars")
        
        calendars = db.get_all_calendars()
        
        if not calendars:
            st.info("No calendars imported yet. Upload a ZIP file below.")
        else:
            # Delete all button
            if st.session_state.get("confirm_delete_all"):
                col1, col2 = st.columns(2)
                with col1:
                    if st.button("✅ Confirm", use_container_width=True, type="primary"):
                        count = db.delete_all_calendars()
                        st.session_state.confirm_delete_all = False
                        st.success(f"✅ Deleted {count} calendar(s)")
                        st.rerun()
                with col2:
                    if st.button("❌ Cancel", use_container_width=True):
                        st.session_state.confirm_delete_all = False
                        st.rerun()
                st.warning("⚠️ Are you sure you want to delete all calendars?")
            else:
                if st.button("🗑️ Delete All", use_container_width=True, type="secondary"):
                    st.session_state.confirm_delete_all = True
                    st.rerun()
            
            for calendar in calendars:
                render_calendar_toggle(db, calendar)
        
        st.divider()
        
        # Import section
        st.markdown("### ➕ Import Calendars")
        render_file_uploader(db)
        
        st.divider()
        
        # View settings
        st.markdown("### ⚙️ View Settings")
        render_view_settings()


def render_calendar_toggle(db: DatabaseManager, calendar):
    """
    Render a single calendar toggle with color indicator, status bar, and delete button.
    
    Args:
        db: Database manager instance
        calendar: Calendar object from database
    """
    # Status bar showing changes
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
    
    col1, col2, col3 = st.columns([0.1, 0.65, 0.25])
    
    with col1:
        # Color dot
        st.markdown(
            f'<div style="width:12px; height:12px; border-radius:50%; '
            f'background-color:{calendar.color}; margin-top:8px;"></div>',
            unsafe_allow_html=True
        )
    
    with col2:
        # Checkbox for visibility
        key = f"cal_visible_{calendar.id}"
        label = calendar.name
        visible = st.checkbox(
            label,
            value=calendar.visible,
            key=key,
            label_visibility="visible"
        )
        
        # Status bar
        if status_text:
            st.caption(f"📊 {status_text}")
        
        # Update visibility if changed
        if visible != calendar.visible:
            db.update_calendar(calendar.id, visible=visible)
            st.rerun()
    
    with col3:
        # Delete button
        if st.button("🗑️", key=f"del_{calendar.id}", help="Delete calendar"):
            db.delete_calendar(calendar.id)
            st.toast(f"Deleted: {calendar.name}")
            st.rerun()


def render_file_uploader(db: DatabaseManager):
    """
    Render the ZIP file uploader component (ZIP only).
    
    Args:
        db: Database manager instance
    """
    uploaded_file = st.file_uploader(
        "Upload ZIP file",
        type=["zip"],
        help="Import calendars from a .zip file containing .ics files",
        label_visibility="collapsed"
    )
    
    # Generate unique file identifier to prevent duplicate processing
    file_id = None
    if uploaded_file is not None:
        # Create unique ID from file name + size + first 1000 bytes hash
        content_sample = uploaded_file.read(1000)
        uploaded_file.seek(0)  # Reset file pointer
        file_id = f"{uploaded_file.name}_{uploaded_file.size}_{hashlib.md5(content_sample).hexdigest()[:8]}"
    
    # Skip if this file was already processed
    if uploaded_file is not None and file_id == st.session_state.get("last_processed_file"):
        return
    
    if uploaded_file is not None:
        # Handle ZIP file upload
        process_zip_upload(db, uploaded_file, file_id)


def process_zip_upload(db: DatabaseManager, uploaded_file, file_id: str):
    """
    Process a ZIP file containing multiple ICS files with full-screen calendar selection.
    
    Args:
        db: Database manager instance
        uploaded_file: Streamlit uploaded file object (ZIP)
        file_id: Unique identifier for the file
    """
    # Store ZIP processing state
    if f"zip_processing_{file_id}" not in st.session_state:
        st.session_state[f"zip_processing_{file_id}"] = {
            "extracted": False,
            "calendars": [],
            "selected": []
        }
    
    state = st.session_state[f"zip_processing_{file_id}"]
    
    # Extract ZIP if not already done
    if not state["extracted"]:
        with st.spinner("Extracting ZIP file..."):
            try:
                # Extract ZIP to temporary directory
                with tempfile.TemporaryDirectory() as temp_dir:
                    temp_path = Path(temp_dir)
                    zip_path = temp_path / uploaded_file.name
                    
                    # Save ZIP file
                    with open(zip_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    
                    # Extract ZIP
                    ics_files = []
                    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                        for member in zip_ref.namelist():
                            if member.lower().endswith('.ics'):
                                # Extract to temp directory
                                zip_ref.extract(member, temp_path)
                                ics_files.append(temp_path / member)
                    
                    if not ics_files:
                        st.warning("No .ics files found in the ZIP archive.")
                        return
                    
                    # Parse each ICS file to get calendar info
                    parser = ICSParser()
                    calendar_options = []
                    for ics_file in ics_files:
                        try:
                            # Quick parse to get calendar name
                            with open(ics_file, "r", encoding="utf-8-sig", errors="replace") as f:
                                from icalendar import Calendar
                                cal = Calendar.from_ical(f.read())
                                cal_name = str(cal.get("X-WR-CALNAME", cal.get("NAME", ics_file.name))).strip()
                                
                                # Check if this calendar already exists
                                existing_cal = db.get_calendar_by_ics_filename(ics_file.name)
                                status = "existing" if existing_cal else "new"
                                
                                calendar_options.append({
                                    "name": cal_name,
                                    "file": ics_file,
                                    "filename": ics_file.name,
                                    "status": status,
                                    "existing_id": existing_cal.id if existing_cal else None
                                })
                        except Exception as e:
                            # Fallback to filename
                            existing_cal = db.get_calendar_by_ics_filename(ics_file.name)
                            status = "existing" if existing_cal else "new"
                            calendar_options.append({
                                "name": ics_file.name,
                                "file": ics_file,
                                "filename": ics_file.name,
                                "status": status,
                                "existing_id": existing_cal.id if existing_cal else None
                            })
                    
                    # Store extracted data (copy files to permanent location)
                    saved_calendars = []
                    for cal_info in calendar_options:
                        # Save the ICS file permanently
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        safe_name = "".join(c for c in cal_info["filename"] if c.isalnum() or c in "._- ")
                        filename = f"{safe_name}_{timestamp}.ics"
                        saved_path = UPLOADS_DIR / filename
                        
                        # Copy file
                        shutil.copy2(cal_info["file"], saved_path)
                        
                        saved_calendars.append({
                            "name": cal_info["name"],
                            "file_path": str(saved_path),
                            "filename": cal_info["filename"],
                            "status": cal_info["status"],
                            "existing_id": cal_info["existing_id"]
                        })
                    
                    state["calendars"] = saved_calendars
                    state["selected"] = [True] * len(saved_calendars)  # Select all by default
                    state["extracted"] = True
                    st.rerun()
                    
            except Exception as e:
                st.error(f"Failed to process ZIP file: {str(e)}")
                return
    
    # Show full-screen calendar selection modal
    if state["extracted"] and len(state["calendars"]) > 0:
        render_calendar_selection_modal(db, state, file_id)


def render_calendar_selection_modal(db: DatabaseManager, state: dict, file_id: str):
    """
    Render a full-screen modal popup for selecting calendars to import/update.
    
    Args:
        db: Database manager instance
        state: State dictionary with calendar information
        file_id: Unique file identifier
    """
    calendars = state["calendars"]
    selected = state["selected"]
    
    # Full-screen modal overlay
    st.markdown("""
    <style>
    .calendar-modal-overlay {
        position: fixed;
        top: 0;
        left: 0;
        right: 0;
        bottom: 0;
        background: rgba(0, 0, 0, 0.7);
        z-index: 9999;
        display: flex;
        align-items: center;
        justify-content: center;
    }
    .calendar-modal-content {
        background: white;
        border-radius: 16px;
        padding: 2rem;
        max-width: 800px;
        width: 90%;
        max-height: 90vh;
        overflow-y: auto;
        box-shadow: 0 8px 32px rgba(0, 0, 0, 0.3);
    }
    </style>
    """, unsafe_allow_html=True)
    
    # Modal container with custom styling
    with st.container():
        # Header section
        st.markdown("""
        <div style="
            background: linear-gradient(135deg, #1a1a2e 0%, #16213e 100%);
            border-radius: 12px;
            padding: 1.5rem;
            margin-bottom: 1.5rem;
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
        ">
            <h2 style="color: white; margin: 0 0 0.5rem 0; font-size: 1.8rem;">📦 Select Calendars</h2>
            <p style="color: rgba(255, 255, 255, 0.9); margin: 0; font-size: 1rem;">
                Choose which calendars to import or update from your ZIP file
            </p>
        </div>
        """, unsafe_allow_html=True)
        
        # Select all / Deselect all buttons
        col1, col2 = st.columns(2)
        with col1:
            if st.button("✅ Select All", use_container_width=True, key=f"select_all_{file_id}", 
                        type="primary"):
                state["selected"] = [True] * len(calendars)
                # Update session state checkboxes
                for i in range(len(calendars)):
                    checkbox_key = f"cal_sel_{file_id}_{i}"
                    st.session_state[checkbox_key] = True
                st.rerun()
        with col2:
            if st.button("❌ Deselect All", use_container_width=True, key=f"deselect_all_{file_id}"):
                state["selected"] = [False] * len(calendars)
                # Update session state checkboxes
                for i in range(len(calendars)):
                    checkbox_key = f"cal_sel_{file_id}_{i}"
                    st.session_state[checkbox_key] = False
                st.rerun()
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        # Calendar list with improved visual design
        for i, cal_info in enumerate(calendars):
            checkbox_key = f"cal_sel_{file_id}_{i}"
            
            # Initialize checkbox state if not exists
            if checkbox_key not in st.session_state:
                st.session_state[checkbox_key] = state["selected"][i]
            
            # Get current value from state
            current_value = state["selected"][i]
            
            # Determine status badge
            if cal_info["status"] == "existing":
                status_icon = "🔄"
                status_text = "Existing Calendar"
                status_color = "#4CAF50"
                bg_color = "#E8F5E9" if current_value else "#F5F5F5"
            else:
                status_icon = "✨"
                status_text = "New Calendar"
                status_color = "#2196F3"
                bg_color = "#E3F2FD" if current_value else "#F5F5F5"
            
            # Calendar card
            checkbox_value = st.checkbox(
                "",
                value=current_value,
                key=checkbox_key,
                label_visibility="collapsed"
            )
            
            # Update state if checkbox value changed
            if checkbox_value != current_value:
                state["selected"][i] = checkbox_value
                st.session_state[checkbox_key] = checkbox_value
                st.rerun()
            
            # Calendar card display
            st.markdown(f"""
            <div style="
                background: {'#E8F5E9' if checkbox_value else '#F5F5F5'};
                border: 2px solid {'#4CAF50' if checkbox_value else '#E0E0E0'};
                border-radius: 12px;
                padding: 1rem;
                margin-bottom: 0.75rem;
                transition: all 0.2s ease;
                cursor: pointer;
            " onclick="document.querySelector('[key=\\'{checkbox_key}\\']').click()">
                <div style="display: flex; align-items: center; gap: 1rem;">
                    <div style="
                        width: 24px;
                        height: 24px;
                        border-radius: 6px;
                        background: {'#4CAF50' if checkbox_value else '#E0E0E0'};
                        display: flex;
                        align-items: center;
                        justify-content: center;
                        color: white;
                        font-weight: bold;
                    ">
                        {'✓' if checkbox_value else ''}
                    </div>
                    <div style="flex: 1;">
                        <div style="font-size: 1.1rem; font-weight: 600; color: #1a1a2e; margin-bottom: 0.25rem;">
                            {cal_info["name"]}
                        </div>
                        <div style="font-size: 0.85rem; color: {status_color};">
                            {status_icon} {status_text}
                        </div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)
        
        st.markdown("<br>", unsafe_allow_html=True)
        
        # Import button section
        st.markdown("""
        <div style="
            background: #F8F9FA;
            border-radius: 12px;
            padding: 1rem;
            margin-top: 1rem;
        ">
        """, unsafe_allow_html=True)
        
        selected_count = sum(state["selected"])
        if selected_count > 0:
            st.info(f"📋 {selected_count} calendar(s) selected for import")
        else:
            st.warning("⚠️ Please select at least one calendar to import")
        
        col1, col2 = st.columns([1, 1])
        with col1:
            if st.button("❌ Cancel", use_container_width=True, key=f"cancel_import_{file_id}"):
                # Clear the processing state
                del st.session_state[f"zip_processing_{file_id}"]
                st.rerun()
        
        with col2:
            if st.button("📥 Import Selected", use_container_width=True, type="primary", 
                        key=f"import_btn_{file_id}"):
                selected_indices = [i for i, sel in enumerate(state["selected"]) if sel]
                
                if not selected_indices:
                    st.warning("Please select at least one calendar to import.")
                    st.stop()
                
                # Proceed with import
                with st.spinner(f"Importing {len(selected_indices)} calendar(s)..."):
                    try:
                        parser = ICSParser()
                        diff_engine = DiffEngine()
                        
                        imported_count = 0
                        updated_count = 0
                        
                        for idx in selected_indices:
                            cal_info = calendars[idx]
                            file_path = cal_info["file_path"]
                            
                            try:
                                # Parse the ICS file
                                events, calendar_name = parser.parse_file(str(file_path))
                                
                                if not events:
                                    st.warning(f"No events found in '{cal_info['name']}'.")
                                    continue
                                
                                if cal_info["status"] == "existing":
                                    # Update existing calendar
                                    calendar_id = cal_info["existing_id"]
                                    existing_cal = db.get_calendar(calendar_id)
                                    
                                    if existing_cal:
                                        # Get previous snapshot for diff
                                        old_snapshot = db.get_latest_snapshot(calendar_id)
                                        
                                        # Compute diff if we have a previous version
                                        added = 0
                                        deleted = 0
                                        modified = 0
                                        change_details = []
                                        
                                        if old_snapshot and Path(old_snapshot.file_path).exists():
                                            try:
                                                # Compute diff
                                                today = date.today()
                                                end_date = today + timedelta(days=90)
                                                
                                                report = diff_engine.compare_files(
                                                    old_snapshot.file_path,
                                                    file_path,
                                                    today,
                                                    end_date,
                                                    calendar_name=calendar_name
                                                )
                                                
                                                added = report.added_count
                                                deleted = report.deleted_count
                                                modified = report.modified_count
                                                
                                                # Store change details
                                                change_details = [e.to_dict() for e in report.entries[:50]]  # Limit to 50
                                                
                                                # Create diff summary
                                                db.create_diff_summary(
                                                    calendar_id=calendar_id,
                                                    added_count=added,
                                                    deleted_count=deleted,
                                                    modified_count=modified,
                                                    change_details=change_details,
                                                    date_range_start=datetime.combine(today, datetime.min.time()),
                                                    date_range_end=datetime.combine(end_date, datetime.max.time())
                                                )
                                            except Exception as e:
                                                st.warning(f"Could not compute diff for {calendar_name}: {str(e)}")
                                        
                                        # Update calendar
                                        change_status = "no_changes" if (added == 0 and deleted == 0 and modified == 0) else "has_changes"
                                        
                                        db.update_calendar(
                                            calendar_id,
                                            name=calendar_name,
                                            change_status=change_status,
                                            last_change_date=datetime.utcnow() if change_status == "has_changes" else None,
                                            added_count=added,
                                            deleted_count=deleted,
                                            modified_count=modified
                                        )
                                        
                                        # Update events
                                        event_data = [
                                            {
                                                "uid": evt.get("uid"),
                                                "summary": evt.get("summary"),
                                                "start_time": evt.get("start_time"),
                                                "end_time": evt.get("end_time"),
                                                "is_all_day": evt.get("is_all_day", False),
                                                "raw_data": evt.get("raw_data", {})
                                            }
                                            for evt in events
                                        ]
                                        
                                        db.add_events(calendar_id, event_data)
                                        
                                        # Create new snapshot
                                        file_hash = parser.get_file_hash(str(file_path))
                                        db.create_snapshot(calendar_id, str(file_path), file_hash)
                                        
                                        updated_count += 1
                                else:
                                    # Create new calendar
                                    existing_calendars = db.get_all_calendars()
                                    color_index = len(existing_calendars) % len(CALENDAR_COLORS)
                                    color = CALENDAR_COLORS[color_index]
                                    
                                    calendar = db.create_calendar(
                                        name=calendar_name,
                                        file_path=str(file_path),
                                        original_ics_path=str(file_path),
                                        ics_filename=cal_info["filename"],
                                        color=color
                                    )
                                    
                                    # Add events
                                    event_data = [
                                        {
                                            "uid": evt.get("uid"),
                                            "summary": evt.get("summary"),
                                            "start_time": evt.get("start_time"),
                                            "end_time": evt.get("end_time"),
                                            "is_all_day": evt.get("is_all_day", False),
                                            "raw_data": evt.get("raw_data", {})
                                        }
                                        for evt in events
                                    ]
                                    
                                    db.add_events(calendar.id, event_data)
                                    
                                    # Create initial snapshot
                                    file_hash = parser.get_file_hash(str(file_path))
                                    db.create_snapshot(calendar.id, str(file_path), file_hash)
                                    
                                    imported_count += 1
                                
                            except Exception as e:
                                st.error(f"Failed to import '{cal_info['name']}': {str(e)}")
                        
                        # Clean up state
                        del st.session_state[f"zip_processing_{file_id}"]
                        st.session_state.last_processed_file = file_id
                        
                        if imported_count > 0 or updated_count > 0:
                            st.success(f"✅ Imported {imported_count} new calendar(s) and updated {updated_count} existing calendar(s)!")
                            st.rerun()
                            
                    except Exception as e:
                        st.error(f"Import failed: {str(e)}")


def render_view_settings():
    """Render calendar view settings."""
    # View type selection
    view_options = {
        "dayGridMonth": "Month",
        "timeGridWeek": "Week",
        "timeGridDay": "Day",
        "listWeek": "List"
    }
    
    current_view = st.session_state.get("calendar_view", "dayGridMonth")
    
    selected_view = st.selectbox(
        "View Type",
        options=list(view_options.keys()),
        format_func=lambda x: view_options[x],
        index=list(view_options.keys()).index(current_view),
        label_visibility="collapsed"
    )
    
    if selected_view != current_view:
        st.session_state.calendar_view = selected_view
        st.rerun()
    
    # Show weekend toggle
    show_weekends = st.checkbox(
        "Show Weekends",
        value=st.session_state.get("show_weekends", True),
        key="show_weekends_toggle"
    )
    st.session_state.show_weekends = show_weekends
