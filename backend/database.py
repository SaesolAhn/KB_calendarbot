"""
CalendarBot Database Module
SQLite database models and operations using SQLAlchemy.
"""
import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path

from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, ForeignKey, Float
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session
from sqlalchemy.pool import StaticPool

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import DATABASE_URL, CALENDAR_COLORS

Base = declarative_base()


# Calendar Types
CALENDAR_TYPES = ["analyst", "client", "internal", "personal", "other"]


class Calendar(Base):
    """Model for storing imported calendar metadata."""
    __tablename__ = "calendars"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    file_path = Column(String(512), nullable=False)
    original_ics_path = Column(String(512))  # Path to original .ics file
    ics_filename = Column(String(255))  # Original .ics filename from ZIP (for matching)
    color = Column(String(7), default="#4A90E2")
    visible = Column(Boolean, default=True)
    
    # New fields for separate calendar management
    calendar_type = Column(String(50), default="analyst")  # analyst, client, internal, personal, other
    sort_order = Column(Integer, default=0)  # For ordering calendars in sidebar
    metadata_json = Column(Text)  # JSON for tags, team, client_code, etc.
    
    # Change tracking
    change_status = Column(String(50), default="no_changes")  # no_changes, has_changes, updated
    last_change_date = Column(DateTime)  # Date when changes were last detected
    added_count = Column(Integer, default=0)  # Number of events added in last update
    deleted_count = Column(Integer, default=0)  # Number of events deleted in last update
    modified_count = Column(Integer, default=0)  # Number of events modified in last update
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    events = relationship("Event", back_populates="calendar", cascade="all, delete-orphan")
    snapshots = relationship("Snapshot", back_populates="calendar", cascade="all, delete-orphan")
    diff_summaries = relationship("DiffSummary", back_populates="calendar", cascade="all, delete-orphan")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "file_path": self.file_path,
            "original_ics_path": self.original_ics_path,
            "ics_filename": self.ics_filename,
            "color": self.color,
            "visible": self.visible,
            "calendar_type": self.calendar_type,
            "sort_order": self.sort_order,
            "metadata": json.loads(self.metadata_json) if self.metadata_json else {},
            "change_status": self.change_status,
            "last_change_date": self.last_change_date.isoformat() if self.last_change_date else None,
            "added_count": self.added_count,
            "deleted_count": self.deleted_count,
            "modified_count": self.modified_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class Event(Base):
    """Model for storing parsed calendar events."""
    __tablename__ = "events"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    calendar_id = Column(Integer, ForeignKey("calendars.id"), nullable=False)
    uid = Column(String(255))
    summary = Column(String(512))
    description = Column(Text)  # New: event description
    location = Column(String(512))  # New: event location
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    is_all_day = Column(Boolean, default=False)
    raw_data = Column(Text)  # JSON blob for full event data
    
    # New: change tracking fields
    last_modified_at = Column(DateTime, default=datetime.utcnow)
    last_modified_by = Column(String(255))  # User/system that made the change
    
    # Relationships
    calendar = relationship("Calendar", back_populates="events")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "calendar_id": self.calendar_id,
            "uid": self.uid,
            "summary": self.summary,
            "description": self.description,
            "location": self.location,
            "start": self.start_time.isoformat() if self.start_time else None,
            "end": self.end_time.isoformat() if self.end_time else None,
            "allDay": self.is_all_day,
            "last_modified_at": self.last_modified_at.isoformat() if self.last_modified_at else None,
            "last_modified_by": self.last_modified_by,
            "raw_data": json.loads(self.raw_data) if self.raw_data else None,
        }
    
    def to_fullcalendar_event(self, color: str = "#4A90E2", calendar_name: str = None) -> Dict[str, Any]:
        """Convert to FullCalendar.js event format."""
        return {
            "id": str(self.id),
            "title": self.summary or "No Title",
            "start": self.start_time.isoformat() if self.start_time else None,
            "end": self.end_time.isoformat() if self.end_time else None,
            "allDay": self.is_all_day,
            "backgroundColor": color,
            "borderColor": color,
            "extendedProps": {
                "calendar_id": self.calendar_id,
                "calendar_name": calendar_name,
                "uid": self.uid,
                "description": self.description,
                "location": self.location,
                "last_modified_at": self.last_modified_at.isoformat() if self.last_modified_at else None,
            }
        }


class Snapshot(Base):
    """Model for storing calendar file snapshots for diff comparison."""
    __tablename__ = "snapshots"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    calendar_id = Column(Integer, ForeignKey("calendars.id"), nullable=False)
    snapshot_date = Column(DateTime, default=datetime.utcnow)
    file_hash = Column(String(64))  # SHA-256 hash
    file_path = Column(String(512), nullable=False)
    
    # Relationships
    calendar = relationship("Calendar", back_populates="snapshots")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "calendar_id": self.calendar_id,
            "snapshot_date": self.snapshot_date.isoformat() if self.snapshot_date else None,
            "file_hash": self.file_hash,
            "file_path": self.file_path,
        }


class DiffSummary(Base):
    """Model for storing per-calendar diff summaries."""
    __tablename__ = "diff_summaries"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    calendar_id = Column(Integer, ForeignKey("calendars.id"), nullable=False)
    diff_date = Column(DateTime, default=datetime.utcnow)
    added_count = Column(Integer, default=0)
    deleted_count = Column(Integer, default=0)
    modified_count = Column(Integer, default=0)
    change_details = Column(Text)  # JSON string with detailed change information
    date_range_start = Column(DateTime)  # Start of date range for this diff
    date_range_end = Column(DateTime)  # End of date range for this diff
    
    # Relationships
    calendar = relationship("Calendar", back_populates="diff_summaries")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "calendar_id": self.calendar_id,
            "diff_date": self.diff_date.isoformat() if self.diff_date else None,
            "added_count": self.added_count,
            "deleted_count": self.deleted_count,
            "modified_count": self.modified_count,
            "change_details": json.loads(self.change_details) if self.change_details else [],
            "date_range_start": self.date_range_start.isoformat() if self.date_range_start else None,
            "date_range_end": self.date_range_end.isoformat() if self.date_range_end else None,
        }


class CalendarPreset(Base):
    """Model for storing calendar presets (saved calendar combinations)."""
    __tablename__ = "calendar_presets"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    calendar_ids = Column(Text, nullable=False)  # JSON list of calendar IDs
    description = Column(Text)
    is_default = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "calendar_ids": json.loads(self.calendar_ids) if self.calendar_ids else [],
            "description": self.description,
            "is_default": self.is_default,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def get_calendar_ids(self) -> List[int]:
        """Get calendar IDs as a list."""
        return json.loads(self.calendar_ids) if self.calendar_ids else []


class UserSettings(Base):
    """Model for storing user preferences and settings."""
    __tablename__ = "user_settings"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(255), default="default")  # For future multi-user support
    
    # Working hours settings
    working_days = Column(Text, default='[0,1,2,3,4]')  # JSON: Mon-Fri by default (0=Monday)
    working_hours_start = Column(Integer, default=7)  # 07:00
    working_hours_end = Column(Integer, default=18)  # 18:00
    
    # Display preferences
    default_view = Column(String(50), default="week")  # week, month, day
    default_weeks = Column(Integer, default=3)  # Number of weeks to display
    show_weekends = Column(Boolean, default=False)
    
    # Export preferences
    export_format = Column(String(10), default="jpg")  # jpg, pdf
    export_include_changes = Column(Boolean, default=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "working_days": json.loads(self.working_days) if self.working_days else [0,1,2,3,4],
            "working_hours_start": self.working_hours_start,
            "working_hours_end": self.working_hours_end,
            "default_view": self.default_view,
            "default_weeks": self.default_weeks,
            "show_weekends": self.show_weekends,
            "export_format": self.export_format,
            "export_include_changes": self.export_include_changes,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def get_working_days(self) -> List[int]:
        """Get working days as a list of weekday indices."""
        return json.loads(self.working_days) if self.working_days else [0,1,2,3,4]


class OverviewState(Base):
    """Model for storing manager overview state (for change tracking)."""
    __tablename__ = "overview_state"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(255), default="default")  # For future multi-user support
    
    # Last checked timestamp for change tracking
    last_checked_at = Column(DateTime, default=datetime.utcnow)
    
    # Saved filters as JSON
    saved_filters = Column(Text)  # JSON: {date_range_start, date_range_end, selected_analyst_ids, etc.}
    
    # Display mode preference
    display_mode = Column(String(50), default="overlay")  # overlay, lanes
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "last_checked_at": self.last_checked_at.isoformat() if self.last_checked_at else None,
            "saved_filters": json.loads(self.saved_filters) if self.saved_filters else {},
            "display_mode": self.display_mode,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
    
    def get_saved_filters(self) -> Dict[str, Any]:
        """Get saved filters as a dictionary."""
        return json.loads(self.saved_filters) if self.saved_filters else {}


class DatabaseManager:
    """
    Database manager for CalendarBot.
    Handles all database operations.
    """
    
    def __init__(self, database_url: str = DATABASE_URL):
        """Initialize database connection."""
        self.engine = create_engine(
            database_url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            echo=False
        )
        Base.metadata.create_all(self.engine)
        self._migrate_schema()
        self.SessionLocal = sessionmaker(bind=self.engine)
    
    def _migrate_schema(self):
        """Migrate database schema to add new columns if they don't exist."""
        from sqlalchemy import inspect, text
        
        inspector = inspect(self.engine)
        
        # Migrate calendars table
        if 'calendars' in inspector.get_table_names():
            columns = [col['name'] for col in inspector.get_columns('calendars')]
            
            with self.engine.connect() as conn:
                # Add original_ics_path if missing
                if 'original_ics_path' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN original_ics_path VARCHAR(512)"))
                        conn.commit()
                    except Exception:
                        pass
                
                # Add change_status if missing
                if 'change_status' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN change_status VARCHAR(50) DEFAULT 'no_changes'"))
                        conn.commit()
                    except Exception:
                        pass
                
                # Add last_change_date if missing
                if 'last_change_date' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN last_change_date DATETIME"))
                        conn.commit()
                    except Exception:
                        pass
                
                # Add ics_filename if missing
                if 'ics_filename' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN ics_filename VARCHAR(255)"))
                        conn.commit()
                    except Exception:
                        pass
                
                # Add change count columns if missing
                if 'added_count' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN added_count INTEGER DEFAULT 0"))
                        conn.commit()
                    except Exception:
                        pass
                
                if 'deleted_count' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN deleted_count INTEGER DEFAULT 0"))
                        conn.commit()
                    except Exception:
                        pass
                
                if 'modified_count' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN modified_count INTEGER DEFAULT 0"))
                        conn.commit()
                    except Exception:
                        pass
                
                # New fields for Phase 1
                if 'calendar_type' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN calendar_type VARCHAR(50) DEFAULT 'analyst'"))
                        conn.commit()
                    except Exception:
                        pass
                
                if 'sort_order' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN sort_order INTEGER DEFAULT 0"))
                        conn.commit()
                    except Exception:
                        pass
                
                if 'metadata_json' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN metadata_json TEXT"))
                        conn.commit()
                    except Exception:
                        pass
                
                # Update existing records to set original_ics_path if null
                try:
                    conn.execute(text("UPDATE calendars SET original_ics_path = file_path WHERE original_ics_path IS NULL"))
                    conn.commit()
                except Exception:
                    pass
        
        # Migrate events table
        if 'events' in inspector.get_table_names():
            columns = [col['name'] for col in inspector.get_columns('events')]
            
            with self.engine.connect() as conn:
                if 'description' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE events ADD COLUMN description TEXT"))
                        conn.commit()
                    except Exception:
                        pass
                
                if 'location' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE events ADD COLUMN location VARCHAR(512)"))
                        conn.commit()
                    except Exception:
                        pass
                
                if 'last_modified_at' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE events ADD COLUMN last_modified_at DATETIME"))
                        conn.commit()
                    except Exception:
                        pass
                
                if 'last_modified_by' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE events ADD COLUMN last_modified_by VARCHAR(255)"))
                        conn.commit()
                    except Exception:
                        pass
    
    def get_session(self) -> Session:
        """Get a new database session."""
        return self.SessionLocal()
    
    # ==================== Calendar Operations ====================
    
    def create_calendar(
        self, 
        name: str, 
        file_path: str, 
        color: Optional[str] = None,
        original_ics_path: Optional[str] = None,
        ics_filename: Optional[str] = None,
        calendar_type: str = "analyst",
        metadata: Optional[Dict[str, Any]] = None
    ) -> Calendar:
        """Create a new calendar entry."""
        with self.get_session() as session:
            # Auto-assign color if not provided
            if color is None:
                count = session.query(Calendar).count()
                color = CALENDAR_COLORS[count % len(CALENDAR_COLORS)]
            
            # Get next sort_order
            max_order = session.query(Calendar).count()
            
            calendar = Calendar(
                name=name,
                file_path=file_path,
                original_ics_path=original_ics_path or file_path,
                ics_filename=ics_filename,
                color=color,
                visible=True,
                calendar_type=calendar_type,
                sort_order=max_order,
                metadata_json=json.dumps(metadata) if metadata else None,
                change_status="no_changes",
                added_count=0,
                deleted_count=0,
                modified_count=0,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            session.add(calendar)
            session.commit()
            session.refresh(calendar)
            return calendar
    
    def get_calendar(self, calendar_id: int) -> Optional[Calendar]:
        """Get a calendar by ID."""
        with self.get_session() as session:
            calendar = session.query(Calendar).filter(Calendar.id == calendar_id).first()
            if calendar:
                session.expunge(calendar)
            return calendar
    
    def get_all_calendars(self, order_by_sort: bool = True) -> List[Calendar]:
        """Get all calendars, optionally ordered by sort_order."""
        with self.get_session() as session:
            query = session.query(Calendar)
            if order_by_sort:
                query = query.order_by(Calendar.sort_order, Calendar.name)
            calendars = query.all()
            for cal in calendars:
                session.expunge(cal)
            return calendars
    
    def get_calendars_by_type(self, calendar_type: str) -> List[Calendar]:
        """Get all calendars of a specific type."""
        with self.get_session() as session:
            calendars = session.query(Calendar).filter(
                Calendar.calendar_type == calendar_type
            ).order_by(Calendar.sort_order, Calendar.name).all()
            for cal in calendars:
                session.expunge(cal)
            return calendars
    
    def update_calendar(
        self, 
        calendar_id: int, 
        name: Optional[str] = None,
        color: Optional[str] = None,
        visible: Optional[bool] = None,
        calendar_type: Optional[str] = None,
        sort_order: Optional[int] = None,
        metadata: Optional[Dict[str, Any]] = None,
        change_status: Optional[str] = None,
        last_change_date: Optional[datetime] = None,
        original_ics_path: Optional[str] = None,
        added_count: Optional[int] = None,
        deleted_count: Optional[int] = None,
        modified_count: Optional[int] = None
    ) -> Optional[Calendar]:
        """Update calendar properties."""
        with self.get_session() as session:
            calendar = session.query(Calendar).filter(Calendar.id == calendar_id).first()
            if calendar:
                if name is not None:
                    calendar.name = name
                if color is not None:
                    calendar.color = color
                if visible is not None:
                    calendar.visible = visible
                if calendar_type is not None:
                    calendar.calendar_type = calendar_type
                if sort_order is not None:
                    calendar.sort_order = sort_order
                if metadata is not None:
                    calendar.metadata_json = json.dumps(metadata)
                if change_status is not None:
                    calendar.change_status = change_status
                if last_change_date is not None:
                    calendar.last_change_date = last_change_date
                if original_ics_path is not None:
                    calendar.original_ics_path = original_ics_path
                if added_count is not None:
                    calendar.added_count = added_count
                if deleted_count is not None:
                    calendar.deleted_count = deleted_count
                if modified_count is not None:
                    calendar.modified_count = modified_count
                calendar.updated_at = datetime.utcnow()
                session.commit()
                session.refresh(calendar)
                session.expunge(calendar)
            return calendar
    
    def reorder_calendars(self, calendar_order: List[int]) -> bool:
        """Reorder calendars based on a list of calendar IDs."""
        with self.get_session() as session:
            for idx, cal_id in enumerate(calendar_order):
                calendar = session.query(Calendar).filter(Calendar.id == cal_id).first()
                if calendar:
                    calendar.sort_order = idx
            session.commit()
            return True
    
    def delete_calendar(self, calendar_id: int) -> bool:
        """Delete a calendar and all associated events/snapshots."""
        with self.get_session() as session:
            calendar = session.query(Calendar).filter(Calendar.id == calendar_id).first()
            if calendar:
                session.delete(calendar)
                session.commit()
                return True
            return False
    
    def delete_all_calendars(self) -> int:
        """Delete all calendars and their associated events/snapshots."""
        with self.get_session() as session:
            count = session.query(Calendar).count()
            session.query(Calendar).delete()
            session.commit()
            return count
    
    def get_calendar_by_ics_filename(self, ics_filename: str) -> Optional[Calendar]:
        """Get a calendar by its original ICS filename (for matching during ZIP import)."""
        with self.get_session() as session:
            calendar = session.query(Calendar).filter(
                Calendar.ics_filename == ics_filename
            ).first()
            if calendar:
                session.expunge(calendar)
            return calendar
    
    # ==================== Event Operations ====================
    
    def add_events(self, calendar_id: int, events: List[Dict[str, Any]]) -> int:
        """Add multiple events to a calendar."""
        with self.get_session() as session:
            # Clear existing events for this calendar
            session.query(Event).filter(Event.calendar_id == calendar_id).delete()
            
            count = 0
            for evt_data in events:
                event = Event(
                    calendar_id=calendar_id,
                    uid=evt_data.get("uid"),
                    summary=evt_data.get("summary"),
                    description=evt_data.get("description"),
                    location=evt_data.get("location"),
                    start_time=evt_data.get("start_time"),
                    end_time=evt_data.get("end_time"),
                    is_all_day=evt_data.get("is_all_day", False),
                    raw_data=json.dumps(evt_data.get("raw_data", {})),
                    last_modified_at=datetime.utcnow(),
                    last_modified_by="system"
                )
                session.add(event)
                count += 1
            
            session.commit()
            return count
    
    def get_events_for_calendar(self, calendar_id: int) -> List[Event]:
        """Get all events for a specific calendar."""
        with self.get_session() as session:
            events = session.query(Event).filter(Event.calendar_id == calendar_id).all()
            for evt in events:
                session.expunge(evt)
            return events
    
    def get_events_in_range(
        self, 
        start_date: datetime, 
        end_date: datetime,
        calendar_ids: Optional[List[int]] = None
    ) -> List[Event]:
        """Get events within a date range, optionally filtered by calendars."""
        with self.get_session() as session:
            query = session.query(Event).filter(
                Event.start_time <= end_date,
                Event.end_time >= start_date
            )
            if calendar_ids:
                query = query.filter(Event.calendar_id.in_(calendar_ids))
            
            events = query.all()
            for evt in events:
                session.expunge(evt)
            return events
    
    def get_events_modified_since(
        self, 
        since: datetime,
        calendar_ids: Optional[List[int]] = None
    ) -> List[Event]:
        """Get events modified since a given timestamp."""
        with self.get_session() as session:
            query = session.query(Event).filter(Event.last_modified_at > since)
            if calendar_ids:
                query = query.filter(Event.calendar_id.in_(calendar_ids))
            
            events = query.all()
            for evt in events:
                session.expunge(evt)
            return events
    
    def get_all_events_with_calendar_info(self, calendar_ids: Optional[List[int]] = None) -> List[Dict[str, Any]]:
        """Get all events with their calendar color for FullCalendar rendering."""
        with self.get_session() as session:
            query = session.query(Calendar).filter(Calendar.visible == True)
            if calendar_ids:
                query = query.filter(Calendar.id.in_(calendar_ids))
            
            calendars = query.order_by(Calendar.sort_order).all()
            all_events = []
            
            for calendar in calendars:
                events = session.query(Event).filter(Event.calendar_id == calendar.id).all()
                for evt in events:
                    all_events.append(evt.to_fullcalendar_event(
                        color=calendar.color,
                        calendar_name=calendar.name
                    ))
            
            return all_events
    
    # ==================== Snapshot Operations ====================
    
    def create_snapshot(
        self, 
        calendar_id: int, 
        file_path: str, 
        file_hash: str
    ) -> Snapshot:
        """Create a new snapshot for diff comparison."""
        with self.get_session() as session:
            snapshot = Snapshot(
                calendar_id=calendar_id,
                file_path=file_path,
                file_hash=file_hash,
                snapshot_date=datetime.utcnow()
            )
            session.add(snapshot)
            session.commit()
            session.refresh(snapshot)
            return snapshot
    
    def get_snapshots_for_calendar(self, calendar_id: int) -> List[Snapshot]:
        """Get all snapshots for a calendar, ordered by date."""
        with self.get_session() as session:
            snapshots = session.query(Snapshot).filter(
                Snapshot.calendar_id == calendar_id
            ).order_by(Snapshot.snapshot_date.desc()).all()
            for snap in snapshots:
                session.expunge(snap)
            return snapshots
    
    def get_latest_snapshot(self, calendar_id: int) -> Optional[Snapshot]:
        """Get the most recent snapshot for a calendar."""
        with self.get_session() as session:
            snapshot = session.query(Snapshot).filter(
                Snapshot.calendar_id == calendar_id
            ).order_by(Snapshot.snapshot_date.desc()).first()
            if snapshot:
                session.expunge(snapshot)
            return snapshot
    
    # ==================== Diff Summary Operations ====================
    
    def create_diff_summary(
        self,
        calendar_id: int,
        added_count: int,
        deleted_count: int,
        modified_count: int,
        change_details: List[Dict[str, Any]],
        date_range_start: Optional[datetime] = None,
        date_range_end: Optional[datetime] = None
    ) -> DiffSummary:
        """Create a new diff summary for a calendar."""
        with self.get_session() as session:
            diff_summary = DiffSummary(
                calendar_id=calendar_id,
                added_count=added_count,
                deleted_count=deleted_count,
                modified_count=modified_count,
                change_details=json.dumps(change_details),
                date_range_start=date_range_start,
                date_range_end=date_range_end,
                diff_date=datetime.utcnow()
            )
            session.add(diff_summary)
            session.commit()
            session.refresh(diff_summary)
            return diff_summary
    
    def get_latest_diff_summary(self, calendar_id: int) -> Optional[DiffSummary]:
        """Get the most recent diff summary for a calendar."""
        with self.get_session() as session:
            diff_summary = session.query(DiffSummary).filter(
                DiffSummary.calendar_id == calendar_id
            ).order_by(DiffSummary.diff_date.desc()).first()
            if diff_summary:
                session.expunge(diff_summary)
            return diff_summary
    
    # ==================== Preset Operations ====================
    
    def create_preset(
        self,
        name: str,
        calendar_ids: List[int],
        description: Optional[str] = None,
        is_default: bool = False
    ) -> CalendarPreset:
        """Create a new calendar preset."""
        with self.get_session() as session:
            # If this is default, unset other defaults
            if is_default:
                session.query(CalendarPreset).update({CalendarPreset.is_default: False})
            
            preset = CalendarPreset(
                name=name,
                calendar_ids=json.dumps(calendar_ids),
                description=description,
                is_default=is_default,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            session.add(preset)
            session.commit()
            session.refresh(preset)
            return preset
    
    def get_preset(self, preset_id: int) -> Optional[CalendarPreset]:
        """Get a preset by ID."""
        with self.get_session() as session:
            preset = session.query(CalendarPreset).filter(CalendarPreset.id == preset_id).first()
            if preset:
                session.expunge(preset)
            return preset
    
    def get_all_presets(self) -> List[CalendarPreset]:
        """Get all presets."""
        with self.get_session() as session:
            presets = session.query(CalendarPreset).order_by(CalendarPreset.name).all()
            for preset in presets:
                session.expunge(preset)
            return presets
    
    def get_default_preset(self) -> Optional[CalendarPreset]:
        """Get the default preset if one exists."""
        with self.get_session() as session:
            preset = session.query(CalendarPreset).filter(CalendarPreset.is_default == True).first()
            if preset:
                session.expunge(preset)
            return preset
    
    def update_preset(
        self,
        preset_id: int,
        name: Optional[str] = None,
        calendar_ids: Optional[List[int]] = None,
        description: Optional[str] = None,
        is_default: Optional[bool] = None
    ) -> Optional[CalendarPreset]:
        """Update a preset."""
        with self.get_session() as session:
            preset = session.query(CalendarPreset).filter(CalendarPreset.id == preset_id).first()
            if preset:
                if name is not None:
                    preset.name = name
                if calendar_ids is not None:
                    preset.calendar_ids = json.dumps(calendar_ids)
                if description is not None:
                    preset.description = description
                if is_default is not None:
                    if is_default:
                        # Unset other defaults
                        session.query(CalendarPreset).filter(
                            CalendarPreset.id != preset_id
                        ).update({CalendarPreset.is_default: False})
                    preset.is_default = is_default
                preset.updated_at = datetime.utcnow()
                session.commit()
                session.refresh(preset)
                session.expunge(preset)
            return preset
    
    def delete_preset(self, preset_id: int) -> bool:
        """Delete a preset."""
        with self.get_session() as session:
            preset = session.query(CalendarPreset).filter(CalendarPreset.id == preset_id).first()
            if preset:
                session.delete(preset)
                session.commit()
                return True
            return False
    
    # ==================== User Settings Operations ====================
    
    def get_user_settings(self, user_id: str = "default") -> UserSettings:
        """Get user settings, creating default if not exists."""
        with self.get_session() as session:
            settings = session.query(UserSettings).filter(UserSettings.user_id == user_id).first()
            if not settings:
                settings = UserSettings(user_id=user_id)
                session.add(settings)
                session.commit()
                session.refresh(settings)
            session.expunge(settings)
            return settings
    
    def update_user_settings(
        self,
        user_id: str = "default",
        working_days: Optional[List[int]] = None,
        working_hours_start: Optional[int] = None,
        working_hours_end: Optional[int] = None,
        default_view: Optional[str] = None,
        default_weeks: Optional[int] = None,
        show_weekends: Optional[bool] = None,
        export_format: Optional[str] = None,
        export_include_changes: Optional[bool] = None
    ) -> UserSettings:
        """Update user settings."""
        with self.get_session() as session:
            settings = session.query(UserSettings).filter(UserSettings.user_id == user_id).first()
            if not settings:
                settings = UserSettings(user_id=user_id)
                session.add(settings)
            
            if working_days is not None:
                settings.working_days = json.dumps(working_days)
            if working_hours_start is not None:
                settings.working_hours_start = working_hours_start
            if working_hours_end is not None:
                settings.working_hours_end = working_hours_end
            if default_view is not None:
                settings.default_view = default_view
            if default_weeks is not None:
                settings.default_weeks = default_weeks
            if show_weekends is not None:
                settings.show_weekends = show_weekends
            if export_format is not None:
                settings.export_format = export_format
            if export_include_changes is not None:
                settings.export_include_changes = export_include_changes
            
            settings.updated_at = datetime.utcnow()
            session.commit()
            session.refresh(settings)
            session.expunge(settings)
            return settings
    
    # ==================== Overview State Operations ====================
    
    def get_overview_state(self, user_id: str = "default") -> OverviewState:
        """Get overview state, creating default if not exists."""
        with self.get_session() as session:
            state = session.query(OverviewState).filter(OverviewState.user_id == user_id).first()
            if not state:
                state = OverviewState(user_id=user_id)
                session.add(state)
                session.commit()
                session.refresh(state)
            session.expunge(state)
            return state
    
    def update_overview_state(
        self,
        user_id: str = "default",
        last_checked_at: Optional[datetime] = None,
        saved_filters: Optional[Dict[str, Any]] = None,
        display_mode: Optional[str] = None
    ) -> OverviewState:
        """Update overview state."""
        with self.get_session() as session:
            state = session.query(OverviewState).filter(OverviewState.user_id == user_id).first()
            if not state:
                state = OverviewState(user_id=user_id)
                session.add(state)
            
            if last_checked_at is not None:
                state.last_checked_at = last_checked_at
            if saved_filters is not None:
                state.saved_filters = json.dumps(saved_filters)
            if display_mode is not None:
                state.display_mode = display_mode
            
            state.updated_at = datetime.utcnow()
            session.commit()
            session.refresh(state)
            session.expunge(state)
            return state
    
    def mark_overview_as_reviewed(self, user_id: str = "default") -> OverviewState:
        """Mark the overview as reviewed (update last_checked_at to now)."""
        return self.update_overview_state(user_id=user_id, last_checked_at=datetime.utcnow())
