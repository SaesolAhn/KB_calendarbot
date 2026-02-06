"""
CalendarBot Availability View Page
Find available time slots for analysts.
"""
import streamlit as st
from datetime import date, timedelta

from backend.database import DatabaseManager
from backend.availability import AvailabilityFinder


def render_availability_view(db: DatabaseManager):
    """
    Render the availability finder page.

    Args:
        db: Database manager instance
    """
    st.markdown("""
    <div style="margin-bottom: 1.5rem;">
        <h1 style="margin: 0; font-size: 2rem; font-weight: 600;">🔍 Find Available Time</h1>
        <p style="margin: 0.5rem 0 0 0; color: #666;">
            Find free time slots for analysts based on their calendar
        </p>
    </div>
    """, unsafe_allow_html=True)

    # Get analysts
    analysts = db.get_all_analysts()

    if not analysts:
        st.warning(
            "👥 No analysts configured yet.\n\n"
            "Go to **Settings** to add analysts and link them to calendars."
        )
        return

    # Search form
    col1, col2 = st.columns([2, 1])

    with col1:
        # Analyst selection
        analyst_options = {a.id: a.name for a in analysts}
        selected_analyst_id = st.selectbox(
            "Select Analyst",
            options=list(analyst_options.keys()),
            format_func=lambda x: analyst_options[x],
            key="availability_analyst_select"
        )

    with col2:
        # Duration selection
        duration_options = {
            30: "30 minutes",
            60: "1 hour",
            90: "1.5 hours",
            120: "2 hours"
        }
        selected_duration = st.selectbox(
            "Meeting Duration",
            options=list(duration_options.keys()),
            format_func=lambda x: duration_options[x],
            index=1,  # Default to 1 hour
            key="availability_duration_select"
        )

    # Date range
    col1, col2, col3 = st.columns([1, 1, 1])

    with col1:
        start_date = st.date_input(
            "From",
            value=date.today(),
            key="availability_start_date"
        )

    with col2:
        end_date = st.date_input(
            "To",
            value=date.today() + timedelta(days=7),
            key="availability_end_date"
        )

    with col3:
        num_slots = st.number_input(
            "Max Slots",
            min_value=1,
            max_value=10,
            value=5,
            key="availability_num_slots"
        )

    # Find button
    if st.button("🔍 Find Available Slots", type="primary", use_container_width=True):
        finder = AvailabilityFinder(db)

        # Get selected analyst name
        selected_analyst = next((a for a in analysts if a.id == selected_analyst_id), None)

        if selected_analyst:
            with st.spinner(f"Searching for available slots for {selected_analyst.name}..."):
                slots = finder.find_free_slots(
                    analyst_name=selected_analyst.name,
                    duration_minutes=selected_duration,
                    num_slots=num_slots,
                    start_date=start_date,
                    end_date=end_date
                )

                st.session_state.availability_results = {
                    "analyst": selected_analyst.name,
                    "slots": slots,
                    "duration": selected_duration
                }

    # Display results
    if st.session_state.get("availability_results"):
        results = st.session_state.availability_results
        st.divider()

        if not results["slots"]:
            st.warning(
                f"😔 No available {results['duration']}-minute slots found for "
                f"**{results['analyst']}** in the selected date range."
            )
        else:
            st.success(f"Found {len(results['slots'])} available slot(s) for **{results['analyst']}**")

            for i, slot in enumerate(results["slots"], 1):
                render_slot_card(i, slot)

    st.divider()

    # Mutual availability section
    st.markdown("### 👥 Find Mutual Availability")
    st.caption("Find time when multiple analysts are available")

    # Multi-select analysts
    selected_analyst_ids = st.multiselect(
        "Select Analysts",
        options=[a.id for a in analysts],
        format_func=lambda x: analyst_options[x],
        key="mutual_analyst_select"
    )

    if len(selected_analyst_ids) >= 2:
        if st.button("🔍 Find Mutual Time", use_container_width=True):
            finder = AvailabilityFinder(db)
            selected_names = [analyst_options[aid] for aid in selected_analyst_ids]

            with st.spinner(f"Finding mutual availability for {', '.join(selected_names)}..."):
                slots = finder.find_mutual_availability(
                    analyst_names=selected_names,
                    duration_minutes=selected_duration,
                    num_slots=5,
                    start_date=start_date,
                    end_date=end_date
                )

                if not slots:
                    st.warning(
                        f"😔 No mutual availability found for "
                        f"**{', '.join(selected_names)}** in the selected date range."
                    )
                else:
                    st.success(
                        f"Found {len(slots)} mutual slot(s) for **{', '.join(selected_names)}**"
                    )
                    for i, slot in enumerate(slots, 1):
                        render_slot_card(i, slot)
    elif selected_analyst_ids:
        st.info("Select at least 2 analysts to find mutual availability.")


def render_slot_card(index: int, slot):
    """Render a single time slot as a card."""
    # Format the slot
    day_name = slot.start.strftime("%A")
    date_str = slot.start.strftime("%B %d, %Y")
    time_str = f"{slot.start.strftime('%H:%M')} - {slot.end.strftime('%H:%M')}"

    duration_str = f"{slot.duration_minutes} min" if slot.duration_minutes < 60 else f"{slot.duration_minutes // 60}h"

    st.markdown(f"""
    <div style="
        background: linear-gradient(135deg, #E8F5E9 0%, #C8E6C9 100%);
        border-left: 4px solid #4CAF50;
        border-radius: 0 12px 12px 0;
        padding: 1rem 1.5rem;
        margin: 0.75rem 0;
        display: flex;
        justify-content: space-between;
        align-items: center;
    ">
        <div>
            <div style="font-size: 1.1rem; font-weight: 600; color: #1B5E20; margin-bottom: 0.25rem;">
                {index}. {day_name}, {date_str}
            </div>
            <div style="font-size: 1rem; color: #2E7D32;">
                🕐 {time_str}
            </div>
        </div>
        <div style="
            background: #4CAF50;
            color: white;
            padding: 0.5rem 1rem;
            border-radius: 20px;
            font-weight: 500;
        ">
            {duration_str} available
        </div>
    </div>
    """, unsafe_allow_html=True)
