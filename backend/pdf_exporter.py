"""
CalendarBot PDF Exporter
Generate PDF exports of calendar views and diff reports.
"""
import io
from datetime import date, datetime, timedelta
from typing import List, Dict, Any, Optional
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A3, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, KeepTogether
)
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from .diff_engine import DiffReport, DiffType
from .utils import get_korean_weekday, format_time_only


class PDFExporter:
    """
    Export calendars and diff reports to PDF format.
    """
    
    def __init__(self):
        """Initialize the PDF exporter."""
        self.styles = getSampleStyleSheet()
        self._setup_styles()
        self._register_fonts()
    
    def _register_fonts(self):
        """Register fonts for Korean text support."""
        # Try to register Korean fonts
        font_paths = [
            "/System/Library/Fonts/AppleGothic.ttf",
            "/System/Library/Fonts/Supplemental/AppleGothic.ttf",
            "C:/Windows/Fonts/malgun.ttf",
            "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
        ]
        
        for font_path in font_paths:
            if Path(font_path).exists():
                try:
                    pdfmetrics.registerFont(TTFont('Korean', font_path))
                    self.korean_font = 'Korean'
                    return
                except:
                    continue
        
        # Fallback to Helvetica
        self.korean_font = 'Helvetica'
    
    def _setup_styles(self):
        """Set up custom paragraph styles."""
        self.styles.add(ParagraphStyle(
            name='CalendarTitle',
            parent=self.styles['Heading1'],
            fontSize=24,
            spaceAfter=20,
            textColor=colors.HexColor('#1a1a2e')
        ))
        
        self.styles.add(ParagraphStyle(
            name='DateHeader',
            parent=self.styles['Heading2'],
            fontSize=14,
            spaceBefore=15,
            spaceAfter=8,
            textColor=colors.HexColor('#16213e'),
            borderWidth=1,
            borderColor=colors.HexColor('#4A90E2'),
            borderPadding=5
        ))
        
        self.styles.add(ParagraphStyle(
            name='EventText',
            parent=self.styles['Normal'],
            fontSize=10,
            spaceBefore=4,
            spaceAfter=4,
            leftIndent=20
        ))
        
        self.styles.add(ParagraphStyle(
            name='DiffAdded',
            parent=self.styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#27ae60'),
            leftIndent=20
        ))
        
        self.styles.add(ParagraphStyle(
            name='DiffDeleted',
            parent=self.styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#e74c3c'),
            leftIndent=20
        ))
        
        self.styles.add(ParagraphStyle(
            name='DiffModified',
            parent=self.styles['Normal'],
            fontSize=10,
            textColor=colors.HexColor('#f39c12'),
            leftIndent=20
        ))
    
    def export_calendar_view(
        self,
        events: List[Dict[str, Any]],
        calendar_name: str,
        start_date: date,
        end_date: date,
        output_path: Optional[str] = None,
        diff_summary: Optional[Dict[str, Any]] = None
    ) -> bytes:
        """
        Export calendar events to PDF.
        
        Args:
            events: List of events in FullCalendar format
            calendar_name: Name of the calendar
            start_date: Start date of the range
            end_date: End date of the range
            output_path: Optional file path to save PDF
            
        Returns:
            PDF content as bytes
        """
        buffer = io.BytesIO()
        
        doc = SimpleDocTemplate(
            buffer,
            pagesize=landscape(A3),
            leftMargin=1*cm,
            rightMargin=1*cm,
            topMargin=1.5*cm,
            bottomMargin=1*cm
        )
        
        story = []
        
        # Title
        title = f"{calendar_name}"
        story.append(Paragraph(title, self.styles['CalendarTitle']))
        
        # Date range
        date_range = f"{start_date.strftime('%Y-%m-%d')} ~ {end_date.strftime('%Y-%m-%d')}"
        story.append(Paragraph(date_range, self.styles['Heading3']))
        story.append(Spacer(1, 15))
        
        # Change Summary Section (if provided)
        if diff_summary:
            story.append(Paragraph("Change Summary", self.styles['Heading2']))
            
            # Summary stats
            summary_parts = []
            if diff_summary.get('added_count', 0) > 0:
                summary_parts.append(f"+{diff_summary['added_count']} events added")
            if diff_summary.get('deleted_count', 0) > 0:
                summary_parts.append(f"-{diff_summary['deleted_count']} events deleted")
            if diff_summary.get('modified_count', 0) > 0:
                summary_parts.append(f"{diff_summary['modified_count']} events modified")
            
            if summary_parts:
                summary_text = " | ".join(summary_parts)
                story.append(Paragraph(summary_text, self.styles['Normal']))
            
            # Detailed change list (filtered by date range)
            change_details = diff_summary.get('change_details', [])
            if change_details:
                story.append(Spacer(1, 10))
                story.append(Paragraph("Recent Changes:", self.styles['Heading3']))
                
                for change in change_details[:20]:  # Limit to 20 changes
                    event_date_str = change.get('event_date')
                    if event_date_str:
                        try:
                            event_date = datetime.fromisoformat(event_date_str).date()
                            # Only show changes within the visible date range
                            if not (start_date <= event_date <= end_date):
                                continue
                        except:
                            pass
                    
                    diff_type = change.get('diff_type', '')
                    summary = change.get('summary', 'No Title')
                    start_time_str = change.get('start_time', '')
                    
                    # Format time
                    time_str = ""
                    if start_time_str:
                        try:
                            if isinstance(start_time_str, str):
                                start_dt = datetime.fromisoformat(start_time_str.replace('Z', '+00:00'))
                                time_str = start_dt.strftime('%H:%M')
                        except:
                            pass
                    
                    # Format change text
                    if diff_type == 'added':
                        change_text = f"➕ 추가: {summary}"
                        if time_str:
                            change_text += f" ({time_str})"
                        style = self.styles['DiffAdded']
                    elif diff_type == 'deleted':
                        change_text = f"➖ 삭제: {summary}"
                        if time_str:
                            change_text += f" ({time_str})"
                        style = self.styles['DiffDeleted']
                    elif diff_type in ['time_changed', 'title_changed']:
                        change_text = f"✏️ 변경: {summary}"
                        if time_str:
                            change_text += f" ({time_str})"
                        style = self.styles['DiffModified']
                    else:
                        change_text = f"• {summary}"
                        if time_str:
                            change_text += f" ({time_str})"
                        style = self.styles['Normal']
                    
                    story.append(Paragraph(change_text, style))
                
                story.append(Spacer(1, 15))
        
        story.append(Spacer(1, 5))
        
        # Group events by date
        events_by_date = {}
        for event in events:
            start = event.get('start')
            if not start:
                continue
            
            try:
                if isinstance(start, str):
                    event_date = datetime.fromisoformat(start.replace('Z', '+00:00')).date()
                else:
                    event_date = start.date() if hasattr(start, 'date') else start
                
                if start_date <= event_date <= end_date:
                    if event_date not in events_by_date:
                        events_by_date[event_date] = []
                    events_by_date[event_date].append(event)
            except:
                continue
        
        # Sort dates
        sorted_dates = sorted(events_by_date.keys())
        
        if not sorted_dates:
            story.append(Paragraph("No events in the selected date range.", self.styles['Normal']))
        else:
            for event_date in sorted_dates:
                # Date header
                weekday = get_korean_weekday(event_date.weekday())
                date_header = f"{event_date.strftime('%m/%d')} ({weekday})"
                story.append(Paragraph(date_header, self.styles['DateHeader']))
                
                # Events for this date
                day_events = sorted(
                    events_by_date[event_date],
                    key=lambda e: e.get('start', '')
                )
                
                for event in day_events:
                    title = event.get('title', 'No Title')
                    
                    if event.get('allDay'):
                        time_str = "종일"
                    else:
                        start = event.get('start', '')
                        if isinstance(start, str):
                            try:
                                start_dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
                                time_str = start_dt.strftime('%H:%M')
                            except:
                                time_str = ""
                        else:
                            time_str = format_time_only(start)
                    
                    event_text = f"• {time_str} - {title}" if time_str else f"• {title}"
                    story.append(Paragraph(event_text, self.styles['EventText']))
                
                story.append(Spacer(1, 10))
        
        # Build PDF
        doc.build(story)
        
        pdf_bytes = buffer.getvalue()
        buffer.close()
        
        # Save to file if path provided
        if output_path:
            with open(output_path, 'wb') as f:
                f.write(pdf_bytes)
        
        return pdf_bytes
    
    def export_diff_report(
        self,
        report: DiffReport,
        output_path: Optional[str] = None
    ) -> bytes:
        """
        Export a diff report to PDF.
        
        Args:
            report: DiffReport object
            output_path: Optional file path to save PDF
            
        Returns:
            PDF content as bytes
        """
        buffer = io.BytesIO()
        
        doc = SimpleDocTemplate(
            buffer,
            pagesize=landscape(A3),
            leftMargin=1*cm,
            rightMargin=1*cm,
            topMargin=1.5*cm,
            bottomMargin=1*cm
        )
        
        story = []
        
        # Title
        title = f"Calendar Changelog: {report.calendar_name}"
        story.append(Paragraph(title, self.styles['CalendarTitle']))
        
        # Date range and summary
        date_range = f"Period: {report.target_start.strftime('%Y-%m-%d')} ~ {report.target_end.strftime('%Y-%m-%d')}"
        story.append(Paragraph(date_range, self.styles['Normal']))
        
        report_date = f"Generated: {report.diff_date.strftime('%Y-%m-%d %H:%M')}"
        story.append(Paragraph(report_date, self.styles['Normal']))
        story.append(Spacer(1, 15))
        
        # Summary table
        summary_data = [
            ['Summary', ''],
            ['Added Events', str(report.added_count)],
            ['Deleted Events', str(report.deleted_count)],
            ['Modified Events', str(report.modified_count)],
            ['Total Changes', str(report.total_changes)],
        ]
        
        summary_table = Table(summary_data, colWidths=[3*inch, 1.5*inch])
        summary_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1a1a2e')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('FONTSIZE', (0, 1), (-1, -1), 10),
            ('ALIGN', (1, 0), (1, -1), 'CENTER'),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.HexColor('#f8f9fa'), colors.white]),
        ]))
        
        story.append(summary_table)
        story.append(Spacer(1, 25))
        
        # Changes by date
        if not report.entries:
            story.append(Paragraph("No changes found.", self.styles['Normal']))
        else:
            story.append(Paragraph("Detailed Changes", self.styles['Heading2']))
            story.append(Spacer(1, 10))
            
            current_date = None
            
            for entry in report.entries:
                # Date header
                if entry.event_date != current_date:
                    current_date = entry.event_date
                    weekday = get_korean_weekday(entry.event_date.weekday())
                    date_header = f"{entry.event_date.strftime('%m/%d')} ({weekday})"
                    story.append(Paragraph(date_header, self.styles['DateHeader']))
                
                # Entry text with appropriate style
                entry_text = entry.to_display_text()
                
                if entry.diff_type == DiffType.ADDED:
                    style = self.styles['DiffAdded']
                elif entry.diff_type == DiffType.DELETED:
                    style = self.styles['DiffDeleted']
                else:
                    style = self.styles['DiffModified']
                
                story.append(Paragraph(entry_text, style))
        
        # Build PDF
        doc.build(story)
        
        pdf_bytes = buffer.getvalue()
        buffer.close()
        
        # Save to file if path provided
        if output_path:
            with open(output_path, 'wb') as f:
                f.write(pdf_bytes)
        
        return pdf_bytes
    
    def export_weekly_view(
        self,
        events: List[Dict[str, Any]],
        calendar_name: str,
        start_date: date,
        num_weeks: int = 3,
        output_path: Optional[str] = None
    ) -> bytes:
        """
        Export a weekly calendar view similar to the original matplotlib output.
        
        Args:
            events: List of events
            calendar_name: Calendar name
            start_date: Start date (will be adjusted to Monday)
            num_weeks: Number of weeks to display
            output_path: Optional output file path
            
        Returns:
            PDF content as bytes
        """
        # Adjust start to Monday
        days_since_monday = start_date.weekday()
        week_start = start_date - timedelta(days=days_since_monday)
        
        # Calculate end date
        end_date = week_start + timedelta(weeks=num_weeks) - timedelta(days=1)
        
        # Use the regular export for now
        # A more sophisticated grid layout would require more complex reportlab usage
        return self.export_calendar_view(
            events=events,
            calendar_name=calendar_name,
            start_date=week_start,
            end_date=end_date,
            output_path=output_path
        )


# Convenience functions for Streamlit integration
def generate_calendar_pdf(
    events: List[Dict[str, Any]],
    calendar_name: str,
    start_date: date,
    end_date: date
) -> bytes:
    """
    Generate a PDF of calendar events.
    
    Args:
        events: List of events
        calendar_name: Calendar name
        start_date: Start date
        end_date: End date
        
    Returns:
        PDF bytes
    """
    exporter = PDFExporter()
    return exporter.export_calendar_view(events, calendar_name, start_date, end_date)


def generate_diff_pdf(report: DiffReport) -> bytes:
    """
    Generate a PDF of a diff report.
    
    Args:
        report: DiffReport object
        
    Returns:
        PDF bytes
    """
    exporter = PDFExporter()
    return exporter.export_diff_report(report)

