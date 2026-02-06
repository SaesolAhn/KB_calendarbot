"""
CalendarBot Settings View Page
Manage analysts and their calendar associations.
"""
import streamlit as st
from datetime import datetime

from backend.database import DatabaseManager


def render_settings_view(db: DatabaseManager):
    """
    Render the settings page.

    Args:
        db: Database manager instance
    """
    st.markdown("""
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; font-size: 2rem; font-weight: 600;">⚙️ Settings</h1>
        <p style="margin: 0.5rem 0 0 0; color: #666;">
            Manage analysts and link them to calendars
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Tabs for different settings
    tab1, tab2, tab3 = st.tabs(["👥 Analysts", "📅 Calendar Links", "🤖 Telegram Bot"])

    with tab1:
        render_analyst_management(db)

    with tab2:
        render_calendar_links(db)

    with tab3:
        render_telegram_settings()


def render_analyst_management(db: DatabaseManager):
    """Render analyst management section."""
    st.markdown("### Manage Analysts")
    st.caption("Add analysts and link them to calendars for availability tracking.")

    # Add new analyst form
    with st.expander("➕ Add New Analyst", expanded=False):
        col1, col2 = st.columns(2)

        with col1:
            new_name = st.text_input(
                "Name",
                key="new_analyst_name",
                placeholder="e.g., Lee Euntek"
            )

        with col2:
            new_email = st.text_input(
                "Email (optional)",
                key="new_analyst_email",
                placeholder="e.g., lee@company.com"
            )

        new_telegram = st.text_input(
            "Telegram ID (optional)",
            key="new_analyst_telegram",
            placeholder="For notifications"
        )

        if st.button("➕ Add Analyst", type="primary"):
            if not new_name:
                st.error("Please enter a name.")
            else:
                try:
                    analyst = db.create_analyst(
                        name=new_name,
                        email=new_email if new_email else None,
                        telegram_id=new_telegram if new_telegram else None
                    )
                    st.success(f"✅ Added analyst: {analyst.name}")
                    st.rerun()
                except Exception as e:
                    st.error(f"Failed to add analyst: {str(e)}")

    st.divider()

    # List existing analysts
    analysts = db.get_all_analysts()

    if not analysts:
        st.info("👥 No analysts added yet. Add one above to get started.")
        return

    st.markdown(f"### Current Analysts ({len(analysts)})")

    for analyst in analysts:
        render_analyst_card(db, analyst)


def render_analyst_card(db: DatabaseManager, analyst):
    """Render a single analyst card with edit/delete options."""
    calendars = db.get_calendars_for_analyst(analyst.id)

    with st.container():
        col1, col2, col3 = st.columns([3, 1, 1])

        with col1:
            st.markdown(f"""
            <div style="
                background: #F5F5F5;
                border-radius: 12px;
                padding: 1rem;
                margin-bottom: 0.5rem;
            ">
                <div style="font-size: 1.1rem; font-weight: 600; color: #1a1a2e;">
                    👤 {analyst.name}
                </div>
                <div style="font-size: 0.9rem; color: #666; margin-top: 0.25rem;">
                    📅 {len(calendars)} calendar{'s' if len(calendars) != 1 else ''} linked
                    {f' • 📧 {analyst.email}' if analyst.email else ''}
                    {f' • 📱 {analyst.telegram_id}' if analyst.telegram_id else ''}
                </div>
            </div>
            """, unsafe_allow_html=True)

        with col2:
            # Edit button (toggle edit mode)
            if st.button("✏️ Edit", key=f"edit_analyst_{analyst.id}"):
                st.session_state[f"editing_analyst_{analyst.id}"] = True
                st.rerun()

        with col3:
            # Delete button with confirmation
            if st.session_state.get(f"confirm_delete_analyst_{analyst.id}"):
                if st.button("✅ Confirm", key=f"confirm_del_{analyst.id}", type="primary"):
                    db.delete_analyst(analyst.id)
                    st.session_state[f"confirm_delete_analyst_{analyst.id}"] = False
                    st.success(f"Deleted {analyst.name}")
                    st.rerun()
            else:
                if st.button("🗑️ Delete", key=f"del_analyst_{analyst.id}"):
                    st.session_state[f"confirm_delete_analyst_{analyst.id}"] = True
                    st.rerun()

        # Edit form (if editing)
        if st.session_state.get(f"editing_analyst_{analyst.id}"):
            with st.form(key=f"edit_form_{analyst.id}"):
                edit_name = st.text_input("Name", value=analyst.name)
                edit_email = st.text_input("Email", value=analyst.email or "")
                edit_telegram = st.text_input("Telegram ID", value=analyst.telegram_id or "")

                col1, col2 = st.columns(2)
                with col1:
                    if st.form_submit_button("💾 Save"):
                        db.update_analyst(
                            analyst.id,
                            name=edit_name,
                            email=edit_email if edit_email else None,
                            telegram_id=edit_telegram if edit_telegram else None
                        )
                        st.session_state[f"editing_analyst_{analyst.id}"] = False
                        st.success("Updated!")
                        st.rerun()
                with col2:
                    if st.form_submit_button("❌ Cancel"):
                        st.session_state[f"editing_analyst_{analyst.id}"] = False
                        st.rerun()

        st.markdown("---")


def render_calendar_links(db: DatabaseManager):
    """Render calendar-analyst linking section."""
    st.markdown("### Link Calendars to Analysts")
    st.caption("Associate calendars with analysts for availability tracking.")

    analysts = db.get_all_analysts()
    calendars = db.get_all_calendars()

    if not analysts:
        st.warning("👥 Add analysts first in the Analysts tab.")
        return

    if not calendars:
        st.warning("📅 Import calendars first using the sidebar.")
        return

    # Analyst selector
    analyst_options = {a.id: a.name for a in analysts}
    selected_analyst_id = st.selectbox(
        "Select Analyst",
        options=list(analyst_options.keys()),
        format_func=lambda x: analyst_options[x],
        key="link_analyst_select"
    )

    selected_analyst = next((a for a in analysts if a.id == selected_analyst_id), None)

    if selected_analyst:
        st.markdown(f"#### Calendars for {selected_analyst.name}")

        # Get current links
        current_links = db.get_analyst_calendar_links(selected_analyst_id)
        linked_calendar_ids = {link.calendar_id for link in current_links}
        primary_calendar_id = next(
            (link.calendar_id for link in current_links if link.is_primary),
            None
        )

        # Display calendars with checkboxes
        for calendar in calendars:
            col1, col2, col3 = st.columns([0.1, 0.7, 0.2])

            with col1:
                # Color dot
                st.markdown(
                    f'<div style="width:16px; height:16px; border-radius:50%; '
                    f'background-color:{calendar.color}; margin-top:4px;"></div>',
                    unsafe_allow_html=True
                )

            with col2:
                # Checkbox for linking
                is_linked = calendar.id in linked_calendar_ids
                checkbox_key = f"link_{selected_analyst_id}_{calendar.id}"

                new_linked = st.checkbox(
                    f"{calendar.name}",
                    value=is_linked,
                    key=checkbox_key
                )

                # Handle changes
                if new_linked != is_linked:
                    if new_linked:
                        db.link_analyst_to_calendar(selected_analyst_id, calendar.id)
                        st.toast(f"Linked {calendar.name}")
                    else:
                        db.unlink_analyst_from_calendar(selected_analyst_id, calendar.id)
                        st.toast(f"Unlinked {calendar.name}")
                    st.rerun()

            with col3:
                # Primary toggle
                if calendar.id in linked_calendar_ids:
                    is_primary = calendar.id == primary_calendar_id
                    if st.checkbox(
                        "Primary",
                        value=is_primary,
                        key=f"primary_{selected_analyst_id}_{calendar.id}",
                        help="Set as primary calendar"
                    ):
                        if not is_primary:
                            db.link_analyst_to_calendar(
                                selected_analyst_id,
                                calendar.id,
                                is_primary=True
                            )
                            st.toast(f"Set {calendar.name} as primary")
                            st.rerun()


def render_telegram_settings():
    """Render Telegram bot settings section."""
    st.markdown("### Telegram Bot Configuration")

    st.info("""
    The Telegram bot allows users to query analyst availability directly from Telegram.

    **Setup Steps:**
    1. Create a bot with [@BotFather](https://t.me/botfather) on Telegram
    2. Copy the bot token
    3. Set the environment variable: `TELEGRAM_BOT_TOKEN`
    4. (Optional) Set allowed chat IDs: `TELEGRAM_ALLOWED_CHAT_IDS`
    5. Run the bot: `python telegram_bot.py`
    """)

    st.code("""
# Set environment variables
export TELEGRAM_BOT_TOKEN="your_bot_token_here"
export TELEGRAM_ALLOWED_CHAT_IDS="123456789,987654321"  # Optional

# Run the bot
python telegram_bot.py
    """, language="bash")

    st.markdown("#### Bot Commands")

    commands = [
        ("/start", "Welcome message and help"),
        ("/analysts", "List all configured analysts"),
        ("/schedule <name>", "Show analyst's weekly calendar image"),
        ("/free <name>", "Find 3 available 1-hour slots"),
        ("/free <name> 2h", "Find 2-hour slots"),
        ("/busy <name>", "Show meeting statistics"),
        ("/mutual <name1>, <name2>", "Find mutual availability"),
    ]

    for cmd, desc in commands:
        st.markdown(f"- `{cmd}` - {desc}")

    st.markdown("#### Natural Language Examples")
    st.markdown("""
    - "give me 3 timeslots for Lee Euntek"
    - "schedule for Kim Minjun"
    - "when is Park free?"
    - "Lee Euntek 이번주"
    """)
