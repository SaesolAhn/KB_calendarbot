# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run all services (Streamlit + API + Telegram bot)
python run.py

# Run individual services
streamlit run app.py              # Web UI on port 8501
uvicorn api:app --reload          # API on port 8000
python telegram_bot.py            # Telegram bot

# Run without Telegram
python run.py --no-telegram
```

No test suite exists yet. The project has no linter or formatter configured.

## Architecture (v2.0)

CalendarBot is a multi-platform calendar management system with:
- **Streamlit Web UI** - Interactive calendar viewing and management
- **FastAPI Backend** - REST API for external integrations
- **Telegram Bot** - Query analyst availability via Telegram

Default locale is Korean (`Asia/Seoul` timezone), working hours 7 AM - 6 PM.

### Backend (`backend/`)

- **database.py** - SQLAlchemy ORM with SQLite. Models:
  - `Calendar`, `Event`, `Snapshot`, `DiffSummary` (original)
  - `Analyst`, `AnalystCalendar` (v2.0 - links analysts to calendars)
  - `DatabaseManager` handles all DB operations
- **ics_parser.py** - `ICSParser` parses ICS files, handles recurring events (RRULE, EXDATE), timezone conversion
- **diff_engine.py** - `DiffEngine` compares ICS files, produces `DiffReport`/`DiffEntry` dataclasses
- **availability.py** (v2.0) - `AvailabilityFinder` finds free time slots for analysts within working hours
- **image_generator.py** (v2.0) - `CalendarImageGenerator` creates matplotlib-based week view PNGs
- **pdf_exporter.py** - `PDFExporter` generates A3 landscape PDFs via ReportLab

### Frontend (`frontend/`)

- **components/sidebar.py** - Navigation, calendar management, ZIP import
- **components/fullcalendar.py** - FullCalendar.js v6.1.10 wrapper
- **pages/calendar_view.py** - Main multi-calendar view
- **pages/all_calendars_view.py** - Individual calendar sections
- **pages/diff_view.py** - Compare ICS file versions
- **pages/availability_view.py** (v2.0) - Find available time slots for analysts
- **pages/settings_view.py** (v2.0) - Manage analysts and calendar links

### API (`api.py`) - v2.0

FastAPI REST endpoints:
- `GET /api/analysts` - List analysts
- `GET /api/analysts/{name}/availability` - Find free slots
- `GET /api/analysts/{name}/image` - Generate calendar image
- `GET /api/analysts/{name}/events` - Get analyst's events
- `GET /api/mutual-availability` - Find mutual availability

### Telegram Bot (`telegram_bot.py`) - v2.0

Commands: `/start`, `/analysts`, `/schedule <name>`, `/free <name>`, `/busy <name>`, `/mutual <n1>, <n2>`

Natural language: "give me 3 timeslots for Lee Euntek", "schedule for Kim Minjun"

### Key Data Flow

1. **Calendar Import**: ZIP upload → `ICSParser` → selection modal → `Calendar` + `Event` records + `Snapshot`
2. **Analyst Setup**: Create analyst via Settings → link calendars to analyst
3. **Availability Query**: `AvailabilityFinder.find_free_slots()` → gaps in busy blocks within working hours
4. **Telegram Query**: Natural language → parse analyst name → `AvailabilityFinder` → formatted response + optional calendar image

### Configuration (`config.py`)

- Paths: `BASE_DIR`, `DATA_DIR`, `UPLOADS_DIR`, `DATABASE_PATH`
- Display: `DEFAULT_START_HOUR` (7), `DEFAULT_END_HOUR` (18), `DEFAULT_TIMEZONE` ("Asia/Seoul")
- Telegram: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_CHAT_IDS` (env vars)
- Availability: `DEFAULT_WORK_START_HOUR`, `DEFAULT_WORK_END_HOUR`, `EXCLUDE_WEEKENDS`

### Environment Variables

```bash
TELEGRAM_BOT_TOKEN=your_bot_token        # Required for Telegram bot
TELEGRAM_ALLOWED_CHAT_IDS=123,456        # Optional: restrict access
```
