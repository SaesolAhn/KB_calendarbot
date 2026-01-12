"""
CalendarBot FullCalendar.js Component
Streamlit wrapper for the FullCalendar.js library.
"""
import streamlit as st
import streamlit.components.v1 as components
import json
from typing import List, Dict, Any, Optional
from datetime import date


def render_fullcalendar(
    events: List[Dict[str, Any]],
    initial_view: str = "dayGridMonth",
    initial_date: Optional[str] = None,
    height: int = 700,
    show_weekends: bool = True,
    locale: str = "ko",
    header_toolbar: Optional[Dict] = None,
    selectable: bool = True,
    editable: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Render an interactive FullCalendar.js calendar.
    
    Args:
        events: List of event dictionaries in FullCalendar format
        initial_view: Initial calendar view (dayGridMonth, timeGridWeek, timeGridDay, listWeek)
        initial_date: Initial date to display (ISO format string)
        height: Calendar height in pixels
        show_weekends: Whether to show weekend columns
        locale: Calendar locale (ko for Korean)
        header_toolbar: Custom header toolbar configuration
        selectable: Allow date/time selection
        editable: Allow event drag and drop (not implemented for read-only)
        
    Returns:
        Dictionary with selected event info if an event was clicked
    """
    
    if initial_date is None:
        initial_date = date.today().isoformat()
    
    if header_toolbar is None:
        header_toolbar = {
            "left": "prev,next today",
            "center": "title",
            "right": "dayGridMonth,timeGridWeek,timeGridDay,listWeek"
        }
    
    # Convert events to JSON
    events_json = json.dumps(events)
    header_toolbar_json = json.dumps(header_toolbar)
    
    # Generate unique component key
    component_key = f"fullcalendar_{hash(events_json) % 10000}"
    
    # FullCalendar HTML/JS component
    fullcalendar_html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <link href="https://cdn.jsdelivr.net/npm/fullcalendar@6.1.10/index.global.min.css" rel="stylesheet">
        <script src="https://cdn.jsdelivr.net/npm/fullcalendar@6.1.10/index.global.min.js"></script>
        <style>
            * {{
                box-sizing: border-box;
            }}
            body {{
                margin: 0;
                padding: 0;
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            }}
            #calendar {{
                max-width: 100%;
                margin: 0 auto;
                background: white;
                border-radius: 12px;
                padding: 16px;
                box-shadow: 0 4px 20px rgba(0, 0, 0, 0.08);
            }}
            
            /* Header styling */
            .fc .fc-toolbar-title {{
                font-size: 1.4em;
                font-weight: 600;
                color: #1a1a2e;
            }}
            
            .fc .fc-button {{
                background: #4A90E2;
                border: none;
                border-radius: 6px;
                padding: 8px 12px;
                font-weight: 500;
                transition: all 0.2s ease;
            }}
            
            .fc .fc-button:hover {{
                background: #357ABD;
                transform: translateY(-1px);
            }}
            
            .fc .fc-button-active {{
                background: #2E5A8E !important;
            }}
            
            .fc .fc-today-button {{
                background: #16213e;
            }}
            
            /* Day grid styling */
            .fc .fc-daygrid-day {{
                transition: background 0.2s ease;
            }}
            
            .fc .fc-daygrid-day:hover {{
                background: rgba(74, 144, 226, 0.05);
            }}
            
            .fc .fc-day-today {{
                background: rgba(74, 144, 226, 0.1) !important;
            }}
            
            .fc .fc-daygrid-day-number {{
                font-weight: 500;
                padding: 8px;
            }}
            
            /* Event styling */
            .fc-event {{
                border-radius: 4px;
                padding: 2px 6px;
                font-size: 0.85em;
                cursor: pointer;
                transition: transform 0.1s ease, box-shadow 0.1s ease;
            }}
            
            .fc-event:hover {{
                transform: translateY(-1px);
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.15);
            }}
            
            /* Time grid styling */
            .fc .fc-timegrid-slot {{
                height: 48px;
            }}
            
            .fc .fc-timegrid-slot-label {{
                font-size: 0.85em;
                color: #666;
            }}
            
            /* List view styling */
            .fc .fc-list-event:hover td {{
                background: rgba(74, 144, 226, 0.1);
            }}
            
            /* Weekend styling */
            .fc .fc-day-sat, .fc .fc-day-sun {{
                background: rgba(0, 0, 0, 0.02);
            }}
            
            /* Scrollbar styling */
            .fc-scroller::-webkit-scrollbar {{
                width: 8px;
            }}
            
            .fc-scroller::-webkit-scrollbar-track {{
                background: #f1f1f1;
                border-radius: 4px;
            }}
            
            .fc-scroller::-webkit-scrollbar-thumb {{
                background: #c1c1c1;
                border-radius: 4px;
            }}
            
            .fc-scroller::-webkit-scrollbar-thumb:hover {{
                background: #a1a1a1;
            }}
            
            /* Tooltip */
            .event-tooltip {{
                position: fixed;
                background: #1a1a2e;
                color: white;
                padding: 12px 16px;
                border-radius: 8px;
                font-size: 0.9em;
                max-width: 300px;
                z-index: 10000;
                box-shadow: 0 4px 20px rgba(0, 0, 0, 0.2);
                pointer-events: none;
                opacity: 0;
                transition: opacity 0.2s ease;
            }}
            
            .event-tooltip.visible {{
                opacity: 1;
            }}
            
            .event-tooltip h4 {{
                margin: 0 0 8px 0;
                font-weight: 600;
            }}
            
            .event-tooltip p {{
                margin: 4px 0;
                opacity: 0.8;
            }}
        </style>
    </head>
    <body>
        <div id="calendar"></div>
        <div id="tooltip" class="event-tooltip"></div>
        
        <script>
            document.addEventListener('DOMContentLoaded', function() {{
                var calendarEl = document.getElementById('calendar');
                var tooltipEl = document.getElementById('tooltip');
                
                var events = {events_json};
                
                var calendar = new FullCalendar.Calendar(calendarEl, {{
                    initialView: '{initial_view}',
                    initialDate: '{initial_date}',
                    headerToolbar: {header_toolbar_json},
                    locale: '{locale}',
                    height: {height - 50},
                    weekends: {str(show_weekends).lower()},
                    selectable: {str(selectable).lower()},
                    editable: {str(editable).lower()},
                    dayMaxEvents: true,
                    navLinks: true,
                    slotMinTime: '07:00:00',
                    slotMaxTime: '18:00:00',
                    allDaySlot: true,
                    events: events,
                    
                    eventMouseEnter: function(info) {{
                        var event = info.event;
                        var props = event.extendedProps || {{}};
                        
                        var startStr = event.start ? event.start.toLocaleString('ko-KR', {{
                            month: 'short',
                            day: 'numeric',
                            hour: '2-digit',
                            minute: '2-digit'
                        }}) : '';
                        
                        var endStr = event.end ? event.end.toLocaleString('ko-KR', {{
                            month: 'short',
                            day: 'numeric',
                            hour: '2-digit',
                            minute: '2-digit'
                        }}) : '';
                        
                        var html = '<h4>' + event.title + '</h4>';
                        if (event.allDay) {{
                            html += '<p>📅 종일 이벤트</p>';
                        }} else {{
                            html += '<p>🕐 ' + startStr + '</p>';
                            if (endStr) {{
                                html += '<p>🕑 ' + endStr + '</p>';
                            }}
                        }}
                        
                        tooltipEl.innerHTML = html;
                        tooltipEl.classList.add('visible');
                    }},
                    
                    eventMouseLeave: function(info) {{
                        tooltipEl.classList.remove('visible');
                    }},
                    
                    eventClick: function(info) {{
                        // Send event data to Streamlit
                        var eventData = {{
                            type: 'eventClick',
                            id: info.event.id,
                            title: info.event.title,
                            start: info.event.start ? info.event.start.toISOString() : null,
                            end: info.event.end ? info.event.end.toISOString() : null,
                            allDay: info.event.allDay,
                            extendedProps: info.event.extendedProps
                        }};
                        
                        // Post message to parent (Streamlit)
                        window.parent.postMessage({{
                            type: 'streamlit:setComponentValue',
                            value: eventData
                        }}, '*');
                    }},
                    
                    dateClick: function(info) {{
                        var dateData = {{
                            type: 'dateClick',
                            date: info.dateStr,
                            allDay: info.allDay
                        }};
                        
                        window.parent.postMessage({{
                            type: 'streamlit:setComponentValue',
                            value: dateData
                        }}, '*');
                    }},
                    
                    datesSet: function(info) {{
                        // Track view changes
                        var viewData = {{
                            type: 'viewChange',
                            view: info.view.type,
                            start: info.start.toISOString(),
                            end: info.end.toISOString()
                        }};
                        
                        window.parent.postMessage({{
                            type: 'streamlit:setComponentValue',
                            value: viewData
                        }}, '*');
                    }}
                }});
                
                calendar.render();
                
                // Track tooltip position
                document.addEventListener('mousemove', function(e) {{
                    if (tooltipEl.classList.contains('visible')) {{
                        var x = e.clientX + 15;
                        var y = e.clientY + 15;
                        
                        // Keep tooltip in viewport
                        var rect = tooltipEl.getBoundingClientRect();
                        if (x + rect.width > window.innerWidth) {{
                            x = e.clientX - rect.width - 15;
                        }}
                        if (y + rect.height > window.innerHeight) {{
                            y = e.clientY - rect.height - 15;
                        }}
                        
                        tooltipEl.style.left = x + 'px';
                        tooltipEl.style.top = y + 'px';
                    }}
                }});
            }});
        </script>
    </body>
    </html>
    """
    
    # Render the component
    component_value = components.html(
        fullcalendar_html,
        height=height,
        scrolling=False
    )
    
    return component_value


def get_visible_events(db, calendar_ids: Optional[List[int]] = None) -> List[Dict[str, Any]]:
    """
    Get all visible events formatted for FullCalendar.
    
    Args:
        db: Database manager instance
        calendar_ids: Optional list of calendar IDs to filter
        
    Returns:
        List of events in FullCalendar format
    """
    return db.get_all_events_with_calendar_info()

