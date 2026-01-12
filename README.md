# CalendarBot 📅

Interactive calendar application for viewing, comparing, and managing ICS calendar files.

## Features

- **Multi-Calendar Support**: Import multiple ICS files and toggle their visibility
- **Interactive Calendar View**: FullCalendar.js-powered interface with month/week/day views
- **Diff & Changelog**: Compare calendar versions and track changes over time
- **PDF Export**: Export calendar views and diff reports to PDF
- **Persistent Storage**: SQLite database saves your calendars between sessions

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the Application

```bash
streamlit run app.py
```

The app will open in your browser at `http://localhost:8501`

## Usage

### Importing Calendars

1. Use the sidebar to upload ICS files
2. Each calendar gets a unique color automatically
3. Toggle visibility using checkboxes

### Comparing Calendar Versions

1. Navigate to "Diff View" using the sidebar
2. Upload old and new versions of a calendar
3. Set the date range filter
4. Click "Compare Files" to see changes

### Keyboard Shortcuts (Calendar View)

- **←/→**: Navigate to previous/next period
- **T**: Jump to today

## Project Structure

```
calendarbot/
├── app.py                  # Streamlit entry point
├── config.py               # Application configuration
├── requirements.txt        # Python dependencies
├── backend/
│   ├── database.py         # SQLite models & operations
│   ├── ics_parser.py       # ICS file parsing
│   ├── diff_engine.py      # Calendar comparison logic
│   ├── pdf_exporter.py     # PDF generation
│   └── utils.py            # Timezone & locale helpers
├── frontend/
│   ├── pages/
│   │   ├── calendar_view.py
│   │   └── diff_view.py
│   ├── components/
│   │   ├── fullcalendar.py
│   │   ├── sidebar.py
│   │   └── event_modal.py
│   └── styles/
│       └── custom.css
├── data/                   # SQLite database storage
└── uploads/                # Uploaded ICS files
```

## Legacy Script

The original `CALENDARBOT_v8.py` is preserved for reference. It uses:
- Matplotlib for static visualization
- Tkinter for file selection dialogs
- A folder-based workflow (new/ → old/)

## Technologies

- **Frontend**: Streamlit + FullCalendar.js
- **Backend**: Python, SQLAlchemy
- **Database**: SQLite
- **PDF Generation**: ReportLab

## Requirements

- Python 3.9+
- See `requirements.txt` for full dependency list

## License

MIT License
