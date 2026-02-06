# CalendarBot 📅

Multi-platform calendar management system with Telegram bot integration for analyst schedule queries.

## Features

- **Multi-Calendar Support**: Import multiple ICS files and toggle their visibility
- **Interactive Calendar View**: FullCalendar.js-powered interface with month/week/day views
- **Analyst Management**: Link calendars to analysts for availability tracking
- **Availability Finder**: Find free time slots for analysts (7 AM - 6 PM, weekdays)
- **Telegram Bot**: Query schedules via Telegram with natural language support
- **REST API**: FastAPI backend for external integrations
- **Diff & Changelog**: Compare calendar versions and track changes over time
- **Calendar Image Generation**: Week view images for Telegram responses

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your Telegram bot token
```

### 3. Run All Services

```bash
python run.py
```

Or run individual services:

```bash
streamlit run app.py              # Web UI on port 8501
uvicorn api:app --reload          # API on port 8000
python telegram_bot.py            # Telegram bot
```

## Services

| Service | URL | Description |
|---------|-----|-------------|
| Web UI | http://localhost:8501 | Streamlit calendar interface |
| API | http://localhost:8000 | FastAPI REST endpoints |
| API Docs | http://localhost:8000/docs | Swagger documentation |

## Telegram Bot Commands

| Command | Description |
|---------|-------------|
| `/start` | Welcome message and help |
| `/analysts` | List all configured analysts |
| `/schedule <name>` | Show weekly calendar image |
| `/free <name>` | Find 3 available 1-hour slots |
| `/free <name> 2h` | Find 2-hour slots |
| `/busy <name>` | Show meeting statistics |
| `/mutual <n1>, <n2>` | Find mutual availability |

**Natural language examples:**
- "give me 3 timeslots for Lee Euntek"
- "schedule for Kim Minjun"
- "when is Park free?"

## API Endpoints

```
GET  /api/analysts                     # List all analysts
GET  /api/analysts/{name}/availability # Find free slots
GET  /api/analysts/{name}/image        # Get calendar image
GET  /api/analysts/{name}/events       # Get analyst's events
GET  /api/mutual-availability          # Find mutual availability
```

## Project Structure

```
calendarbot/
├── app.py                  # Streamlit entry point
├── api.py                  # FastAPI REST API
├── telegram_bot.py         # Telegram bot
├── run.py                  # Multi-service launcher
├── config.py               # Configuration
├── backend/
│   ├── database.py         # SQLAlchemy models (Calendar, Event, Analyst)
│   ├── availability.py     # AvailabilityFinder service
│   ├── image_generator.py  # Calendar image generation
│   ├── ics_parser.py       # ICS file parsing
│   ├── diff_engine.py      # Calendar comparison
│   └── pdf_exporter.py     # PDF generation
├── frontend/
│   ├── pages/
│   │   ├── calendar_view.py
│   │   ├── all_calendars_view.py
│   │   ├── diff_view.py
│   │   ├── availability_view.py
│   │   └── settings_view.py
│   ├── components/
│   │   ├── fullcalendar.py
│   │   └── sidebar.py
│   └── styles/
│       └── custom.css
├── data/                   # SQLite database
└── uploads/                # Uploaded ICS files
```

## Configuration

Default settings (configurable in `config.py`):
- **Timezone**: Asia/Seoul
- **Working Hours**: 7 AM - 6 PM
- **Weekends**: Excluded from availability

## Technologies

- **Frontend**: Streamlit + FullCalendar.js
- **API**: FastAPI + Pydantic
- **Bot**: python-telegram-bot
- **Database**: SQLite + SQLAlchemy
- **Image Generation**: Matplotlib
- **PDF Export**: ReportLab

## Requirements

- Python 3.9+
- See `requirements.txt` for full dependency list

## License

MIT License
