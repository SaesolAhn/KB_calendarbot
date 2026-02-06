"""
CalendarBot API
FastAPI REST API for external integrations (Telegram bot, etc.)
"""
import io
from datetime import date, datetime, timedelta
from typing import List, Optional

from fastapi import FastAPI, HTTPException, UploadFile, File, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from backend.database import DatabaseManager
from backend.availability import AvailabilityFinder, TimeSlot
from backend.image_generator import CalendarImageGenerator
from config import DEFAULT_TIMEZONE

# Initialize FastAPI app
app = FastAPI(
    title="CalendarBot API",
    description="REST API for calendar management and availability queries",
    version="2.0.0"
)

# Initialize database
db = DatabaseManager()


# Pydantic models for request/response
class AnalystCreate(BaseModel):
    name: str
    email: Optional[str] = None
    telegram_id: Optional[str] = None


class AnalystResponse(BaseModel):
    id: int
    name: str
    email: Optional[str]
    telegram_id: Optional[str]
    calendar_count: int = 0


class CalendarResponse(BaseModel):
    id: int
    name: str
    color: str
    visible: bool
    event_count: int = 0


class TimeSlotResponse(BaseModel):
    start: str
    end: str
    duration_minutes: int
    formatted: str


class AvailabilityResponse(BaseModel):
    analyst: str
    slots: List[TimeSlotResponse]
    search_range: dict


class BusySummaryResponse(BaseModel):
    analyst: str
    week_of: str
    total_meetings: int
    total_hours: float
    avg_per_day: float
    busiest_day: Optional[str]


# Health check
@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy", "version": "2.0.0"}


# ============ Analyst endpoints ============

@app.get("/api/analysts", response_model=List[AnalystResponse])
async def list_analysts():
    """Get all analysts."""
    analysts = db.get_all_analysts()
    result = []
    for analyst in analysts:
        links = db.get_analyst_calendar_links(analyst.id)
        result.append(AnalystResponse(
            id=analyst.id,
            name=analyst.name,
            email=analyst.email,
            telegram_id=analyst.telegram_id,
            calendar_count=len(links)
        ))
    return result


@app.post("/api/analysts", response_model=AnalystResponse)
async def create_analyst(analyst: AnalystCreate):
    """Create a new analyst."""
    try:
        new_analyst = db.create_analyst(
            name=analyst.name,
            email=analyst.email,
            telegram_id=analyst.telegram_id
        )
        return AnalystResponse(
            id=new_analyst.id,
            name=new_analyst.name,
            email=new_analyst.email,
            telegram_id=new_analyst.telegram_id,
            calendar_count=0
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/analysts/{name}", response_model=AnalystResponse)
async def get_analyst(name: str):
    """Get an analyst by name."""
    analyst = db.get_analyst_by_name(name)
    if not analyst:
        raise HTTPException(status_code=404, detail=f"Analyst '{name}' not found")

    links = db.get_analyst_calendar_links(analyst.id)
    return AnalystResponse(
        id=analyst.id,
        name=analyst.name,
        email=analyst.email,
        telegram_id=analyst.telegram_id,
        calendar_count=len(links)
    )


@app.get("/api/analysts/{name}/calendars", response_model=List[CalendarResponse])
async def get_analyst_calendars(name: str):
    """Get all calendars for an analyst."""
    analyst = db.get_analyst_by_name(name)
    if not analyst:
        raise HTTPException(status_code=404, detail=f"Analyst '{name}' not found")

    calendars = db.get_calendars_for_analyst(analyst.id)
    result = []
    for cal in calendars:
        events = db.get_events_for_calendar(cal.id)
        result.append(CalendarResponse(
            id=cal.id,
            name=cal.name,
            color=cal.color,
            visible=cal.visible,
            event_count=len(events)
        ))
    return result


@app.post("/api/analysts/{name}/calendars/{calendar_id}")
async def link_calendar_to_analyst(
    name: str,
    calendar_id: int,
    is_primary: bool = Query(False)
):
    """Link a calendar to an analyst."""
    analyst = db.get_analyst_by_name(name)
    if not analyst:
        raise HTTPException(status_code=404, detail=f"Analyst '{name}' not found")

    calendar = db.get_calendar(calendar_id)
    if not calendar:
        raise HTTPException(status_code=404, detail=f"Calendar {calendar_id} not found")

    link = db.link_analyst_to_calendar(analyst.id, calendar_id, is_primary)
    return {"message": "Calendar linked successfully", "link_id": link.id}


# ============ Availability endpoints ============

@app.get("/api/analysts/{name}/availability", response_model=AvailabilityResponse)
async def get_availability(
    name: str,
    duration: int = Query(60, description="Required slot duration in minutes"),
    slots: int = Query(3, description="Number of slots to return"),
    days: int = Query(7, description="Number of days to search ahead")
):
    """Find available time slots for an analyst."""
    finder = AvailabilityFinder(db)

    start_date = date.today()
    end_date = start_date + timedelta(days=days)

    free_slots = finder.find_free_slots(
        analyst_name=name,
        duration_minutes=duration,
        num_slots=slots,
        start_date=start_date,
        end_date=end_date
    )

    if not free_slots:
        # Check if analyst exists
        analyst = db.get_analyst_by_name(name)
        if not analyst:
            raise HTTPException(status_code=404, detail=f"Analyst '{name}' not found")

    return AvailabilityResponse(
        analyst=name,
        slots=[
            TimeSlotResponse(
                start=slot.start.isoformat(),
                end=slot.end.isoformat(),
                duration_minutes=slot.duration_minutes,
                formatted=slot.format_slot()
            )
            for slot in free_slots
        ],
        search_range={
            "start": start_date.isoformat(),
            "end": end_date.isoformat(),
            "duration_requested": duration
        }
    )


@app.get("/api/analysts/{name}/busy", response_model=BusySummaryResponse)
async def get_busy_summary(name: str):
    """Get busy summary for an analyst."""
    finder = AvailabilityFinder(db)
    summary = finder.get_analyst_busy_summary(name)

    if "error" in summary:
        raise HTTPException(status_code=404, detail=summary["error"])

    return BusySummaryResponse(
        analyst=summary["analyst"],
        week_of=summary["week_of"],
        total_meetings=summary["total_meetings"],
        total_hours=summary["total_hours"],
        avg_per_day=summary["avg_per_day"],
        busiest_day=summary.get("busiest_day")
    )


@app.get("/api/mutual-availability", response_model=AvailabilityResponse)
async def get_mutual_availability(
    analysts: str = Query(..., description="Comma-separated analyst names"),
    duration: int = Query(60, description="Required slot duration in minutes"),
    slots: int = Query(3, description="Number of slots to return"),
    days: int = Query(7, description="Number of days to search ahead")
):
    """Find mutual availability for multiple analysts."""
    analyst_names = [name.strip() for name in analysts.split(",")]

    finder = AvailabilityFinder(db)
    start_date = date.today()
    end_date = start_date + timedelta(days=days)

    free_slots = finder.find_mutual_availability(
        analyst_names=analyst_names,
        duration_minutes=duration,
        num_slots=slots,
        start_date=start_date,
        end_date=end_date
    )

    return AvailabilityResponse(
        analyst=", ".join(analyst_names),
        slots=[
            TimeSlotResponse(
                start=slot.start.isoformat(),
                end=slot.end.isoformat(),
                duration_minutes=slot.duration_minutes,
                formatted=slot.format_slot()
            )
            for slot in free_slots
        ],
        search_range={
            "start": start_date.isoformat(),
            "end": end_date.isoformat(),
            "duration_requested": duration
        }
    )


# ============ Calendar image endpoints ============

@app.get("/api/analysts/{name}/image")
async def get_calendar_image(
    name: str,
    view: str = Query("week", description="View type: week or month"),
    date_str: Optional[str] = Query(None, description="Center date (YYYY-MM-DD)")
):
    """Generate and return a calendar image for an analyst."""
    analyst = db.get_analyst_by_name(name)
    if not analyst:
        raise HTTPException(status_code=404, detail=f"Analyst '{name}' not found")

    # Parse date
    center_date = date.today()
    if date_str:
        try:
            center_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid date format. Use YYYY-MM-DD")

    try:
        generator = CalendarImageGenerator(db)
        image_bytes = generator.generate_week_view(
            analyst_id=analyst.id,
            analyst_name=analyst.name,
            center_date=center_date
        )

        return StreamingResponse(
            io.BytesIO(image_bytes),
            media_type="image/png",
            headers={"Content-Disposition": f"inline; filename={name}_calendar.png"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Image generation failed: {str(e)}")


# ============ Calendar management endpoints ============

@app.get("/api/calendars", response_model=List[CalendarResponse])
async def list_calendars():
    """Get all calendars."""
    calendars = db.get_all_calendars()
    result = []
    for cal in calendars:
        events = db.get_events_for_calendar(cal.id)
        result.append(CalendarResponse(
            id=cal.id,
            name=cal.name,
            color=cal.color,
            visible=cal.visible,
            event_count=len(events)
        ))
    return result


@app.get("/api/calendars/{calendar_id}")
async def get_calendar(calendar_id: int):
    """Get a specific calendar."""
    calendar = db.get_calendar(calendar_id)
    if not calendar:
        raise HTTPException(status_code=404, detail=f"Calendar {calendar_id} not found")

    events = db.get_events_for_calendar(calendar_id)
    return {
        "id": calendar.id,
        "name": calendar.name,
        "color": calendar.color,
        "visible": calendar.visible,
        "change_status": calendar.change_status,
        "event_count": len(events),
        "created_at": calendar.created_at.isoformat() if calendar.created_at else None
    }


# ============ Events endpoints ============

@app.get("/api/analysts/{name}/events")
async def get_analyst_events(
    name: str,
    start: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    limit: int = Query(100, description="Maximum events to return")
):
    """Get events for an analyst."""
    analyst = db.get_analyst_by_name(name)
    if not analyst:
        raise HTTPException(status_code=404, detail=f"Analyst '{name}' not found")

    start_date = None
    end_date = None

    if start:
        try:
            start_date = datetime.strptime(start, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid start date format")

    if end:
        try:
            end_date = datetime.strptime(end, "%Y-%m-%d")
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid end date format")

    events = db.get_events_for_analyst(
        analyst.id,
        start_date=start_date,
        end_date=end_date
    )

    return {
        "analyst": name,
        "event_count": len(events[:limit]),
        "events": [
            {
                "id": evt.id,
                "summary": evt.summary,
                "start": evt.start_time.isoformat() if evt.start_time else None,
                "end": evt.end_time.isoformat() if evt.end_time else None,
                "is_all_day": evt.is_all_day
            }
            for evt in events[:limit]
        ]
    }


# Run with: uvicorn api:app --reload --port 8000
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
