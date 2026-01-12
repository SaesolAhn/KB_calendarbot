"""
CalendarBot Diff View Page
Compare calendar versions and display changes.
"""
import streamlit as st
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Optional, List

from backend.database import DatabaseManager
from backend.diff_engine import DiffEngine, DiffType, DiffReport
from backend.ics_parser import ICSParser
from config import UPLOADS_DIR


def render_diff_view(db: DatabaseManager):
    """
    Render the diff/changelog view page.
    
    Args:
        db: Database manager instance
    """
    # Page header
    st.markdown("""
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; font-size: 2rem; font-weight: 600;">📊 Diff & Changelog</h1>
        <p style="margin: 0.5rem 0 0 0; color: #666;">
            Compare calendar versions and track changes
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Get calendars
    calendars = db.get_all_calendars()
    
    if not calendars:
        st.info(
            "📭 No calendars imported yet. "
            "Import a calendar using the sidebar to enable comparison."
        )
        return
    
    # Comparison mode selection
    tab1, tab2 = st.tabs(["📁 Compare Files", "📜 Upload New Version"])
    
    with tab1:
        render_file_comparison(db, calendars)
    
    with tab2:
        render_version_upload(db, calendars)
    
    # Display diff results if available
    if st.session_state.get("diff_report"):
        st.divider()
        render_diff_results(st.session_state.diff_report)


def render_file_comparison(db: DatabaseManager, calendars: list):
    """
    Render the file comparison interface.
    
    Args:
        db: Database manager instance
        calendars: List of available calendars
    """
    st.markdown("### Compare Two Calendar Files")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("**Old Version (Before)**")
        old_file = st.file_uploader(
            "Upload old ICS file",
            type=["ics"],
            key="old_file_upload",
            help="The previous version of the calendar"
        )
    
    with col2:
        st.markdown("**New Version (After)**")
        new_file = st.file_uploader(
            "Upload new ICS file",
            type=["ics"],
            key="new_file_upload",
            help="The current version of the calendar"
        )
    
    # Date range filter
    st.markdown("### Date Range Filter")
    col1, col2 = st.columns(2)
    
    with col1:
        start_date = st.date_input(
            "Start Date",
            value=date.today(),
            key="diff_start_date"
        )
    
    with col2:
        end_date = st.date_input(
            "End Date",
            value=date.today() + timedelta(days=30),
            key="diff_end_date"
        )
    
    # Compare button
    if st.button("🔍 Compare Files", use_container_width=True, type="primary"):
        if not old_file or not new_file:
            st.error("Please upload both old and new calendar files.")
            return
        
        with st.spinner("Comparing calendars..."):
            try:
                # Save uploaded files temporarily
                old_path = UPLOADS_DIR / f"temp_old_{old_file.name}"
                new_path = UPLOADS_DIR / f"temp_new_{new_file.name}"
                
                with open(old_path, "wb") as f:
                    f.write(old_file.getbuffer())
                with open(new_path, "wb") as f:
                    f.write(new_file.getbuffer())
                
                # Run diff
                diff_engine = DiffEngine()
                report = diff_engine.compare_files(
                    str(old_path),
                    str(new_path),
                    start_date,
                    end_date,
                    calendar_name=Path(new_file.name).stem
                )
                
                st.session_state.diff_report = report
                
                # Clean up temp files
                old_path.unlink(missing_ok=True)
                new_path.unlink(missing_ok=True)
                
                st.success("Comparison complete!")
                st.rerun()
                
            except Exception as e:
                st.error(f"Comparison failed: {str(e)}")


def render_version_upload(db: DatabaseManager, calendars: list):
    """
    Render the version upload interface for tracking changes.
    
    Args:
        db: Database manager instance
        calendars: List of available calendars
    """
    st.markdown("### Update Calendar & View Changes")
    st.markdown(
        "Upload a new version of an existing calendar to see what changed."
    )
    
    # Calendar selection
    calendar_names = {c.id: c.name for c in calendars}
    selected_id = st.selectbox(
        "Select Calendar",
        options=list(calendar_names.keys()),
        format_func=lambda x: calendar_names[x],
        key="update_calendar_select"
    )
    
    # New version upload
    new_version = st.file_uploader(
        "Upload New Version",
        type=["ics"],
        key="new_version_upload",
        help="Upload the updated ICS file"
    )
    
    # Date range
    st.markdown("### Date Range Filter")
    col1, col2 = st.columns(2)
    
    with col1:
        start_date = st.date_input(
            "Start Date",
            value=date.today(),
            key="update_start_date"
        )
    
    with col2:
        end_date = st.date_input(
            "End Date",
            value=date.today() + timedelta(days=30),
            key="update_end_date"
        )
    
    # Update button
    if st.button("📥 Update & Compare", use_container_width=True, type="primary"):
        if not new_version:
            st.error("Please upload a new version of the calendar.")
            return
        
        with st.spinner("Processing update..."):
            try:
                # Get current calendar
                calendar = db.get_calendar(selected_id)
                if not calendar:
                    st.error("Calendar not found.")
                    return
                
                old_path = calendar.file_path
                
                # Save new version
                parser = ICSParser()
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                new_filename = f"{calendar.name}_{timestamp}.ics"
                new_path = UPLOADS_DIR / new_filename
                
                with open(new_path, "wb") as f:
                    f.write(new_version.getbuffer())
                
                # Compare
                diff_engine = DiffEngine()
                
                if Path(old_path).exists():
                    report = diff_engine.compare_files(
                        old_path,
                        str(new_path),
                        start_date,
                        end_date,
                        calendar_name=calendar.name
                    )
                    st.session_state.diff_report = report
                
                # Update calendar with new file
                events, _ = parser.parse_file(str(new_path))
                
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
                
                db.add_events(selected_id, event_data)
                
                # Update file path and change status
                change_status = "no_changes"
                last_change_date = None
                if report.total_changes > 0:
                    change_status = "has_changes"
                    last_change_date = datetime.now()
                
                db.update_calendar(
                    selected_id, 
                    name=calendar.name,
                    change_status=change_status,
                    last_change_date=last_change_date
                )
                
                # Create snapshot
                file_hash = parser.get_file_hash(str(new_path))
                db.create_snapshot(selected_id, str(new_path), file_hash)
                
                st.success(f"Calendar updated with {len(events)} events!")
                if report.total_changes > 0:
                    st.info(f"📊 Detected {report.total_changes} change(s)")
                st.rerun()
                
            except Exception as e:
                st.error(f"Update failed: {str(e)}")


def render_diff_results(report: DiffReport):
    """
    Render the diff results.
    
    Args:
        report: DiffReport object containing comparison results
    """
    st.markdown("## 📋 Comparison Results")
    
    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric(
            "Added",
            report.added_count,
            delta=f"+{report.added_count}" if report.added_count > 0 else None,
            delta_color="normal"
        )
    
    with col2:
        st.metric(
            "Deleted",
            report.deleted_count,
            delta=f"-{report.deleted_count}" if report.deleted_count > 0 else None,
            delta_color="inverse"
        )
    
    with col3:
        st.metric(
            "Modified",
            report.modified_count
        )
    
    with col4:
        st.metric(
            "Total Changes",
            report.total_changes
        )
    
    st.divider()
    
    # Filter by type
    filter_options = ["All", "Added", "Deleted", "Modified"]
    selected_filter = st.radio(
        "Filter by type",
        options=filter_options,
        horizontal=True,
        key="diff_filter"
    )
    
    # Get entries based on filter
    if selected_filter == "All":
        entries = report.entries
    elif selected_filter == "Added":
        entries = report.get_entries_by_type(DiffType.ADDED)
    elif selected_filter == "Deleted":
        entries = report.get_entries_by_type(DiffType.DELETED)
    else:  # Modified
        entries = [
            e for e in report.entries 
            if e.diff_type in (DiffType.TIME_CHANGED, DiffType.TITLE_CHANGED)
        ]
    
    if not entries:
        st.info("No changes found matching the filter.")
        return
    
    # Display entries
    st.markdown("### 📝 Changes")
    
    current_date = None
    for entry in entries:
        # Date header
        if entry.event_date != current_date:
            current_date = entry.event_date
            st.markdown(f"#### {current_date.strftime('%m/%d (%a)')}")
        
        # Entry card
        render_diff_entry(entry)
    
    # Export options
    st.divider()
    
    col1, col2 = st.columns(2)
    
    with col1:
        if st.button("📄 Export to PDF", use_container_width=True):
            st.session_state.export_diff_report = report
            st.info("PDF export functionality will be available in the next update.")
    
    with col2:
        if st.button("📋 Copy as Text", use_container_width=True):
            text_lines = report.to_text_lines()
            text_content = "\n".join(text_lines)
            st.code(text_content, language=None)
            st.success("Text copied! You can select and copy from the box above.")
    
    # Clear button
    if st.button("🗑️ Clear Results", use_container_width=True):
        st.session_state.diff_report = None
        st.rerun()


def render_diff_entry(entry):
    """
    Render a single diff entry with appropriate styling.
    
    Args:
        entry: DiffEntry object
    """
    # Determine styling based on type
    if entry.diff_type == DiffType.ADDED:
        bg_color = "rgba(46, 204, 113, 0.15)"
        border_color = "#2ecc71"
        icon = "➕"
        label = "Added"
    elif entry.diff_type == DiffType.DELETED:
        bg_color = "rgba(231, 76, 60, 0.15)"
        border_color = "#e74c3c"
        icon = "➖"
        label = "Deleted"
    elif entry.diff_type == DiffType.TIME_CHANGED:
        bg_color = "rgba(241, 196, 15, 0.15)"
        border_color = "#f1c40f"
        icon = "🕐"
        label = "Time Changed"
    else:  # TITLE_CHANGED
        bg_color = "rgba(155, 89, 182, 0.15)"
        border_color = "#9b59b6"
        icon = "✏️"
        label = "Title Changed"
    
    # Build content
    time_str = entry.start_time.strftime("%H:%M") if entry.start_time else "종일"
    
    details = []
    if entry.diff_type == DiffType.TIME_CHANGED and entry.old_start_time:
        old_time = entry.old_start_time.strftime("%H:%M")
        new_time = entry.start_time.strftime("%H:%M") if entry.start_time else "N/A"
        details.append(f"Time: {old_time} → {new_time}")
    
    if entry.diff_type == DiffType.TITLE_CHANGED and entry.old_summary:
        details.append(f"Title: {entry.old_summary} → {entry.summary}")
    
    details_html = "<br>".join(details) if details else ""
    
    st.markdown(f"""
    <div style="
        background: {bg_color};
        border-left: 4px solid {border_color};
        padding: 12px 16px;
        margin: 8px 0;
        border-radius: 0 8px 8px 0;
    ">
        <div style="display: flex; justify-content: space-between; align-items: flex-start;">
            <div>
                <strong>{icon} {entry.summary}</strong>
                <br>
                <span style="color: #666; font-size: 0.9em;">{time_str}</span>
                {f'<br><span style="color: #666; font-size: 0.85em;">{details_html}</span>' if details_html else ''}
            </div>
            <span style="
                background: {border_color};
                color: white;
                padding: 2px 8px;
                border-radius: 12px;
                font-size: 0.75em;
                font-weight: 500;
            ">{label}</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

