"""
CalendarBot Database Module
SQLite database models and operations using SQLAlchemy.
"""
import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path

from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import declarative_base, sessionmaker, relationship, Session
from sqlalchemy.pool import StaticPool

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from config import DATABASE_URL, CALENDAR_COLORS

Base = declarative_base()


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
    start_time = Column(DateTime, nullable=False)
    end_time = Column(DateTime, nullable=False)
    is_all_day = Column(Boolean, default=False)
    raw_data = Column(Text)  # JSON blob for full event data
    
    # Relationships
    calendar = relationship("Calendar", back_populates="events")
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "calendar_id": self.calendar_id,
            "uid": self.uid,
            "summary": self.summary,
            "start": self.start_time.isoformat() if self.start_time else None,
            "end": self.end_time.isoformat() if self.end_time else None,
            "allDay": self.is_all_day,
            "raw_data": json.loads(self.raw_data) if self.raw_data else None,
        }
    
    def to_fullcalendar_event(self, color: str = "#4A90E2") -> Dict[str, Any]:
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
                "uid": self.uid,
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


class Analyst(Base):
    """Model for storing analyst information (maps to calendars)."""
    __tablename__ = "analysts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False, unique=True, index=True)
    email = Column(String(255), nullable=True)
    telegram_id = Column(String(100), nullable=True)  # For Telegram notifications
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    calendars = relationship("AnalystCalendar", back_populates="analyst", cascade="all, delete-orphan")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "telegram_id": self.telegram_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class AnalystCalendar(Base):
    """Association table linking analysts to their calendars."""
    __tablename__ = "analyst_calendars"

    id = Column(Integer, primary_key=True, autoincrement=True)
    analyst_id = Column(Integer, ForeignKey("analysts.id"), nullable=False)
    calendar_id = Column(Integer, ForeignKey("calendars.id"), nullable=False)
    is_primary = Column(Boolean, default=False)  # Primary calendar for this analyst
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    analyst = relationship("Analyst", back_populates="calendars")
    calendar = relationship("Calendar")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "analyst_id": self.analyst_id,
            "calendar_id": self.calendar_id,
            "is_primary": self.is_primary,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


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
        if 'calendars' in inspector.get_table_names():
            # Check if new columns exist
            columns = [col['name'] for col in inspector.get_columns('calendars')]
            
            with self.engine.connect() as conn:
                # Add original_ics_path if missing
                if 'original_ics_path' not in columns:
                    try:
                        conn.execute(text("ALTER TABLE calendars ADD COLUMN original_ics_path VARCHAR(512)"))
                        conn.commit()
                    except Exception:
                        pass  # Column might already exist
                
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
                
                # Update existing records to set original_ics_path if null
                if 'original_ics_path' in columns:
                    try:
                        conn.execute(text("UPDATE calendars SET original_ics_path = file_path WHERE original_ics_path IS NULL"))
                        conn.commit()
                    except Exception:
                        pass
    
    def get_session(self) -> Session:
        """Get a new database session."""
        return self.SessionLocal()
    
    # Calendar operations
    def create_calendar(
        self, 
        name: str, 
        file_path: str, 
        color: Optional[str] = None,
        original_ics_path: Optional[str] = None,
        ics_filename: Optional[str] = None
    ) -> Calendar:
        """Create a new calendar entry."""
        with self.get_session() as session:
            # Auto-assign color if not provided
            if color is None:
                count = session.query(Calendar).count()
                color = CALENDAR_COLORS[count % len(CALENDAR_COLORS)]
            
            calendar = Calendar(
                name=name,
                file_path=file_path,
                original_ics_path=original_ics_path or file_path,
                ics_filename=ics_filename,
                color=color,
                visible=True,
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
            return session.query(Calendar).filter(Calendar.id == calendar_id).first()
    
    def get_all_calendars(self) -> List[Calendar]:
        """Get all calendars."""
        with self.get_session() as session:
            calendars = session.query(Calendar).all()
            # Detach from session for use outside
            for cal in calendars:
                session.expunge(cal)
            return calendars
    
    def update_calendar(
        self, 
        calendar_id: int, 
        name: Optional[str] = None,
        color: Optional[str] = None,
        visible: Optional[bool] = None,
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
            return calendar
    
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
    
    # Event operations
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
                    start_time=evt_data.get("start_time"),
                    end_time=evt_data.get("end_time"),
                    is_all_day=evt_data.get("is_all_day", False),
                    raw_data=json.dumps(evt_data.get("raw_data", {}))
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
    
    def get_all_events_with_calendar_info(self) -> List[Dict[str, Any]]:
        """Get all events with their calendar color for FullCalendar rendering."""
        with self.get_session() as session:
            calendars = session.query(Calendar).filter(Calendar.visible == True).all()
            all_events = []
            
            for calendar in calendars:
                events = session.query(Event).filter(Event.calendar_id == calendar.id).all()
                for evt in events:
                    all_events.append(evt.to_fullcalendar_event(color=calendar.color))
            
            return all_events
    
    # Snapshot operations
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
            return session.query(Snapshot).filter(
                Snapshot.calendar_id == calendar_id
            ).order_by(Snapshot.snapshot_date.desc()).first()
    
    # Diff Summary operations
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
            return session.query(DiffSummary).filter(
                DiffSummary.calendar_id == calendar_id
            ).order_by(DiffSummary.diff_date.desc()).first()
    
    def get_calendar_by_ics_filename(self, ics_filename: str) -> Optional[Calendar]:
        """Get a calendar by its original ICS filename (for matching during ZIP import)."""
        with self.get_session() as session:
            return session.query(Calendar).filter(
                Calendar.ics_filename == ics_filename
            ).first()

    # Analyst operations
    def create_analyst(
        self,
        name: str,
        email: Optional[str] = None,
        telegram_id: Optional[str] = None
    ) -> Analyst:
        """Create a new analyst."""
        with self.get_session() as session:
            analyst = Analyst(
                name=name,
                email=email,
                telegram_id=telegram_id,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            session.add(analyst)
            session.commit()
            session.refresh(analyst)
            return analyst

    def get_analyst(self, analyst_id: int) -> Optional[Analyst]:
        """Get an analyst by ID."""
        with self.get_session() as session:
            return session.query(Analyst).filter(Analyst.id == analyst_id).first()

    def get_analyst_by_name(self, name: str) -> Optional[Analyst]:
        """Get an analyst by name (case-insensitive partial match)."""
        with self.get_session() as session:
            # Try exact match first
            analyst = session.query(Analyst).filter(Analyst.name == name).first()
            if analyst:
                return analyst
            # Try case-insensitive partial match
            return session.query(Analyst).filter(
                Analyst.name.ilike(f"%{name}%")
            ).first()

    def get_all_analysts(self) -> List[Analyst]:
        """Get all analysts."""
        with self.get_session() as session:
            analysts = session.query(Analyst).order_by(Analyst.name).all()
            for analyst in analysts:
                session.expunge(analyst)
            return analysts

    def update_analyst(
        self,
        analyst_id: int,
        name: Optional[str] = None,
        email: Optional[str] = None,
        telegram_id: Optional[str] = None
    ) -> Optional[Analyst]:
        """Update analyst properties."""
        with self.get_session() as session:
            analyst = session.query(Analyst).filter(Analyst.id == analyst_id).first()
            if analyst:
                if name is not None:
                    analyst.name = name
                if email is not None:
                    analyst.email = email
                if telegram_id is not None:
                    analyst.telegram_id = telegram_id
                analyst.updated_at = datetime.utcnow()
                session.commit()
                session.refresh(analyst)
            return analyst

    def delete_analyst(self, analyst_id: int) -> bool:
        """Delete an analyst and their calendar associations."""
        with self.get_session() as session:
            analyst = session.query(Analyst).filter(Analyst.id == analyst_id).first()
            if analyst:
                session.delete(analyst)
                session.commit()
                return True
            return False

    # AnalystCalendar operations
    def link_analyst_to_calendar(
        self,
        analyst_id: int,
        calendar_id: int,
        is_primary: bool = False
    ) -> AnalystCalendar:
        """Link an analyst to a calendar."""
        with self.get_session() as session:
            # Check if link already exists
            existing = session.query(AnalystCalendar).filter(
                AnalystCalendar.analyst_id == analyst_id,
                AnalystCalendar.calendar_id == calendar_id
            ).first()
            if existing:
                existing.is_primary = is_primary
                session.commit()
                session.refresh(existing)
                return existing

            # If setting as primary, unset other primaries for this analyst
            if is_primary:
                session.query(AnalystCalendar).filter(
                    AnalystCalendar.analyst_id == analyst_id
                ).update({"is_primary": False})

            link = AnalystCalendar(
                analyst_id=analyst_id,
                calendar_id=calendar_id,
                is_primary=is_primary,
                created_at=datetime.utcnow()
            )
            session.add(link)
            session.commit()
            session.refresh(link)
            return link

    def unlink_analyst_from_calendar(self, analyst_id: int, calendar_id: int) -> bool:
        """Remove the link between an analyst and a calendar."""
        with self.get_session() as session:
            link = session.query(AnalystCalendar).filter(
                AnalystCalendar.analyst_id == analyst_id,
                AnalystCalendar.calendar_id == calendar_id
            ).first()
            if link:
                session.delete(link)
                session.commit()
                return True
            return False

    def get_calendars_for_analyst(self, analyst_id: int) -> List[Calendar]:
        """Get all calendars linked to an analyst."""
        with self.get_session() as session:
            links = session.query(AnalystCalendar).filter(
                AnalystCalendar.analyst_id == analyst_id
            ).all()
            calendar_ids = [link.calendar_id for link in links]
            if not calendar_ids:
                return []
            calendars = session.query(Calendar).filter(
                Calendar.id.in_(calendar_ids)
            ).all()
            for cal in calendars:
                session.expunge(cal)
            return calendars

    def get_events_for_analyst(
        self,
        analyst_id: int,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> List[Event]:
        """Get all events for an analyst across all their calendars."""
        with self.get_session() as session:
            # Get calendar IDs for this analyst
            links = session.query(AnalystCalendar).filter(
                AnalystCalendar.analyst_id == analyst_id
            ).all()
            calendar_ids = [link.calendar_id for link in links]

            if not calendar_ids:
                return []

            query = session.query(Event).filter(Event.calendar_id.in_(calendar_ids))

            if start_date:
                query = query.filter(Event.end_time >= start_date)
            if end_date:
                query = query.filter(Event.start_time <= end_date)

            events = query.order_by(Event.start_time).all()
            for evt in events:
                session.expunge(evt)
            return events

    def get_analyst_calendar_links(self, analyst_id: int) -> List[AnalystCalendar]:
        """Get all calendar links for an analyst."""
        with self.get_session() as session:
            links = session.query(AnalystCalendar).filter(
                AnalystCalendar.analyst_id == analyst_id
            ).all()
            for link in links:
                session.expunge(link)
            return links

