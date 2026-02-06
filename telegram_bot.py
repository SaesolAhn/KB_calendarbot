"""
CalendarBot Telegram Bot
Telegram bot for querying analyst schedules and availability.

Usage:
    /start - Welcome message and help
    /analysts - List all analysts
    /schedule <name> - Show analyst's week calendar
    /free <name> [duration] - Find available time slots
    /busy <name> - Show busy summary

Natural language:
    "give me 3 timeslots for Lee Euntek"
    "schedule for Kim Minjun"
    "Lee Euntek 이번주"
"""
import os
import io
import re
import logging
from datetime import date, timedelta
from typing import Optional, List

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

from backend.database import DatabaseManager
from backend.availability import AvailabilityFinder
from backend.image_generator import CalendarImageGenerator
from config import DEFAULT_TIMEZONE

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Initialize services
db = DatabaseManager()


def get_allowed_chat_ids() -> List[int]:
    """Get list of allowed chat IDs from environment."""
    chat_ids_str = os.getenv("TELEGRAM_ALLOWED_CHAT_IDS", "")
    if not chat_ids_str:
        return []  # Empty means allow all (for development)
    return [int(cid.strip()) for cid in chat_ids_str.split(",") if cid.strip()]


def is_authorized(chat_id: int) -> bool:
    """Check if a chat is authorized to use the bot."""
    allowed = get_allowed_chat_ids()
    if not allowed:
        return True  # Allow all if not configured
    return chat_id in allowed


# ============ Command Handlers ============

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /start command."""
    if not is_authorized(update.effective_chat.id):
        await update.message.reply_text("⛔ Sorry, you are not authorized to use this bot.")
        return

    welcome_text = """👋 Welcome to CalendarBot!

I can help you find available time slots and view schedules for analysts.

**Commands:**
/analysts - List all analysts
/schedule <name> - Show weekly calendar
/free <name> - Find 3 available slots
/free <name> 2h - Find slots for 2-hour meetings
/busy <name> - Show busy summary

**Natural language:**
Just type something like:
• "give me 3 timeslots for Lee Euntek"
• "schedule for Kim Minjun"
• "when is Park free?"

Type /help for more info.
"""
    await update.message.reply_text(welcome_text, parse_mode='Markdown')


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /help command."""
    if not is_authorized(update.effective_chat.id):
        return

    help_text = """📚 **CalendarBot Help**

**Finding Available Time:**
`/free Lee Euntek` - Find 3 available 1-hour slots
`/free Lee Euntek 30` - Find 30-minute slots
`/free Lee Euntek 2h` - Find 2-hour slots

**Viewing Schedules:**
`/schedule Lee Euntek` - View weekly calendar image
`/busy Lee Euntek` - See meeting statistics

**Multiple Analysts:**
`/mutual Lee Euntek, Kim Minjun` - Find time when both are free

**Tips:**
• Names can be partial (e.g., "Lee" instead of "Lee Euntek")
• Korean names work too (e.g., "이은택")
• The bot searches 7 days ahead by default
"""
    await update.message.reply_text(help_text, parse_mode='Markdown')


async def analysts_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /analysts command - list all analysts."""
    if not is_authorized(update.effective_chat.id):
        return

    analysts = db.get_all_analysts()

    if not analysts:
        await update.message.reply_text(
            "📭 No analysts configured yet.\n"
            "Add analysts through the web interface first."
        )
        return

    text = "👥 **Available Analysts:**\n\n"
    for analyst in analysts:
        calendars = db.get_calendars_for_analyst(analyst.id)
        text += f"• **{analyst.name}** ({len(calendars)} calendar{'s' if len(calendars) != 1 else ''})\n"

    text += "\nUse `/free <name>` to find available slots."
    await update.message.reply_text(text, parse_mode='Markdown')


async def schedule_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /schedule command - show calendar image."""
    if not is_authorized(update.effective_chat.id):
        return

    # Extract analyst name from args
    if not context.args:
        await update.message.reply_text(
            "Please specify an analyst name.\n"
            "Example: `/schedule Lee Euntek`",
            parse_mode='Markdown'
        )
        return

    analyst_name = " ".join(context.args)
    await send_schedule_image(update, analyst_name)


async def send_schedule_image(update: Update, analyst_name: str):
    """Generate and send schedule image for an analyst."""
    analyst = db.get_analyst_by_name(analyst_name)

    if not analyst:
        await update.message.reply_text(
            f"❓ Analyst '{analyst_name}' not found.\n"
            "Use /analysts to see available names."
        )
        return

    # Check if analyst has calendars
    calendars = db.get_calendars_for_analyst(analyst.id)
    if not calendars:
        await update.message.reply_text(
            f"📭 {analyst.name} has no calendars linked.\n"
            "Link calendars through the web interface."
        )
        return

    # Send "generating" message
    status_msg = await update.message.reply_text("🔄 Generating calendar image...")

    try:
        generator = CalendarImageGenerator(db)
        image_bytes = generator.generate_week_view(
            analyst_id=analyst.id,
            analyst_name=analyst.name,
            center_date=date.today()
        )

        # Delete status message
        await status_msg.delete()

        # Send image
        await update.message.reply_photo(
            photo=io.BytesIO(image_bytes),
            caption=f"📅 {analyst.name}'s Schedule\nWeek of {date.today().strftime('%B %d, %Y')}"
        )

    except Exception as e:
        logger.error(f"Error generating image: {e}")
        await status_msg.edit_text(f"❌ Error generating image: {str(e)}")


async def free_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /free command - find available time slots."""
    if not is_authorized(update.effective_chat.id):
        return

    if not context.args:
        await update.message.reply_text(
            "Please specify an analyst name.\n"
            "Example: `/free Lee Euntek`\n"
            "Or with duration: `/free Lee Euntek 2h`",
            parse_mode='Markdown'
        )
        return

    # Parse args - last arg might be duration
    args = context.args
    duration = 60  # Default 1 hour

    # Check if last arg is a duration
    last_arg = args[-1].lower()
    if re.match(r'^\d+h?$', last_arg) or re.match(r'^\d+min$', last_arg):
        if 'h' in last_arg:
            duration = int(last_arg.replace('h', '')) * 60
        elif 'min' in last_arg:
            duration = int(last_arg.replace('min', ''))
        else:
            # Just a number - assume minutes if small, hours if 1-4
            num = int(last_arg)
            duration = num * 60 if num <= 4 else num
        args = args[:-1]

    analyst_name = " ".join(args)
    await send_availability(update, analyst_name, duration)


async def send_availability(update: Update, analyst_name: str, duration_minutes: int = 60):
    """Find and send available time slots."""
    analyst = db.get_analyst_by_name(analyst_name)

    if not analyst:
        await update.message.reply_text(
            f"❓ Analyst '{analyst_name}' not found.\n"
            "Use /analysts to see available names."
        )
        return

    finder = AvailabilityFinder(db)
    slots = finder.find_free_slots(
        analyst_name=analyst.name,
        duration_minutes=duration_minutes,
        num_slots=3,
        start_date=date.today(),
        end_date=date.today() + timedelta(days=7)
    )

    if not slots:
        await update.message.reply_text(
            f"😔 No available {duration_minutes}-minute slots found for {analyst.name} "
            f"in the next 7 days."
        )
        return

    # Format response
    duration_str = f"{duration_minutes} min" if duration_minutes < 60 else f"{duration_minutes // 60} hour{'s' if duration_minutes >= 120 else ''}"

    text = f"📅 **Available {duration_str} slots for {analyst.name}:**\n\n"

    for i, slot in enumerate(slots, 1):
        text += f"{i}. {slot.format_slot()}\n"

    text += f"\n_Searched: {date.today().strftime('%m/%d')} - {(date.today() + timedelta(days=7)).strftime('%m/%d')}_"

    # Add button to view schedule
    keyboard = [
        [InlineKeyboardButton("📊 View Calendar", callback_data=f"schedule_{analyst.id}")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    await update.message.reply_text(text, parse_mode='Markdown', reply_markup=reply_markup)


async def busy_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /busy command - show busy summary."""
    if not is_authorized(update.effective_chat.id):
        return

    if not context.args:
        await update.message.reply_text(
            "Please specify an analyst name.\n"
            "Example: `/busy Lee Euntek`",
            parse_mode='Markdown'
        )
        return

    analyst_name = " ".join(context.args)
    finder = AvailabilityFinder(db)
    summary = finder.get_analyst_busy_summary(analyst_name)

    if "error" in summary:
        await update.message.reply_text(f"❓ {summary['error']}")
        return

    text = f"""📊 **{summary['analyst']}'s Week Summary**

📅 Week of {summary['week_of']}
🗓️ Total meetings: **{summary['total_meetings']}**
⏱️ Total hours: **{summary['total_hours']}h**
📈 Average per day: **{summary['avg_per_day']}**
"""

    if summary['busiest_day']:
        text += f"🔥 Busiest day: **{summary['busiest_day']}**"

    await update.message.reply_text(text, parse_mode='Markdown')


async def mutual_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle /mutual command - find mutual availability."""
    if not is_authorized(update.effective_chat.id):
        return

    if not context.args:
        await update.message.reply_text(
            "Please specify analyst names separated by comma.\n"
            "Example: `/mutual Lee Euntek, Kim Minjun`",
            parse_mode='Markdown'
        )
        return

    # Parse comma-separated names
    full_text = " ".join(context.args)
    names = [n.strip() for n in full_text.split(",")]

    if len(names) < 2:
        await update.message.reply_text("Please specify at least 2 analysts.")
        return

    finder = AvailabilityFinder(db)
    slots = finder.find_mutual_availability(
        analyst_names=names,
        duration_minutes=60,
        num_slots=3
    )

    if not slots:
        await update.message.reply_text(
            f"😔 No mutual availability found for {', '.join(names)} in the next 7 days."
        )
        return

    text = f"📅 **Mutual availability for {', '.join(names)}:**\n\n"

    for i, slot in enumerate(slots, 1):
        text += f"{i}. {slot.format_slot()}\n"

    await update.message.reply_text(text, parse_mode='Markdown')


# ============ Callback Query Handler ============

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline button callbacks."""
    query = update.callback_query
    await query.answer()

    data = query.data

    if data.startswith("schedule_"):
        analyst_id = int(data.split("_")[1])
        analyst = db.get_analyst(analyst_id)

        if analyst:
            # Generate and send image
            try:
                generator = CalendarImageGenerator(db)
                image_bytes = generator.generate_week_view(
                    analyst_id=analyst.id,
                    analyst_name=analyst.name,
                    center_date=date.today()
                )

                await query.message.reply_photo(
                    photo=io.BytesIO(image_bytes),
                    caption=f"📅 {analyst.name}'s Schedule"
                )
            except Exception as e:
                logger.error(f"Error generating image: {e}")
                await query.message.reply_text(f"❌ Error: {str(e)}")


# ============ Natural Language Handler ============

async def natural_language_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle natural language queries."""
    if not is_authorized(update.effective_chat.id):
        return

    text = update.message.text.lower()

    # Patterns to match
    # "timeslot for X", "free time for X", "available for X"
    availability_patterns = [
        r'(?:timeslot|time slot|free time|available|availability|when is|가능한 시간|시간 있).*?(?:for |of |)([a-zA-Z가-힣\s]+)',
        r'([a-zA-Z가-힣]+)\s*(?:free|available|가능|시간)',
    ]

    # "schedule for X", "calendar for X"
    schedule_patterns = [
        r'(?:schedule|calendar|일정).*?(?:for |of |)([a-zA-Z가-힣\s]+)',
        r'([a-zA-Z가-힣]+)\s*(?:schedule|calendar|이번주|일정)',
    ]

    # Try availability patterns
    for pattern in availability_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            if name and len(name) > 1:
                await send_availability(update, name)
                return

    # Try schedule patterns
    for pattern in schedule_patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            name = match.group(1).strip()
            if name and len(name) > 1:
                await send_schedule_image(update, name)
                return

    # If no pattern matched, give a hint
    await update.message.reply_text(
        "🤔 I'm not sure what you're asking.\n\n"
        "Try:\n"
        "• `/free <name>` to find available slots\n"
        "• `/schedule <name>` to view calendar\n"
        "• `/analysts` to see who's available",
        parse_mode='Markdown'
    )


# ============ Error Handler ============

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle errors."""
    logger.error(f"Error: {context.error}", exc_info=context.error)

    if update and update.effective_message:
        await update.effective_message.reply_text(
            "❌ An error occurred. Please try again later."
        )


# ============ Main ============

def main():
    """Start the bot."""
    # Get token from environment
    token = os.getenv("TELEGRAM_BOT_TOKEN")

    if not token:
        logger.error("TELEGRAM_BOT_TOKEN environment variable not set!")
        logger.info("Set it with: export TELEGRAM_BOT_TOKEN='your_token_here'")
        return

    # Create application
    application = Application.builder().token(token).build()

    # Add command handlers
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("analysts", analysts_command))
    application.add_handler(CommandHandler("schedule", schedule_command))
    application.add_handler(CommandHandler("free", free_command))
    application.add_handler(CommandHandler("busy", busy_command))
    application.add_handler(CommandHandler("mutual", mutual_command))

    # Add callback query handler for buttons
    application.add_handler(CallbackQueryHandler(button_callback))

    # Add natural language handler (for non-command messages)
    application.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND,
        natural_language_handler
    ))

    # Add error handler
    application.add_error_handler(error_handler)

    # Start polling
    logger.info("Starting CalendarBot Telegram bot...")
    logger.info(f"Allowed chat IDs: {get_allowed_chat_ids() or 'ALL (development mode)'}")

    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
