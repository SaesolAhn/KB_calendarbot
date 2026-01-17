"""
CalendarBot Calendar Management Page
CRUD operations for calendars and presets.
"""
import streamlit as st
from datetime import datetime
from typing import Optional, List
import json

from backend.database import DatabaseManager, CALENDAR_TYPES
from config import CALENDAR_COLORS, CALENDAR_TYPES as CONFIG_CALENDAR_TYPES


def get_type_info(type_id: str) -> dict:
    """Get calendar type info by ID."""
    for t in CONFIG_CALENDAR_TYPES:
        if t["id"] == type_id:
            return t
    return {"id": "other", "name": "Other", "icon": "calendar", "color": "#4A4A4A"}


def render_calendar_management(db: DatabaseManager):
    """
    Render the calendar management page.
    
    Args:
        db: Database manager instance
    """
    st.markdown("""
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; font-size: 2rem; font-weight: 600;">Manage Calendars</h1>
        <p style="margin: 0.5rem 0 0 0; color: #666;">
            Organize, customize, and manage your calendars and presets
        </p>
    </div>
    """, unsafe_allow_html=True)
    
    # Tab selection
    tab1, tab2, tab3 = st.tabs(["Calendars", "Presets", "Settings"])
    
    with tab1:
        render_calendars_tab(db)
    
    with tab2:
        render_presets_tab(db)
    
    with tab3:
        render_settings_tab(db)


def render_calendars_tab(db: DatabaseManager):
    """Render the calendars management tab."""
    calendars = db.get_all_calendars(order_by_sort=True)
    
    if not calendars:
        st.info("No calendars imported yet. Use the sidebar to import calendars from a ZIP file.")
        return
    
    # Stats
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Total Calendars", len(calendars))
    with col2:
        visible_count = sum(1 for c in calendars if c.visible)
        st.metric("Visible", visible_count)
    with col3:
        with_changes = sum(1 for c in calendars if c.change_status == "has_changes")
        st.metric("With Changes", with_changes)
    with col4:
        total_events = sum(len(db.get_events_for_calendar(c.id)) for c in calendars)
        st.metric("Total Events", total_events)
    
    st.divider()
    
    # Filter by type
    type_filter = st.selectbox(
        "Filter by Type",
        options=["all"] + CALENDAR_TYPES,
        format_func=lambda x: "All Types" if x == "all" else get_type_info(x)["name"],
        key="calendar_type_filter"
    )
    
    filtered_calendars = calendars
    if type_filter != "all":
        filtered_calendars = [c for c in calendars if c.calendar_type == type_filter]
    
    # Calendar list
    for calendar in filtered_calendars:
        render_calendar_card(db, calendar)


def render_calendar_card(db: DatabaseManager, calendar):
    """Render a single calendar card with edit capabilities."""
    type_info = get_type_info(calendar.calendar_type or "other")
    
    with st.container():
        # Header row
        col1, col2, col3 = st.columns([0.05, 0.75, 0.20])
        
        with col1:
            st.markdown(
                f'<div style="width:20px;height:20px;border-radius:5px;background:{calendar.color};margin-top:4px;"></div>',
                unsafe_allow_html=True
            )
        
        with col2:
            st.markdown(f"**{calendar.name}**")
            
            # Type badge and stats
            badge_html = f'<span style="background:{type_info["color"]}22;color:{type_info["color"]};padding:2px 8px;border-radius:4px;font-size:11px;margin-right:8px;">{type_info["name"]}</span>'
            
            event_count = len(db.get_events_for_calendar(calendar.id))
            badge_html += f'<span style="color:#666;font-size:11px;">{event_count} events</span>'
            
            if calendar.change_status == "has_changes":
                changes = []
                if calendar.added_count > 0:
                    changes.append(f"+{calendar.added_count}")
                if calendar.deleted_count > 0:
                    changes.append(f"-{calendar.deleted_count}")
                if calendar.modified_count > 0:
                    changes.append(f"~{calendar.modified_count}")
                if changes:
                    badge_html += f' <span style="color:#F5A623;font-size:11px;margin-left:8px;">{" ".join(changes)}</span>'
            
            st.markdown(badge_html, unsafe_allow_html=True)
        
        with col3:
            col_edit, col_del = st.columns(2)
            with col_edit:
                if st.button("Edit", key=f"edit_{calendar.id}", use_container_width=True):
                    st.session_state[f"editing_calendar_{calendar.id}"] = True
                    st.rerun()
            with col_del:
                if st.button("Delete", key=f"delete_{calendar.id}", use_container_width=True):
                    st.session_state[f"confirm_delete_{calendar.id}"] = True
                    st.rerun()
        
        # Delete confirmation
        if st.session_state.get(f"confirm_delete_{calendar.id}"):
            st.warning(f"Delete '{calendar.name}'? This cannot be undone.")
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Yes, Delete", key=f"confirm_del_{calendar.id}", type="primary"):
                    db.delete_calendar(calendar.id)
                    del st.session_state[f"confirm_delete_{calendar.id}"]
                    st.success("Calendar deleted")
                    st.rerun()
            with col2:
                if st.button("Cancel", key=f"cancel_del_{calendar.id}"):
                    del st.session_state[f"confirm_delete_{calendar.id}"]
                    st.rerun()
        
        # Edit form
        if st.session_state.get(f"editing_calendar_{calendar.id}"):
            render_calendar_edit_form(db, calendar)
        
        st.divider()


def render_calendar_edit_form(db: DatabaseManager, calendar):
    """Render the calendar edit form."""
    with st.form(key=f"edit_form_{calendar.id}"):
        st.markdown("#### Edit Calendar")
        
        # Name
        new_name = st.text_input("Name", value=calendar.name, key=f"name_{calendar.id}")
        
        # Type
        type_options = CALENDAR_TYPES
        current_type_idx = type_options.index(calendar.calendar_type) if calendar.calendar_type in type_options else 0
        new_type = st.selectbox(
            "Type",
            options=type_options,
            format_func=lambda x: get_type_info(x)["name"],
            index=current_type_idx,
            key=f"type_{calendar.id}"
        )
        
        # Color picker
        st.markdown("**Color**")
        color_cols = st.columns(len(CALENDAR_COLORS))
        selected_color = calendar.color
        
        for i, color in enumerate(CALENDAR_COLORS):
            with color_cols[i]:
                is_selected = color == calendar.color
                border = "3px solid #000" if is_selected else "1px solid #ccc"
                if st.button(
                    "",
                    key=f"color_{calendar.id}_{i}",
                    help=color,
                    use_container_width=True
                ):
                    selected_color = color
        
        # Custom color input
        custom_color = st.text_input(
            "Custom Color (hex)",
            value=calendar.color,
            key=f"custom_color_{calendar.id}",
            help="Enter a hex color code like #FF5733"
        )
        if custom_color.startswith("#") and len(custom_color) == 7:
            selected_color = custom_color
        
        # Visibility
        new_visible = st.checkbox("Visible", value=calendar.visible, key=f"visible_{calendar.id}")
        
        # Sort order
        new_sort_order = st.number_input(
            "Sort Order",
            value=calendar.sort_order or 0,
            min_value=0,
            key=f"sort_{calendar.id}"
        )
        
        # Submit buttons
        col1, col2 = st.columns(2)
        with col1:
            submitted = st.form_submit_button("Save Changes", type="primary", use_container_width=True)
        with col2:
            cancelled = st.form_submit_button("Cancel", use_container_width=True)
        
        if submitted:
            db.update_calendar(
                calendar.id,
                name=new_name,
                calendar_type=new_type,
                color=selected_color,
                visible=new_visible,
                sort_order=new_sort_order
            )
            del st.session_state[f"editing_calendar_{calendar.id}"]
            st.success("Calendar updated!")
            st.rerun()
        
        if cancelled:
            del st.session_state[f"editing_calendar_{calendar.id}"]
            st.rerun()


def render_presets_tab(db: DatabaseManager):
    """Render the presets management tab."""
    presets = db.get_all_presets()
    calendars = db.get_all_calendars()
    
    # Create new preset button
    if st.button("Create New Preset", type="primary", key="create_preset"):
        st.session_state.creating_preset = True
        st.rerun()
    
    # Create preset form
    if st.session_state.get("creating_preset"):
        render_preset_form(db, calendars)
    
    st.divider()
    
    if not presets:
        st.info("No presets created yet. Create a preset to quickly switch between calendar combinations.")
        return
    
    # Preset list
    for preset in presets:
        render_preset_card(db, preset, calendars)


def render_preset_form(db: DatabaseManager, calendars, preset=None):
    """Render the preset create/edit form."""
    is_edit = preset is not None
    form_key = f"preset_form_{preset.id}" if is_edit else "preset_form_new"
    
    with st.form(key=form_key):
        st.markdown(f"#### {'Edit' if is_edit else 'Create'} Preset")
        
        # Name
        name = st.text_input(
            "Preset Name",
            value=preset.name if is_edit else "",
            key=f"preset_name_{preset.id if is_edit else 'new'}"
        )
        
        # Description
        description = st.text_area(
            "Description (optional)",
            value=preset.description if is_edit and preset.description else "",
            key=f"preset_desc_{preset.id if is_edit else 'new'}"
        )
        
        # Calendar selection
        st.markdown("**Select Calendars**")
        
        selected_ids = preset.get_calendar_ids() if is_edit else []
        new_selected_ids = []
        
        for cal in calendars:
            type_info = get_type_info(cal.calendar_type or "other")
            is_selected = st.checkbox(
                f"{cal.name}",
                value=cal.id in selected_ids,
                key=f"preset_cal_{preset.id if is_edit else 'new'}_{cal.id}",
                help=f"Type: {type_info['name']}"
            )
            if is_selected:
                new_selected_ids.append(cal.id)
        
        # Default preset
        is_default = st.checkbox(
            "Set as default preset",
            value=preset.is_default if is_edit else False,
            key=f"preset_default_{preset.id if is_edit else 'new'}"
        )
        
        # Submit buttons
        col1, col2 = st.columns(2)
        with col1:
            submitted = st.form_submit_button(
                "Save" if is_edit else "Create",
                type="primary",
                use_container_width=True
            )
        with col2:
            cancelled = st.form_submit_button("Cancel", use_container_width=True)
        
        if submitted:
            if not name:
                st.error("Please enter a preset name.")
            elif not new_selected_ids:
                st.error("Please select at least one calendar.")
            else:
                if is_edit:
                    db.update_preset(
                        preset.id,
                        name=name,
                        calendar_ids=new_selected_ids,
                        description=description,
                        is_default=is_default
                    )
                    del st.session_state[f"editing_preset_{preset.id}"]
                    st.success("Preset updated!")
                else:
                    db.create_preset(
                        name=name,
                        calendar_ids=new_selected_ids,
                        description=description,
                        is_default=is_default
                    )
                    st.session_state.creating_preset = False
                    st.success("Preset created!")
                st.rerun()
        
        if cancelled:
            if is_edit:
                del st.session_state[f"editing_preset_{preset.id}"]
            else:
                st.session_state.creating_preset = False
            st.rerun()


def render_preset_card(db: DatabaseManager, preset, calendars):
    """Render a single preset card."""
    calendar_ids = preset.get_calendar_ids()
    calendar_names = [c.name for c in calendars if c.id in calendar_ids]
    
    with st.container():
        col1, col2, col3 = st.columns([0.6, 0.2, 0.2])
        
        with col1:
            name_suffix = " (Default)" if preset.is_default else ""
            st.markdown(f"**{preset.name}**{name_suffix}")
            
            if preset.description:
                st.caption(preset.description)
            
            # Show included calendars
            if calendar_names:
                calendars_text = ", ".join(calendar_names[:5])
                if len(calendar_names) > 5:
                    calendars_text += f" +{len(calendar_names) - 5} more"
                st.markdown(f'<span style="color:#666;font-size:12px;">{calendars_text}</span>', unsafe_allow_html=True)
        
        with col2:
            if st.button("Edit", key=f"edit_preset_{preset.id}", use_container_width=True):
                st.session_state[f"editing_preset_{preset.id}"] = True
                st.rerun()
        
        with col3:
            if st.button("Delete", key=f"delete_preset_{preset.id}", use_container_width=True):
                db.delete_preset(preset.id)
                st.success("Preset deleted")
                st.rerun()
        
        # Edit form
        if st.session_state.get(f"editing_preset_{preset.id}"):
            render_preset_form(db, calendars, preset)
        
        st.divider()


def render_settings_tab(db: DatabaseManager):
    """Render the settings tab."""
    settings = db.get_user_settings()
    
    st.markdown("#### Display Settings")
    
    with st.form("settings_form"):
        # Working days
        st.markdown("**Working Days**")
        working_days = settings.get_working_days()
        day_names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        
        cols = st.columns(7)
        new_working_days = []
        for i, day_name in enumerate(day_names):
            with cols[i]:
                if st.checkbox(day_name, value=i in working_days, key=f"day_{i}"):
                    new_working_days.append(i)
        
        # Working hours
        col1, col2 = st.columns(2)
        with col1:
            start_hour = st.number_input(
                "Start Hour",
                min_value=0,
                max_value=23,
                value=settings.working_hours_start,
                key="settings_start_hour"
            )
        with col2:
            end_hour = st.number_input(
                "End Hour",
                min_value=1,
                max_value=24,
                value=settings.working_hours_end,
                key="settings_end_hour"
            )
        
        st.markdown("#### Default View")
        
        # Default view
        view_options = {"week": "Work Week", "month": "Month", "day": "Day"}
        default_view = st.selectbox(
            "Default View",
            options=list(view_options.keys()),
            format_func=lambda x: view_options[x],
            index=list(view_options.keys()).index(settings.default_view) if settings.default_view in view_options else 0,
            key="settings_default_view"
        )
        
        # Default weeks
        default_weeks = st.slider(
            "Default Weeks to Display",
            min_value=1,
            max_value=6,
            value=settings.default_weeks,
            key="settings_default_weeks"
        )
        
        # Show weekends
        show_weekends = st.checkbox(
            "Show Weekends by Default",
            value=settings.show_weekends,
            key="settings_show_weekends"
        )
        
        st.markdown("#### Export Settings")
        
        # Export format
        export_format = st.selectbox(
            "Default Export Format",
            options=["jpg", "pdf"],
            format_func=lambda x: x.upper(),
            index=0 if settings.export_format == "jpg" else 1,
            key="settings_export_format"
        )
        
        # Include changes in export
        export_include_changes = st.checkbox(
            "Include Change Log in Export",
            value=settings.export_include_changes,
            key="settings_export_changes"
        )
        
        # Submit
        if st.form_submit_button("Save Settings", type="primary"):
            db.update_user_settings(
                working_days=new_working_days,
                working_hours_start=start_hour,
                working_hours_end=end_hour,
                default_view=default_view,
                default_weeks=default_weeks,
                show_weekends=show_weekends,
                export_format=export_format,
                export_include_changes=export_include_changes
            )
            st.success("Settings saved!")
            st.rerun()
