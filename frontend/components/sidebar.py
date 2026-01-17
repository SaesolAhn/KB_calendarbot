"""
CalendarBot Sidebar Component
Calendar management, visibility toggles, presets, and navigation.
"""
import streamlit as st
from pathlib import Path
import shutil
from datetime import datetime, date, timedelta
import hashlib
import zipfile
import tempfile
from typing import List, Dict, Any, Optional

from backend.database import DatabaseManager, CALENDAR_TYPES
from backend.ics_parser import ICSParser
from backend.diff_engine import DiffEngine
from config import UPLOADS_DIR, CALENDAR_COLORS, CALENDAR_TYPES as CONFIG_CALENDAR_TYPES


def get_type_info(type_id: str) -> Dict[str, str]:
    """Get calendar type info by ID."""
    for t in CONFIG_CALENDAR_TYPES:
        if t["id"] == type_id:
            return t
    return {"id": "other", "name": "Other", "icon": "calendar", "color": "#4A4A4A"}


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
            <h1 style="margin: 0; font-size: 1.8rem;">CalendarBot</h1>
            <p style="margin: 0.5rem 0 0 0; opacity: 0.7; font-size: 0.9rem;">Separate Calendar Manager</p>
        </div>
        """, unsafe_allow_html=True)
        
        st.divider()
        
        # Navigation
        render_navigation()
        
        st.divider()
        
        # Preset selector
        render_preset_selector(db)
        
        st.divider()
        
        # Calendar list
        render_calendar_list(db)
        
        st.divider()
        
        # Import section
        st.markdown("### Import Calendars")
        render_file_uploader(db)
        
        st.divider()
        
        # View settings
        render_view_settings(db)


def render_navigation():
    """Render navigation buttons."""
    st.markdown("### Navigation")
    
    col1, col2, col3 = st.columns(3)
    
    current_page = st.session_state.get("current_page", "calendar")
    
    with col1:
        if st.button(
            "Calendar",
            use_container_width=True,
            type="primary" if current_page == "calendar" else "secondary",
            help="Main calendar view"
        ):
            st.session_state.current_page = "calendar"
            st.rerun()
    
    with col2:
        if st.button(
            "Overview",
            use_container_width=True,
            type="primary" if current_page == "overview" else "secondary",
            help="Analyst overview with change tracking"
        ):
            st.session_state.current_page = "overview"
            st.rerun()
    
    with col3:
        if st.button(
            "Manage",
            use_container_width=True,
            type="primary" if current_page == "manage" else "secondary",
            help="Manage calendars and presets"
        ):
            st.session_state.current_page = "manage"
            st.rerun()


def render_preset_selector(db: DatabaseManager):
    """Render preset selector dropdown."""
    st.markdown("### Quick Presets")
    
    presets = db.get_all_presets()
    
    if not presets:
        st.caption("No presets created yet")
        if st.button("Create Preset", use_container_width=True, key="create_preset_btn"):
            st.session_state.current_page = "manage"
            st.session_state.manage_tab = "presets"
            st.rerun()
        return
    
    # Build preset options
    preset_options = {"all": "All Calendars", "visible": "Currently Visible"}
    for preset in presets:
        preset_options[f"preset_{preset.id}"] = preset.name
    
    current_preset = st.session_state.get("selected_preset", "visible")
    
    selected = st.selectbox(
        "Select Preset",
        options=list(preset_options.keys()),
        format_func=lambda x: preset_options[x],
        index=list(preset_options.keys()).index(current_preset) if current_preset in preset_options else 1,
        label_visibility="collapsed",
        key="preset_selector"
    )
    
    if selected != current_preset:
        st.session_state.selected_preset = selected
        
        # Apply preset
        if selected == "all":
            # Show all calendars
            calendars = db.get_all_calendars()
            for cal in calendars:
                db.update_calendar(cal.id, visible=True)
        elif selected == "visible":
            # Keep current visibility
            pass
        elif selected.startswith("preset_"):
            preset_id = int(selected.replace("preset_", ""))
            preset = db.get_preset(preset_id)
            if preset:
                calendar_ids = preset.get_calendar_ids()
                calendars = db.get_all_calendars()
                for cal in calendars:
                    db.update_calendar(cal.id, visible=(cal.id in calendar_ids))
        
        st.rerun()
    
    # Quick preset buttons
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Show All", use_container_width=True, key="show_all_btn"):
            calendars = db.get_all_calendars()
            for cal in calendars:
                db.update_calendar(cal.id, visible=True)
            st.session_state.selected_preset = "all"
            st.rerun()
    
    with col2:
        if st.button("Hide All", use_container_width=True, key="hide_all_btn"):
            calendars = db.get_all_calendars()
            for cal in calendars:
                db.update_calendar(cal.id, visible=False)
            st.rerun()


def render_calendar_list(db: DatabaseManager):
    """Render the calendar list with type badges and visibility toggles."""
    st.markdown("### My Calendars")
    
    calendars = db.get_all_calendars(order_by_sort=True)
    
    if not calendars:
        st.info("No calendars imported yet. Upload a ZIP file below.")
        return
    
    # Group by type toggle
    group_by_type = st.checkbox("Group by type", value=st.session_state.get("group_by_type", False), key="group_by_type_cb")
    st.session_state.group_by_type = group_by_type
    
    # Delete all button
    if st.session_state.get("confirm_delete_all"):
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Confirm", use_container_width=True, type="primary", key="confirm_delete_btn"):
                count = db.delete_all_calendars()
                st.session_state.confirm_delete_all = False
                st.success(f"Deleted {count} calendar(s)")
                st.rerun()
        with col2:
            if st.button("Cancel", use_container_width=True, key="cancel_delete_btn"):
                st.session_state.confirm_delete_all = False
                st.rerun()
        st.warning("Delete all calendars?")
    else:
        if st.button("Delete All", use_container_width=True, type="secondary", key="delete_all_btn"):
            st.session_state.confirm_delete_all = True
            st.rerun()
    
    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
    
    if group_by_type:
        # Group calendars by type
        by_type = {}
        for cal in calendars:
            cal_type = cal.calendar_type or "other"
            if cal_type not in by_type:
                by_type[cal_type] = []
            by_type[cal_type].append(cal)
        
        for type_id in CALENDAR_TYPES:
            if type_id in by_type:
                type_info = get_type_info(type_id)
                st.markdown(f"**{type_info['name']}**")
                for calendar in by_type[type_id]:
                    render_calendar_toggle(db, calendar, show_type=False)
                st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
    else:
        for calendar in calendars:
            render_calendar_toggle(db, calendar, show_type=True)


def render_calendar_toggle(db: DatabaseManager, calendar, show_type: bool = True):
    """
    Render a single calendar toggle with color indicator, type badge, and status.
    
    Args:
        db: Database manager instance
        calendar: Calendar object from database
        show_type: Whether to show the type badge
    """
    # Status text
    status_text = ""
    if calendar.change_status == "has_changes":
        parts = []
        if calendar.added_count > 0:
            parts.append(f"+{calendar.added_count}")
        if calendar.deleted_count > 0:
            parts.append(f"-{calendar.deleted_count}")
        if calendar.modified_count > 0:
            parts.append(f"~{calendar.modified_count}")
        if parts:
            status_text = " ".join(parts)
    
    # Type info
    type_info = get_type_info(calendar.calendar_type or "other")
    
    # Build the row
    col1, col2, col3 = st.columns([0.08, 0.72, 0.20])
    
    with col1:
        # Color dot
        st.markdown(
            f'<div style="width:14px; height:14px; border-radius:4px; '
            f'background-color:{calendar.color}; margin-top:6px;"></div>',
            unsafe_allow_html=True
        )
    
    with col2:
        # Checkbox for visibility
        key = f"cal_visible_{calendar.id}"
        
        # Build label with type badge
        if show_type:
            label = f"{calendar.name}"
        else:
            label = calendar.name
        
        visible = st.checkbox(
            label,
            value=calendar.visible,
            key=key,
            label_visibility="visible"
        )
        
        # Type badge and status on same line
        badge_html = ""
        if show_type:
            badge_html = f'<span style="background:{type_info["color"]}22;color:{type_info["color"]};padding:1px 6px;border-radius:3px;font-size:10px;margin-right:6px;">{type_info["name"]}</span>'
        
        if status_text:
            badge_html += f'<span style="color:#F5A623;font-size:10px;">{status_text}</span>'
        
        if badge_html:
            st.markdown(f'<div style="margin-top:-8px;margin-left:0px;">{badge_html}</div>', unsafe_allow_html=True)
        
        # Update visibility if changed
        if visible != calendar.visible:
            db.update_calendar(calendar.id, visible=visible)
            st.rerun()
    
    with col3:
        # Delete button
        if st.button("X", key=f"del_{calendar.id}", help="Delete calendar"):
            db.delete_calendar(calendar.id)
            st.toast(f"Deleted: {calendar.name}")
            st.rerun()


def render_file_uploader(db: DatabaseManager):
    """
    Render the ZIP file uploader component.
    
    Args:
        db: Database manager instance
    """
    uploaded_file = st.file_uploader(
        "Upload ZIP file",
        type=["zip"],
        help="Import calendars from a .zip file containing .ics files",
        label_visibility="collapsed"
    )
    
    # Generate unique file identifier
    file_id = None
    if uploaded_file is not None:
        content_sample = uploaded_file.read(1000)
        uploaded_file.seek(0)
        file_id = f"{uploaded_file.name}_{uploaded_file.size}_{hashlib.md5(content_sample).hexdigest()[:8]}"
    
    # Skip if already processed
    if uploaded_file is not None and file_id == st.session_state.get("last_processed_file"):
        return
    
    if uploaded_file is not None:
        process_zip_upload(db, uploaded_file, file_id)


def process_zip_upload(db: DatabaseManager, uploaded_file, file_id: str):
    """
    Process a ZIP file containing multiple ICS files.
    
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
                with tempfile.TemporaryDirectory() as temp_dir:
                    temp_path = Path(temp_dir)
                    zip_path = temp_path / uploaded_file.name
                    
                    with open(zip_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    
                    ics_files = []
                    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                        for member in zip_ref.namelist():
                            if member.lower().endswith('.ics'):
                                zip_ref.extract(member, temp_path)
                                ics_files.append(temp_path / member)
                    
                    if not ics_files:
                        st.warning("No .ics files found in the ZIP archive.")
                        return
                    
                    parser = ICSParser()
                    calendar_options = []
                    for ics_file in ics_files:
                        try:
                            with open(ics_file, "r", encoding="utf-8-sig", errors="replace") as f:
                                from icalendar import Calendar
                                cal = Calendar.from_ical(f.read())
                                cal_name = str(cal.get("X-WR-CALNAME", cal.get("NAME", ics_file.name))).strip()
                                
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
                            existing_cal = db.get_calendar_by_ics_filename(ics_file.name)
                            status = "existing" if existing_cal else "new"
                            calendar_options.append({
                                "name": ics_file.name,
                                "file": ics_file,
                                "filename": ics_file.name,
                                "status": status,
                                "existing_id": existing_cal.id if existing_cal else None
                            })
                    
                    saved_calendars = []
                    for cal_info in calendar_options:
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        safe_name = "".join(c for c in cal_info["filename"] if c.isalnum() or c in "._- ")
                        filename = f"{safe_name}_{timestamp}.ics"
                        saved_path = UPLOADS_DIR / filename
                        
                        shutil.copy2(cal_info["file"], saved_path)
                        
                        saved_calendars.append({
                            "name": cal_info["name"],
                            "file_path": str(saved_path),
                            "filename": cal_info["filename"],
                            "status": cal_info["status"],
                            "existing_id": cal_info["existing_id"]
                        })
                    
                    state["calendars"] = saved_calendars
                    state["selected"] = [True] * len(saved_calendars)
                    state["extracted"] = True
                    st.rerun()
                    
            except Exception as e:
                st.error(f"Failed to process ZIP file: {str(e)}")
                return
    
    # Show calendar selection
    if state["extracted"] and len(state["calendars"]) > 0:
        render_calendar_selection_modal(db, state, file_id)


def render_calendar_selection_modal(db: DatabaseManager, state: dict, file_id: str):
    """
    Render calendar selection UI for import.
    
    Args:
        db: Database manager instance
        state: State dictionary with calendar information
        file_id: Unique file identifier
    """
    calendars = state["calendars"]
    
    st.markdown("#### Select Calendars to Import")
    
    # Select/Deselect all
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Select All", use_container_width=True, key=f"select_all_{file_id}"):
            state["selected"] = [True] * len(calendars)
            st.rerun()
    with col2:
        if st.button("Deselect All", use_container_width=True, key=f"deselect_all_{file_id}"):
            state["selected"] = [False] * len(calendars)
            st.rerun()
    
    # Calendar list
    for i, cal_info in enumerate(calendars):
        status_icon = "Update" if cal_info["status"] == "existing" else "New"
        status_color = "#7ED321" if cal_info["status"] == "existing" else "#4A90E2"
        
        col1, col2 = st.columns([0.85, 0.15])
        with col1:
            state["selected"][i] = st.checkbox(
                f"{cal_info['name']}",
                value=state["selected"][i],
                key=f"cal_sel_{file_id}_{i}"
            )
        with col2:
            st.markdown(f'<span style="color:{status_color};font-size:10px;">{status_icon}</span>', unsafe_allow_html=True)
    
    # Import button
    selected_count = sum(state["selected"])
    st.markdown(f"**{selected_count}** calendar(s) selected")
    
    col1, col2 = st.columns(2)
    with col1:
        if st.button("Cancel", use_container_width=True, key=f"cancel_import_{file_id}"):
            del st.session_state[f"zip_processing_{file_id}"]
            st.rerun()
    
    with col2:
        if st.button("Import", use_container_width=True, type="primary", key=f"import_btn_{file_id}"):
            if selected_count == 0:
                st.warning("Select at least one calendar.")
                return
            
            with st.spinner(f"Importing {selected_count} calendar(s)..."):
                try:
                    parser = ICSParser()
                    diff_engine = DiffEngine()
                    
                    imported_count = 0
                    updated_count = 0
                    
                    for idx, is_selected in enumerate(state["selected"]):
                        if not is_selected:
                            continue
                        
                        cal_info = calendars[idx]
                        file_path = cal_info["file_path"]
                        
                        try:
                            events, calendar_name = parser.parse_file(str(file_path))
                            
                            if not events:
                                continue
                            
                            if cal_info["status"] == "existing":
                                # Update existing calendar
                                calendar_id = cal_info["existing_id"]
                                existing_cal = db.get_calendar(calendar_id)
                                
                                if existing_cal:
                                    old_snapshot = db.get_latest_snapshot(calendar_id)
                                    
                                    added = 0
                                    deleted = 0
                                    modified = 0
                                    change_details = []
                                    
                                    if old_snapshot and Path(old_snapshot.file_path).exists():
                                        try:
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
                                            change_details = [e.to_dict() for e in report.entries[:50]]
                                            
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
                                            pass
                                    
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
                                    color=color,
                                    calendar_type="analyst"  # Default type
                                )
                                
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
                                
                                file_hash = parser.get_file_hash(str(file_path))
                                db.create_snapshot(calendar.id, str(file_path), file_hash)
                                
                                imported_count += 1
                                
                        except Exception as e:
                            st.error(f"Failed to import '{cal_info['name']}': {str(e)}")
                    
                    del st.session_state[f"zip_processing_{file_id}"]
                    st.session_state.last_processed_file = file_id
                    
                    if imported_count > 0 or updated_count > 0:
                        st.success(f"Imported {imported_count} new, updated {updated_count} existing")
                        st.rerun()
                        
                except Exception as e:
                    st.error(f"Import failed: {str(e)}")


def render_view_settings(db: DatabaseManager):
    """Render calendar view settings."""
    st.markdown("### View Settings")
    
    # Get user settings
    settings = db.get_user_settings()
    
    # View type selection
    view_options = {
        "week": "Work Week",
        "month": "Month",
        "day": "Day"
    }
    
    current_view = st.session_state.get("calendar_view", settings.default_view)
    
    selected_view = st.selectbox(
        "View Type",
        options=list(view_options.keys()),
        format_func=lambda x: view_options[x],
        index=list(view_options.keys()).index(current_view) if current_view in view_options else 0,
        label_visibility="collapsed",
        key="view_type_select"
    )
    
    if selected_view != current_view:
        st.session_state.calendar_view = selected_view
        st.rerun()
    
    # Number of weeks (for week view)
    if selected_view == "week":
        weeks = st.slider(
            "Weeks to display",
            min_value=1,
            max_value=6,
            value=st.session_state.get("num_weeks", settings.default_weeks),
            key="weeks_slider"
        )
        st.session_state.num_weeks = weeks
    
    # Show weekends toggle
    show_weekends = st.checkbox(
        "Show Weekends",
        value=st.session_state.get("show_weekends", settings.show_weekends),
        key="show_weekends_toggle"
    )
    st.session_state.show_weekends = show_weekends
    
    # Working hours
    col1, col2 = st.columns(2)
    with col1:
        start_hour = st.number_input(
            "Start Hour",
            min_value=0,
            max_value=23,
            value=st.session_state.get("start_hour", settings.working_hours_start),
            key="start_hour_input"
        )
        st.session_state.start_hour = start_hour
    
    with col2:
        end_hour = st.number_input(
            "End Hour",
            min_value=1,
            max_value=24,
            value=st.session_state.get("end_hour", settings.working_hours_end),
            key="end_hour_input"
        )
        st.session_state.end_hour = end_hour
