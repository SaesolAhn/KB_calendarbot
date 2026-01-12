'''
CALENDARBOT_v8.py
2025-12-10 최종 수정 by 단기인턴 김동휘
'''
import os, logging, shutil
import warnings
warnings.filterwarnings("ignore")

from datetime import datetime, date, time as dt_time, timedelta
import pandas as pd
import matplotlib
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import matplotlib.font_manager as fm

logging.getLogger('fontTools').setLevel(logging.WARNING)
logging.getLogger('matplotlib').setLevel(logging.WARNING)
logging.getLogger('PIL').setLevel(logging.WARNING)

try:    
    import tkinter as tk
    from tkinter import filedialog, messagebox
    TK_AVAILABLE = True
except Exception:
    TK_AVAILABLE = False
import pytz
from icalendar import Calendar, Event as IcalEvent
from dateutil.rrule import rrulestr

# ---------------- Configuration ----------------
DEFAULT_START_HOUR = 7
DEFAULT_END_HOUR   = 18
PLOT_START_HOUR    = DEFAULT_START_HOUR
PLOT_END_HOUR      = DEFAULT_END_HOUR

SPACE_BELOW_DATELABEL = 0.3 # Space between timed section top and date label area bottom
DATE_LABEL_AREA_HEIGHT = 0.6 # Height reserved for the date label text

SPACE_BELOW_ALLDAY_BAND = 0.5 # Space between date label area top and all-day band bottom
ALL_DAY_DISPLAY_HEIGHT = 0.5 # Height allocated per all-day event slot inside the band
MINIMUM_ALL_DAY_BAND_HEIGHT = 0.5 # Minimum height for all-day band even with few/no events
ALL_DAY_BAND_INTERNAL_PADDING_Y = 0.2 # Padding within the calculated dynamic all-day band height

TOP_MARGIN_Y = 0.001 # Padding at the very top above all-day band

TIMED_EVENT_TEXT_SIZE = 10
ALL_DAY_EVENT_TEXT_SIZE = 8
TIME_LABEL_FONT_SIZE = 10
DAY_LABEL_FONT_SIZE = 12

NUMBER_OF_WEEKS = 3

A3_WIDTH_INCHES = 16.53
A3_HEIGHT_INCHES = 11.69

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# ---------------- Fonts & Locale ----------------
def get_korean_font():
    priority = ['NanumGothic', 'Malgun Gothic', 'AppleGothic', 'Arial Unicode MS']
    available = {f.name for f in fm.fontManager.ttflist}
    for name in priority:
        if name in available: return name
    return 'sans-serif'

plt.rcParams['font.family'] = get_korean_font()
plt.rcParams['axes.unicode_minus'] = False

def get_korean_weekday(i):
    return ["월", "화", "수", "목", "금", "토", "일"][i]

def get_target_timezone(tzname='Asia/Seoul'):
    try: return pytz.timezone(tzname)
    except: return pytz.timezone('Asia/Seoul')

TARGET_TIMEZONE = get_target_timezone()

def format_time_only(dt):
    if isinstance(dt, datetime):
        return dt.strftime("%H:%M")
    return "종일"

def get_event_start(evt):
    if not evt: return None
    dt_raw = evt.get('DTSTART')
    if not dt_raw: return None
    dt = dt_raw.dt
    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            dt = TARGET_TIMEZONE.localize(dt)
        else:
            dt = dt.astimezone(TARGET_TIMEZONE)
    elif isinstance(dt, date):
        dt = TARGET_TIMEZONE.localize(datetime.combine(dt, dt_time.min))
    return dt

def get_ics_diff_text(old_path, new_path, target_start, target_end):
    raw_data = [] 
    try:
        with open(old_path, 'rb') as f: cal_old = Calendar.from_ical(f.read())
        with open(new_path, 'rb') as f: cal_new = Calendar.from_ical(f.read())

        events_old = {str(e.get('UID')): e for e in cal_old.walk('VEVENT')}
        events_new = {str(e.get('UID')): e for e in cal_new.walk('VEVENT')}

        # 1. [추가]
        for uid in set(events_new.keys()) - set(events_old.keys()):
            evt = events_new[uid]
            start_dt = get_event_start(evt)
            check_date = start_dt.date()
            if check_date and (target_start <= check_date <= target_end):
                s = str(evt.get('SUMMARY', '제목없음'))
                t_str = format_time_only(start_dt)
                d_header = start_dt.strftime("%m/%d")
                msg = f"[추가] {s} ({t_str})"
                raw_data.append((start_dt, d_header, msg))

        # 2. [삭제]
        for uid in set(events_old.keys()) - set(events_new.keys()):
            evt = events_old[uid]
            start_dt = get_event_start(evt)
            check_date = start_dt.date()
            if check_date and (target_start <= check_date <= target_end):
                s = str(evt.get('SUMMARY', '제목없음'))
                t_str = format_time_only(start_dt)
                d_header = start_dt.strftime("%m/%d")
                msg = f"[삭제] {s} ({t_str})"
                raw_data.append((start_dt, d_header, msg))

        # 3. [변경]
        for uid in set(events_new.keys()) & set(events_old.keys()):
            old_evt = events_old[uid]
            new_evt = events_new[uid]
            
            old_start = get_event_start(old_evt)
            new_start = get_event_start(new_evt)
            
            check_date = new_start.date()
            if not (check_date and (target_start <= check_date <= target_end)):
                continue

            s_old = str(old_evt.get('SUMMARY'))
            s_new = str(new_evt.get('SUMMARY'))
            
            d_header = new_start.strftime("%m/%d")

            if old_start != new_start:
                old_fmt = format_time_only(old_start)
                new_fmt = format_time_only(new_start)
                # 날짜가 바뀌었으면 날짜까지 표시, 시간만 바뀌었으면 시간만 표시
                if old_start.date() != new_start.date():
                    old_fmt = old_start.strftime("%m/%d %H:%M")
                    new_fmt = new_start.strftime("%m/%d %H:%M")
                
                msg = f"[변경] {s_new} ({old_fmt} → {new_fmt})"
                raw_data.append((new_start, d_header, msg))

            elif s_old != s_new:
                msg = f"[제목변경] {s_old} → {s_new}"
                raw_data.append((new_start, d_header, msg))

    except Exception as e:
        logging.error(f"Diff Error: {e}")
        return ["변경 내역 계산 중 오류"]

    # 시간순 정렬
    raw_data.sort(key=lambda x: x[0])

    final_lines = []
    last_header = None
    for _, header, msg in raw_data:
        if header != last_header:
            final_lines.append(f"{header}")
            last_header = header
        final_lines.append(f"{msg}") 

    return final_lines

def parse_ical_datetime(ical_dt, default_tz=TARGET_TIMEZONE):
    from datetime import datetime as dt, date as d
    if isinstance(ical_dt, d) and not isinstance(ical_dt, dt):
        dt_start = default_tz.localize(dt.combine(ical_dt, dt_time.min))
        return dt_start, True
    elif isinstance(ical_dt, dt):
        obj = ical_dt
        if obj.tzinfo is None:
            obj = default_tz.localize(obj)
        else:
            obj = obj.astimezone(default_tz)
        return obj, False
    return None, False

def fast_name_from_path(path):
    return os.path.splitext(os.path.basename(path))[0]

def parse_ics_to_dataframe(file_path, visualization_start_date, visualization_end_date):
    events_list = []
    calendar_name = "알 수 없는 캘린더"
    
    win_start = TARGET_TIMEZONE.localize(datetime.combine(visualization_start_date, dt_time.min)) - timedelta(days=1)
    win_end   = TARGET_TIMEZONE.localize(datetime.combine(visualization_end_date,   dt_time.max)) + timedelta(days=1)

    try:
        with open(file_path, "r", encoding="utf-8-sig", errors="replace") as f:
            cal = Calendar.from_ical(f.read())
        calendar_name = str(cal.get("X-WR-CALNAME", cal.get("NAME", fast_name_from_path(file_path)))).strip()

        base_components = []    
        override_components = []  
        override_map = {}         

        for component in cal.walk():
            if component.name != "VEVENT": continue
            ev = IcalEvent.from_ical(component.to_ical())
            uid = str(ev.get("uid", "")).strip()
            recurid_raw = ev.get("recurrence-id")
            if recurid_raw:
                recurid_dt, _ = parse_ical_datetime(recurid_raw.dt)
                if recurid_dt: override_map.setdefault(uid, set()).add(recurid_dt)
                override_components.append(ev)
            else:
                base_components.append(ev)

        for event in base_components:
            uid = str(event.get("uid", "")).strip()
            summary = str(event.get("summary", "제목 없음")).strip()
            dtstart_raw = event.get("dtstart")
            if not dtstart_raw: continue
            start_dt, is_all_day = parse_ical_datetime(dtstart_raw.dt)
            if not start_dt: continue

            dtend_raw = event.get("dtend")
            end_dt = None
            if dtend_raw: end_dt, _ = parse_ical_datetime(dtend_raw.dt)
            duration = None
            if end_dt: duration = end_dt - start_dt
            elif event.get("duration"):
                try: duration = event.get("duration").dt
                except: pass
            if not duration: duration = timedelta(days=1) if is_all_day else timedelta(hours=1)
            if not end_dt: end_dt = start_dt + duration

            exdates = set()
            if event.get("exdate"):
                ex_items = event.get("exdate")
                if not isinstance(ex_items, list): ex_items = [ex_items]
                for ex in ex_items:
                    for exdt in ex.dts:
                        ed, _ = parse_ical_datetime(exdt.dt)
                        if ed: exdates.add(ed)
            
            occs = [start_dt]
            rrule_raw = event.get("rrule")
            if rrule_raw:
                try:
                    rule = rrulestr(rrule_raw.to_ical().decode("utf-8"), dtstart=start_dt)
                    occs = rule.between(win_start, win_end, inc=True)
                except: pass
            
            for occ_start in occs:
                if occ_start in exdates: continue
                is_overridden = False
                if uid in override_map:
                    for ov_dt in override_map[uid]:
                        if ov_dt == occ_start: is_overridden = True; break
                if is_overridden: continue

                if is_all_day: occ_end = occ_start + (duration if duration else timedelta(days=1))
                else: occ_end = occ_start + duration
                
                if not (visualization_start_date <= occ_end.date() and visualization_end_date >= occ_start.date()):
                    continue

                events_list.append({
                    "Summary": summary,
                    "Start": occ_start,
                    "End": occ_end,
                    "IsAllDay": is_all_day,
                    "StartDate": occ_start.date(),
                    "EndDate": (occ_end - timedelta(days=1)).date() if is_all_day else occ_end.date(),
                })

        for event in override_components:
            summary = str(event.get("summary", "제목 없음")).strip()
            dtstart_raw = event.get("dtstart")
            if not dtstart_raw: continue
            o_start, is_all_day = parse_ical_datetime(dtstart_raw.dt)
            dtend_raw = event.get("dtend")
            o_end = None
            if dtend_raw: o_end, _ = parse_ical_datetime(dtend_raw.dt)
            if not o_end:
                dur = None
                if event.get("duration"):
                    try: dur = event.get("duration").dt
                    except: pass
                o_end = o_start + (dur if dur else (timedelta(days=1) if is_all_day else timedelta(hours=1)))
            
            if not (visualization_start_date <= o_end.date() and visualization_end_date >= o_start.date()):
                continue

            events_list.append({
                "Summary": summary,
                "Start": o_start,
                "End": o_end,
                "IsAllDay": is_all_day,
                "StartDate": o_start.date(),
                "EndDate": (o_end - timedelta(days=1)).date() if is_all_day else o_end.date(),
            })

    except Exception as e:
        logging.error("파싱 실패: %s", e)
        return pd.DataFrame(), calendar_name

    df = pd.DataFrame(events_list)
    if not df.empty:
        df = df.drop_duplicates(subset=["Summary", "Start", "End"]).sort_values(by="Start")
    
    return df, calendar_name

def time_to_numerical(dt_obj):
    if dt_obj is None: return None
    local = dt_obj.astimezone(TARGET_TIMEZONE)
    return local.hour + local.minute / 60.0 + local.second / 3600.0

def _get_renderer(fig):
    try: return fig.canvas.get_renderer()
    except:
        fig.canvas.draw()
        return fig.canvas.get_renderer()

def wrap_to_pixel_width(ax, text, max_width_px, fontsize):
    words = text.split()
    lines, cur = [], ""
    rend = _get_renderer(ax.figure)
    while words:
        trial = (cur + " " + words[0]).strip() if cur else words[0]
        t = ax.text(0, 0, trial, fontsize=fontsize)
        bb = t.get_window_extent(renderer=rend)
        t.remove()
        if bb.width <= max_width_px:
            cur = trial; words.pop(0)
        else:
            if cur: lines.append(cur); cur = ""
            else:
                lines.append(trial[:max(1, int(len(trial)*max_width_px/max(bb.width,1)))]+"…")
                words.pop(0)
    if cur: lines.append(cur)
    return "\n".join(lines)

def autosize_text_in_box(ax, rect_patch, text, max_font=12, min_font=6):
    fig = ax.figure
    rend = _get_renderer(fig)
    try: (x0, y0) = rect_patch.get_xy()
    except AttributeError:
        bbox = rect_patch.get_bbox(); x0, y0 = bbox.x0, bbox.y0
    w, h = rect_patch.get_width(), rect_patch.get_height()
    p0 = ax.transData.transform((x0, y0))
    p1 = ax.transData.transform((x0+w, y0+h))
    box_w_px = abs(p1[0] - p0[0]) * 0.96
    box_h_px = abs(p1[1] - p0[1]) * 0.92

    best = None
    fs = max_font
    while fs >= min_font:
        wrapped = wrap_to_pixel_width(ax, text, box_w_px, fs)
        tmp = ax.text(0, 0, wrapped, fontsize=fs)
        bb = tmp.get_window_extent(renderer=rend)
        tmp.remove()
        if bb.height <= box_h_px:
            best = (fs, wrapped); break
        fs -= 1
    if best is None: best = (min_font, text)
    return best

def create_visualization(schedule_df, display_workdays, start_hour, end_hour, calendar_name, output_base, change_logs=None):
    if schedule_df.empty or not display_workdays:
        logging.info("이벤트 없음: %s", calendar_name); return

    viz_start_date = display_workdays[0]
    viz_end_date = display_workdays[-1]

    filtered_df = schedule_df[(schedule_df['StartDate'] <= viz_end_date) & (schedule_df['EndDate'] >= viz_start_date)].copy()
    if filtered_df.empty:
        logging.info("기간 내 없음: %s", calendar_name); return

    day_to_x = {d: i for i, d in enumerate(display_workdays)}

    # Dynamic all-day band height
    daily_counts = {d: 0 for d in display_workdays}
    all_day_df = filtered_df[filtered_df['IsAllDay']]
    for _, r in all_day_df.iterrows():
        for single in display_workdays:
            if r['StartDate'] <= single <= r['EndDate']:
                daily_counts[single] += 1
    max_all_day = max(daily_counts.values() or [0])
    content_h = max_all_day * ALL_DAY_DISPLAY_HEIGHT
    all_day_band_h = max(content_h + ALL_DAY_BAND_INTERNAL_PADDING_Y, MINIMUM_ALL_DAY_BAND_HEIGHT)

    # Vertical anchors
    timed_top_y = start_hour
    date_label_text_y = timed_top_y - SPACE_BELOW_DATELABEL - (DATE_LABEL_AREA_HEIGHT / 2)
    date_label_area_top_y = timed_top_y - SPACE_BELOW_DATELABEL
    all_day_bottom_y = date_label_area_top_y - SPACE_BELOW_ALLDAY_BAND
    all_day_top_y = all_day_bottom_y - (all_day_band_h * 0.25)
    y_axis_top_limit = all_day_top_y - TOP_MARGIN_Y

    # Figure/axes
    fig, ax = plt.subplots()
    fig.set_size_inches(A3_WIDTH_INCHES, A3_HEIGHT_INCHES)
    ax.set_xlim(-0.5, len(display_workdays) - 0.5)
    ax.set_ylim(end_hour, y_axis_top_limit)

    # Y ticks every 30m
    hour_ticks = [h + i*0.5 for h in range(start_hour, end_hour) for i in range(2)]
    if end_hour not in hour_ticks:
        hour_ticks.append(end_hour)
    hour_ticks.sort()

    ax.set_yticks(hour_ticks)
    ax.set_yticklabels([f"{int(t):02}:{int((t-int(t))*60):02}" for t in hour_ticks], fontsize=TIME_LABEL_FONT_SIZE + 2)
    ax.set_ylabel("시간", fontsize=13)
    ax.yaxis.tick_left()
    ax.yaxis.set_label_position("left")

    for i in range(len(display_workdays) + 1):
        color = 'black' if (i > 0 and display_workdays[i-1].weekday() == 4) else 'lightgray'
        ax.plot([i-0.5, i-0.5], [y_axis_top_limit, end_hour], color=color, linewidth=(2.0 if color=='black' else 1.0), zorder=0.5)
    for t in hour_ticks:
        lw = 2.0 if t in (11.0, 13.0) else 0.5
        color = 'black' if lw == 2.0 else 'lightgray'
        ax.axhline(t, color=color, linewidth=lw, zorder=0)
    ax.axhline(timed_top_y, color='black', linewidth=1.0, zorder=1)
    ax.axhline(all_day_bottom_y, color='black', linewidth=1.0, zorder=1)

    for idx, day in enumerate(display_workdays):
        label = day.strftime("%m-%d") + f"({get_korean_weekday(day.weekday())})"
        ax.text(idx, date_label_text_y, label, ha='center', va='center', fontsize=DAY_LABEL_FONT_SIZE, fontweight='bold')

    tracks_per_day = {d: [] for d in display_workdays}
    pad_x = 0.05
    timed_df = filtered_df[~filtered_df['IsAllDay']].sort_values(by='Start')

    for _, row in timed_df.iterrows():
        start_dt, end_dt = row['Start'], row['End']
        d = start_dt.date()
        if d not in day_to_x: continue
        idx = day_to_x[d]

        start_num = max(time_to_numerical(start_dt), start_hour)
        end_num = min(time_to_numerical(end_dt), end_hour)
        if end_num <= start_num: continue
        
        clipped_top = start_num < start_hour
        clipped_bottom = end_num > end_hour

        day_tracks = tracks_per_day[d]
        assigned = -1
        for t_idx, intervals in enumerate(day_tracks):
            if not any(start_num < e and end_num > s for (s, e) in intervals):
                assigned = t_idx; intervals.append((start_num, end_num)); break
        if assigned == -1: assigned = len(day_tracks); day_tracks.append([(start_num, end_num)])
        tracks_per_day[d] = day_tracks

        cur_tracks = len(tracks_per_day[d])
        track_w = 1.0 / cur_tracks if cur_tracks else 1.0
        x_st = idx - 0.5 + (assigned * track_w) + pad_x
        h = end_num - start_num
        is_avail = "가능" in str(row['Summary'])
        
        rect = patches.FancyBboxPatch(
            (x_st, start_num), track_w - 2*pad_x, h, 
            boxstyle="round,pad=0.02",
            facecolor="none" if is_avail else "#4A90E2", 
            edgecolor="#4A90E2" if is_avail else "#000000",
            linewidth=1.8 if is_avail else 1.2,
            alpha=0.85, mutation_scale=0.1
        )
        ax.add_patch(rect)
        if clipped_top: ax.text(x_st + (track_w-2*pad_x)/2, start_num + 0.05, "▲", ha='center', va='bottom', fontsize=TIMED_EVENT_TEXT_SIZE)
        if clipped_bottom: ax.text(x_st + (track_w-2*pad_x)/2, start_num + h - 0.05, "▼", ha='center', va='top', fontsize=TIMED_EVENT_TEXT_SIZE)

        raw_label = str(row['Summary']).strip() if is_avail else f"{row['Summary']}\n{start_dt.strftime('%H:%M')}"
        fs, fitted = autosize_text_in_box(ax, rect, raw_label, max_font=10 if not is_avail else 8, min_font=6)
        txt_y = start_num + h*0.15 if is_avail else start_num + h/2
        ax.text(x_st + (track_w-2*pad_x)/2, txt_y, fitted, ha='center', va='center', fontsize=fs, color='black').set_clip_path(rect)

    all_day_stack = {d: 0 for d in display_workdays}
    for _, row in all_day_df.sort_values(by=['StartDate', 'EndDate']).iterrows():
        span = [d for d in display_workdays if row['StartDate'] <= d <= row['EndDate']]
        for d in span:
            idx = day_to_x[d]
            stack = all_day_stack[d]
            total = max(daily_counts[d], 1)
            tw = 1.0 / total
            x_st = idx - 0.5 + (stack * tw) + pad_x
            
            rect = patches.FancyBboxPatch(
                (x_st, start_hour), tw - 2*pad_x, end_hour - start_hour,
                boxstyle="round,pad=0.02", facecolor="#4A90E2", 
                edgecolor="#000000", linewidth=1.2,
                alpha=0.85, mutation_scale=0.1
            )
            ax.add_patch(rect)
            ax.text(x_st + (tw-2*pad_x)/2, start_hour + (end_hour-start_hour) - 0.05, "▼", ha='center', va='top', fontsize=TIMED_EVENT_TEXT_SIZE)
            fs, fitted = autosize_text_in_box(ax, rect, str(row['Summary']), max_font=10, min_font=6)
            ax.text(x_st + (tw-2*pad_x)/2, start_hour + (end_hour-start_hour)/2, fitted, ha='center', va='center', fontsize=fs, color='black').set_clip_path(rect)
            all_day_stack[d] += 1

    # Meta text & title
    title = f"{calendar_name}\n{display_workdays[0].strftime('%Y-%m-%d')} ~ {display_workdays[-1].strftime('%Y-%m-%d')} 일정"
    plt.title(title, fontsize=16, fontweight='bold', pad=40)
    plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.9])
    ax.set_xticks([]); ax.tick_params(axis='x', which='both', bottom=False, top=False, labelbottom=False)

    # ----------------  Log Display (Grouped by Date) ----------------
    final_logs = change_logs if change_logs else ["(기록 없음)"]
    
    base_text_list = ["변경 내역", "-"*20]
    overlay_text_list = [" ", " "] 

    count = 0
    for line in final_logs:
        if count >= 20:
            base_text_list.append("...더보기")
            overlay_text_list.append(" ")
            break
            
        if line.startswith("[") or line.startswith("변경사항 없음"):
            base_text_list.append(line)
            overlay_text_list.append(" ")
        else: 
            base_text_list.append(" ")
            overlay_text_list.append(line)
        count += 1

    full_text_str = "\n".join(base_text_list)
    overlay_text_str = "\n".join(overlay_text_list)

    ax.text(0.75, 1.02, full_text_str, transform=ax.transAxes, fontsize=9,
            color='yellow', fontweight='bold', va='bottom', ha='left',
            bbox=dict(boxstyle='round,pad=0.5', facecolor='black', alpha=0.7, edgecolor='none'),
            zorder=998)

    ax.text(0.75, 1.02, overlay_text_str, transform=ax.transAxes, fontsize=9,
            color='#FF8C00', fontweight='bold', va='bottom', ha='left',
            zorder=999)
    # -------------------------------------------------------------------------

    out_dir = os.path.dirname(output_base)
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    try:
        plt.savefig(f"{output_base}.jpg", dpi=300, bbox_inches='tight')
        plt.savefig(f"{output_base}.pdf", dpi=300, bbox_inches='tight')
        logging.info("✅ 저장됨: %s", os.path.basename(output_base))
    except Exception as e:
        logging.error("저장 오류: %s", e)
    finally:
        plt.close(fig)

def _collect_display_days(start_d: date, weeks: int):
    days, cur = [], start_d
    for _ in range(weeks):
        for i in range(7):
            d = cur + timedelta(days=i)
            if d.weekday() < 5: days.append(d)
        cur += timedelta(days=7)
    return days

# [MODE 1] Auto Update Mode (New -> Old)
def process_daily_update_mode(root_folder):
    new_dir = os.path.join(root_folder, "new")
    old_dir = os.path.join(root_folder, "old")
    if not os.path.exists(old_dir): os.makedirs(old_dir)
    
    new_files = [f for f in os.listdir(new_dir) if f.lower().endswith(".ics")]
    if not new_files:
        if TK_AVAILABLE: messagebox.showinfo("알림", "'new' 폴더에 ics 파일이 없습니다.")
        return

    display_workdays = _collect_display_days(date.today(), NUMBER_OF_WEEKS)
    viz_start, viz_end = display_workdays[0], display_workdays[-1]
    
    processed_count = 0
    for filename in new_files:
        new_path = os.path.join(new_dir, filename)
        old_path = os.path.join(old_dir, filename)
        
        logs = []
        if os.path.exists(old_path):
            logs = get_ics_diff_text(old_path, new_path, viz_start, viz_end)
            if not logs: logs = ["변경사항 없음"]
        else:
            logs = ["새로운 캘린더 추가됨"]
            
        df, cal_name = parse_ics_to_dataframe(new_path, viz_start, viz_end)
        if df.empty: continue
        
        safe_name = "".join(c for c in cal_name if c.isalnum() or c in (' ', '-', '_')) if cal_name else os.path.splitext(filename)[0]
        out_base = os.path.join(root_folder, safe_name)
        
        create_visualization(df, display_workdays, PLOT_START_HOUR, PLOT_END_HOUR, cal_name, out_base, change_logs=logs)
        processed_count += 1
        
    if processed_count > 0:
        if TK_AVAILABLE:
            if not messagebox.askyesno("확인", f"{processed_count}개 처리 완료.\n'new' -> 'old'로 파일을 이동하여 업데이트할까요?"):
                return
        for filename in new_files:
            src = os.path.join(new_dir, filename)
            dst = os.path.join(old_dir, filename)
            if os.path.exists(dst): os.remove(dst)
            shutil.move(src, dst)
        if TK_AVAILABLE: messagebox.showinfo("성공", "파일 갱신 완료!")

def select_calendars_and_run():
    if not TK_AVAILABLE: return
    root = tk.Tk(); root.withdraw()
    
    messagebox.showinfo("안내", "작업할 폴더를 선택하세요.\n(폴더 내부에 'new' 폴더가 있어야 합니다)")
    root_folder = filedialog.askdirectory(title="폴더 선택", mustexist=True)
    if not root_folder: return

    if os.path.basename(root_folder).lower() == 'new':
        root_folder = os.path.dirname(root_folder)

    process_daily_update_mode(root_folder)
    root.destroy()

if __name__ == "__main__":
    select_calendars_and_run()