import os, sys, glob, logging, argparse
from datetime import datetime, date, time as dt_time, timedelta
from collections import Counter
import pandas as pd
import matplotlib
matplotlib.rcParams["pdf.fonttype"] = 42
matplotlib.rcParams["ps.fonttype"] = 42
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import matplotlib.font_manager as fm

# Optional GUI
try:    
    import tkinter as tk
    from tkinter import filedialog, messagebox, Toplevel, Checkbutton, Button, Frame, Label, Scrollbar, Canvas, BooleanVar
    TK_AVAILABLE = True
except Exception:
    TK_AVAILABLE = False

# Calendars / time
import pytz
from icalendar import Calendar, Event as IcalEvent
from dateutil.rrule import rrulestr

# ---------------- Configuration ----------------
DEFAULT_START_HOUR = 7
DEFAULT_END_HOUR   = 18          # 6pm
PLOT_START_HOUR    = DEFAULT_START_HOUR
PLOT_END_HOUR      = DEFAULT_END_HOUR

SPACE_BELOW_DATELABEL = 0.3
DATE_LABEL_AREA_HEIGHT = 0.6
SPACE_BELOW_ALLDAY_BAND = 0.5
ALL_DAY_DISPLAY_HEIGHT = 0.5
MINIMUM_ALL_DAY_BAND_HEIGHT = 0.5
ALL_DAY_BAND_INTERNAL_PADDING_Y = 0.2
TOP_MARGIN_Y = 0.7

TIMED_EVENT_TEXT_SIZE = 10
ALL_DAY_EVENT_TEXT_SIZE = 8
TIME_LABEL_FONT_SIZE = 10
DAY_LABEL_FONT_SIZE = 12

NUMBER_OF_WEEKS = 3  # weekdays across 3 weeks

# A3 landscape (inches)
A3_WIDTH_INCHES = 16.53
A3_HEIGHT_INCHES = 11.69

# Wrapping heuristics
ESTIMATED_CHARS_PER_LINE_ALLDAY = 15
ESTIMATED_CHARS_PER_LINE_TIMED = 12

# Logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

# ---------------- Fonts & Locale ----------------
def get_korean_font():
    priority = ['NanumGothic', 'Malgun Gothic', 'AppleGothic', 'Arial Unicode MS']
    available = {f.name for f in fm.fontManager.ttflist}
    for name in priority:
        if name in available:
            return name
    print("경고: 한글 폰트를 찾지 못했습니다. 기본 폰트를 사용합니다.")
    return 'sans-serif'

plt.rcParams['font.family'] = get_korean_font()
plt.rcParams['axes.unicode_minus'] = False

def get_korean_weekday(i):
    return ["월", "화", "수", "목", "금", "토", "일"][i]

def get_target_timezone(tzname='Asia/Seoul'):
    try:
        return pytz.timezone(tzname)
    except Exception:
        logging.warning("알 수 없는 시간대 %s, Asia/Seoul로 대체", tzname)
        return pytz.timezone('Asia/Seoul')

TARGET_TIMEZONE = get_target_timezone()

# ---------------- ICS Helpers ----------------
def parse_ical_datetime(ical_dt, default_tz=TARGET_TIMEZONE):
    """Return (aware_datetime_in_target_tz, is_all_day)"""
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
            if component.name != "VEVENT":
                continue
            ev = IcalEvent.from_ical(component.to_ical())
            uid = str(ev.get("uid", "")).strip()
            recurid_raw = ev.get("recurrence-id")

            if recurid_raw:
                recurid_dt, _ = parse_ical_datetime(recurid_raw.dt)
                if recurid_dt is not None:
                    if recurid_dt.tzinfo is None:
                        recurid_dt = TARGET_TIMEZONE.localize(recurid_dt)
                    else:
                        recurid_dt = recurid_dt.astimezone(TARGET_TIMEZONE)
                    override_map.setdefault(uid, set()).add(recurid_dt)
                override_components.append(ev)
            else:
                base_components.append(ev)

        for event in base_components:
            uid = str(event.get("uid", "")).strip()
            summary = str(event.get("summary", "제목 없음")).strip()

            dtstart_raw = event.get("dtstart")
            if not dtstart_raw:
                continue

            start_dt, is_all_day = parse_ical_datetime(dtstart_raw.dt)
            if start_dt is None:
                logging.warning("시작시간 파싱 실패: %s (%s)", summary, os.path.basename(file_path))
                continue
            if start_dt.tzinfo is None:
                start_dt = TARGET_TIMEZONE.localize(start_dt)
            else:
                start_dt = start_dt.astimezone(TARGET_TIMEZONE)

            dtend_raw = event.get("dtend")
            end_dt = None
            if dtend_raw:
                end_dt, _ = parse_ical_datetime(dtend_raw.dt)
                if end_dt is not None:
                    end_dt = end_dt if end_dt.tzinfo else TARGET_TIMEZONE.localize(end_dt)
                    end_dt = end_dt.astimezone(TARGET_TIMEZONE)

            duration = None
            if not is_all_day:
                if end_dt is not None:
                    duration = end_dt - start_dt
                else:
                    duration = timedelta(hours=1)

            exdates, rdates = set(), []
            try:
                if event.get("exdate"):
                    ex_items = event.get("exdate")
                    for ex in (ex_items if isinstance(ex_items, list) else [ex_items]):
                        for exdt in ex.dts:
                            exd, _ = parse_ical_datetime(exdt.dt)
                            if exd is not None:
                                exd = exd if exd.tzinfo else TARGET_TIMEZONE.localize(exd)
                                exdates.add(exd.astimezone(TARGET_TIMEZONE))
                if event.get("rdate"):
                    rd_items = event.get("rdate")
                    for rd in (rd_items if isinstance(rd_items, list) else [rd_items]):
                        for rddt in rd.dts:
                            rdd, _ = parse_ical_datetime(rddt.dt)
                            if rdd is not None:
                                rdd = rdd if rdd.tzinfo else TARGET_TIMEZONE.localize(rdd)
                                rdates.append(rdd.astimezone(TARGET_TIMEZONE))
            except Exception as e:
                logging.warning("EXDATE/RDATE 파싱 오류 (%s): %s", summary, e)

            rrule_raw = event.get("rrule")
            if rrule_raw:
                try:
                    rule = rrulestr(rrule_raw.to_ical().decode("utf-8"), dtstart=start_dt)
                    occs = rule.between(win_start, win_end, inc=True)
                except Exception as e:
                    logging.warning("RRULE 파싱 실패 (%s): %s", summary, e)
                    occs = [start_dt]
            else:
                occs = [start_dt]
            occs.extend(rdates)
            occs = [o for o in occs if o not in exdates and o not in override_map.get(uid, set())]

            # 윈도우 내만 추가
            for occ_start in occs:
                if not (visualization_start_date <= occ_start.date() <= visualization_end_date):
                    continue

                if is_all_day:
                    occ_end = occ_start  
                else:
                    occ_end = occ_start + duration

                events_list.append({
                    "Summary": summary,
                    "Start": occ_start,
                    "End": occ_end,
                    "IsAllDay": is_all_day,
                    "StartDate": occ_start.date(),
                    "EndDate": occ_end.date(),
                })

        for event in override_components:
            summary = str(event.get("summary", "제목 없음")).strip()

            dtstart_raw = event.get("dtstart")
            if not dtstart_raw:
                continue
            o_start, is_all_day = parse_ical_datetime(dtstart_raw.dt)
            if o_start is None:
                continue
            o_start = o_start if o_start.tzinfo else TARGET_TIMEZONE.localize(o_start)
            o_start = o_start.astimezone(TARGET_TIMEZONE)

            dtend_raw = event.get("dtend")
            if dtend_raw:
                o_end, _ = parse_ical_datetime(dtend_raw.dt)
                if o_end is None:
                    continue
                o_end = o_end if o_end.tzinfo else TARGET_TIMEZONE.localize(o_end)
                o_end = o_end.astimezone(TARGET_TIMEZONE)
            else:
                o_end = o_start if is_all_day else (o_start + timedelta(hours=1))

            if not (visualization_start_date <= o_start.date() <= visualization_end_date):
                continue

            events_list.append({
                "Summary": summary,
                "Start": o_start,
                "End": o_end,
                "IsAllDay": is_all_day,
                "StartDate": o_start.date(),
                "EndDate": o_end.date(),
            })

    except Exception as e:
        logging.error("ICS 파싱 오류 (%s): %s", os.path.basename(file_path), e)
        return pd.DataFrame(), calendar_name

    df = pd.DataFrame(events_list)
    if df.empty:
        return df, calendar_name

    df = df.sort_values(by=["Start", "End", "Summary"]).drop_duplicates(
        subset=["Summary", "Start", "End"], keep="first"
    ).reset_index(drop=True)

    return df, calendar_name


# ---------------- Plot Helpers ----------------
def time_to_numerical(dt_obj):
    if dt_obj is None:
        return None
    local = dt_obj.astimezone(TARGET_TIMEZONE)
    return local.hour + local.minute / 60.0 + local.second / 3600.0

def wrap_text_by_chars(text, max_chars):
    if not text:
        return ""
    words, lines, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) > max_chars and cur:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    lines.append(cur)
    return "\n".join(lines)
import textwrap

def _get_renderer(fig):
    # 측정을 위해 렌더러 필요
    try:
        return fig.canvas.get_renderer()
    except Exception:
        fig.canvas.draw()
        return fig.canvas.get_renderer()

def wrap_to_pixel_width(ax, text, max_width_px, fontsize):
    """픽셀 단위로 줄바꿈해서 각 줄이 max_width_px를 넘지 않게."""
    words = text.split()
    lines, cur = [], ""
    rend = _get_renderer(ax.figure)
    while words:
        trial = (cur + " " + words[0]).strip() if cur else words[0]
        t = ax.text(0, 0, trial, fontsize=fontsize, va='center', ha='center')
        bb = t.get_window_extent(renderer=rend)
        t.remove()
        if bb.width <= max_width_px:
            cur = trial
            words.pop(0)
        else:
            if cur:
                lines.append(cur); cur = ""
            else:
                lines.append(trial[:max(1, int(len(trial)*max_width_px/max(bb.width,1)))]+"…")
                words.pop(0)
    if cur:
        lines.append(cur)
    return "\n".join(lines)

def autosize_text_in_box(ax, rect_patch, text, max_font=12, min_font=6):

    fig = ax.figure
    rend = _get_renderer(fig)

    # 데이터좌표→픽셀폭/높이 변환
    try:
        (x0, y0) = rect_patch.get_xy()
    except AttributeError:
        bbox = rect_patch.get_bbox()
        x0, y0 = bbox.x0, bbox.y0
    w, h = rect_patch.get_width(), rect_patch.get_height()
    x1, y1 = x0 + w, y0 + h
    p0 = ax.transData.transform((x0, y0))
    p1 = ax.transData.transform((x1, y1))
    box_w_px = abs(p1[0] - p0[0])
    box_h_px = abs(p1[1] - p0[1])
    box_w_px *= 0.96
    box_h_px *= 0.92

    best = None
    fs = max_font
    while fs >= min_font:
        wrapped = wrap_to_pixel_width(ax, text, box_w_px, fs)
        tmp = ax.text(0, 0, wrapped, fontsize=fs, va='center', ha='center')
        bb = tmp.get_window_extent(renderer=rend)
        tmp.remove()
        if bb.height <= box_h_px:
            best = (fs, wrapped)
            break
        fs -= 1

    if best is None:
        fs = min_font
        wrapped = wrap_to_pixel_width(ax, text, box_w_px, fs)
        lines = wrapped.split("\n")
        while True:
            tmp = ax.text(0, 0, "\n".join(lines), fontsize=fs)
            bb = tmp.get_window_extent(renderer=rend)
            tmp.remove()
            if bb.height <= box_h_px or len(lines) <= 1:
                break
            lines = lines[:-1]
            lines[-1] = (lines[-1][:max(1, int(len(lines[-1])*0.9))] + "…")
        best = (fs, "\n".join(lines))

    return best

# ---------------- Plot ----------------
def create_visualization(schedule_df, display_workdays, start_hour, end_hour, calendar_name, output_base):
    if schedule_df.empty or not display_workdays:
        logging.info("표시할 이벤트 없음: %s", calendar_name); return

    viz_start_date = display_workdays[0]
    viz_end_date = display_workdays[-1]

    filtered_df = schedule_df[(schedule_df['StartDate'] <= viz_end_date) & (schedule_df['EndDate'] >= viz_start_date)].copy()
    if filtered_df.empty:
        logging.info("기간 내 이벤트 없음: %s", calendar_name); return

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
    all_day_top_y = all_day_bottom_y - all_day_band_h
    all_day_text_base_y = all_day_top_y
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
    # tick labels size (keep your constant or bump it a bit)
    ax.set_yticklabels([f"{int(t):02}:{int((t-int(t))*60):02}" for t in hour_ticks],
                    fontsize=TIME_LABEL_FONT_SIZE + 2)

    # Put Y label on the LEFT and make it bigger
    ax.set_ylabel("시간", fontsize=13)
    ax.yaxis.tick_left()
    ax.yaxis.set_label_position("left")

    # Day separators (Friday boundary bold)
    for i in range(len(display_workdays) + 1):
        color = 'black' if (i > 0 and display_workdays[i-1].weekday() == 4) else 'lightgray'
        ax.plot([i-0.5, i-0.5], [y_axis_top_limit, end_hour], color=color, linewidth=(2.0 if color=='black' else 1.0), zorder=0.5)

    # Hour lines; lunch bold 11:00 and 13:00
    for t in hour_ticks:
        lw = 2.0 if t in (11.0, 13.0) else 0.5
        color = 'black' if lw == 2.0 else 'lightgray'
        ax.axhline(t, color=color, linewidth=lw, zorder=0)

    # Section lines
    ax.axhline(timed_top_y, color='black', linewidth=1.0, zorder=1)
    ax.axhline(all_day_bottom_y, color='black', linewidth=1.0, zorder=1)

    # Date labels
    for idx, day in enumerate(display_workdays):
        label = day.strftime("%m-%d") + f"({get_korean_weekday(day.weekday())})"
        ax.text(idx, date_label_text_y, label, ha='center', va='center', fontsize=DAY_LABEL_FONT_SIZE, fontweight='bold')

    # All-day events
    all_day_stack_pos = {d: 0 for d in display_workdays}
    for _, row in all_day_df.sort_values(by=['StartDate', 'EndDate', 'Summary']).iterrows():
        span_days = [d for d in display_workdays if row['StartDate'] <= d <= row['EndDate']]
        for d in span_days:
            idx = day_to_x[d]
            stack = all_day_stack_pos[d]
            y_text = all_day_text_base_y + (stack * ALL_DAY_DISPLAY_HEIGHT) + (ALL_DAY_DISPLAY_HEIGHT / 2)
            wrapped = wrap_text_by_chars(row['Summary'], ESTIMATED_CHARS_PER_LINE_ALLDAY)
            if len(wrapped) > 30: wrapped = wrapped[:27] + "..."
            ax.text(idx, y_text, wrapped, ha='center', va='center', fontsize=ALL_DAY_EVENT_TEXT_SIZE)
            all_day_stack_pos[d] += 1

    # Timed events
    tracks_per_day = {d: [] for d in display_workdays}
    pad_x = 0.05
    timed_df = filtered_df[~filtered_df['IsAllDay']]
    timed_df = timed_df[timed_df['StartDate'].isin(display_workdays)].sort_values(by='Start')

    for _, row in timed_df.iterrows():
        start_dt = row['Start']; end_dt = row['End']
        d = start_dt.date()
        if d not in day_to_x: continue
        idx = day_to_x[d]

        start_num = time_to_numerical(start_dt)
        end_num = time_to_numerical(end_dt)
        clamped_start = max(start_num, start_hour)
        clamped_end = min(end_num, end_hour)
        if clamped_end <= clamped_start: continue

        clipped_top = start_num < start_hour
        clipped_bottom = end_num > end_hour

        # track assignment
        day_tracks = tracks_per_day[d]
        assigned = -1
        for t_idx, intervals in enumerate(day_tracks):
            overlap = any(clamped_start < e and clamped_end > s for (s, e) in intervals)
            if not overlap:
                assigned = t_idx
                intervals.append((clamped_start, clamped_end))
                break
        if assigned == -1:
            assigned = len(day_tracks)
            day_tracks.append([(clamped_start, clamped_end)])
        tracks_per_day[d] = day_tracks

        # draw patch
        cur_tracks = len(tracks_per_day[d])
        track_w = 1.0 / cur_tracks if cur_tracks > 0 else 1.0
        x_start = idx - 0.5 + (assigned * track_w) + pad_x
        y_start = clamped_start
        height = clamped_end - clamped_start

        rect = patches.FancyBboxPatch(
            (x_start, y_start),
            track_w - 2*pad_x,
            height,
            boxstyle="round,pad=0.02",
            facecolor="#4A90E2",
            alpha=0.85,
            mutation_scale=0.1
        )
        ax.add_patch(rect)

        if clipped_top:
            ax.text(x_start + (track_w - 2*pad_x)/2, y_start + 0.05, "▲", ha='center', va='bottom', fontsize=TIMED_EVENT_TEXT_SIZE)
        if clipped_bottom:
            ax.text(x_start + (track_w - 2*pad_x)/2, y_start + height - 0.05, "▼", ha='center', va='top', fontsize=TIMED_EVENT_TEXT_SIZE)

        # label_time = start_dt.strftime('%H:%M')
        # wrapped = wrap_text_by_chars(row['Summary'], ESTIMATED_CHARS_PER_LINE_TIMED)
        # final_label = f"{wrapped}\n{label_time}"

        # num_lines = final_label.count('\n') + 1
        # est_line_h = (TIMED_EVENT_TEXT_SIZE / 10.0) * 0.4
        # est_total_h = num_lines * est_line_h
        # if est_total_h > height * 0.9:
        #     max_lines = max(1, int((height * 0.9) / est_line_h))
        #     max_chars_per_line = 20
        #     lines = final_label.split('\n')[:max_lines]
        #     trunc_lines = [(ln if len(ln) <= max_chars_per_line else ln[:max_chars_per_line-3] + '...') for ln in lines]
        #     final_label = '\n'.join(trunc_lines) or '...'

        # text_x = x_start + (track_w - 2*pad_x)/2
        # text_y = y_start + height / 2
        # ax.text(text_x, text_y, final_label, ha='center', va='center', fontsize=TIMED_EVENT_TEXT_SIZE, color='black')
        label_time = start_dt.strftime('%H:%M')
        raw_label = f"{row['Summary']}\n{label_time}"

        # 네모 패치(rect)와 동일한 clip-path 안에 정확히 맞도록 자동 폰트 조정
        fs, fitted = autosize_text_in_box(ax, rect, raw_label,
                                        max_font=TIMED_EVENT_TEXT_SIZE,  # 10 → 필요시 더 키워도 됨
                                        min_font=6)

        txt = ax.text(
            x_start + (track_w - 2*pad_x)/2,
            y_start + height/2,
            fitted,
            ha='center', va='center',
            fontsize=fs, color='black', clip_on=True
        )
        # 네모 밖으로 튀는 글자는 잘려나가도록 clip-path 지정
        txt.set_clip_path(rect)

        # All-day band background
        ax.add_patch(patches.Rectangle((-0.5, all_day_top_y), len(display_workdays), all_day_band_h,
                                    facecolor='lightgrey', alpha=0.3, zorder=0))

        # Meta text & title
        cal_y = all_day_top_y - (TOP_MARGIN_Y / 2)
        ax.text(-0.5, cal_y, f"캘린더: {calendar_name}", ha='left', va='center', fontsize=10, fontweight='bold')
        title = f"{calendar_name}\n{display_workdays[0].strftime('%Y-%m-%d')} ~ {display_workdays[-1].strftime('%Y-%m-%d')} 주간 일정 ({start_hour:02d}:00 - {end_hour:02d}:00)"
        plt.title(title, fontsize=16, fontweight='bold', pad=30)
        plt.tight_layout(rect=[0.01, 0.01, 0.99, 0.9])
        ax.set_xticks([])          
        ax.tick_params(axis='x', which='both', bottom=False, top=False, labelbottom=False)

    out_dir = os.path.dirname(output_base)
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)

    try:
        plt.savefig(f"{output_base}.jpg", dpi=300, bbox_inches='tight')
        plt.savefig(f"{output_base}.pdf", dpi=300, bbox_inches='tight')
        logging.info("✅ 저장됨: %s → .jpg / .pdf", os.path.basename(output_base))
    except Exception as e:
        logging.error("저장 오류: %s", e)
        if TK_AVAILABLE:
            messagebox.showerror("저장 오류", f"파일 저장 중 오류:\n{e}")
    finally:
        plt.close(fig)



# ---------------- Orchestration ----------------
def _parse_hours(hh_range: str):
    try:
        s, e = hh_range.split("-")
        return int(s), int(e)
    except Exception:
        return DEFAULT_START_HOUR, DEFAULT_END_HOUR

def _collect_display_days(start_d: date, weeks: int):
    days, cur = [], start_d
    for _ in range(weeks):
        for i in range(7):
            d = cur + timedelta(days=i)
            if d.weekday() < 5:
                days.append(d)
        cur += timedelta(days=7)
    return days

def process_files(ics_files, base_folder):
    today = date.today()
    display_workdays = _collect_display_days(today, NUMBER_OF_WEEKS)
    if not display_workdays:
        if TK_AVAILABLE:
            messagebox.showerror("오류", "시각화할 평일 날짜 범위를 계산할 수 없습니다.")
        return

    viz_start, viz_end = display_workdays[0], display_workdays[-1]
    out_root = base_folder or os.getcwd()

    processed = 0
    logging.info("--- %s ~ %s 평일 일정 ( %02d:00-%02d:00 ) ---",
                 viz_start.strftime('%Y-%m-%d'), viz_end.strftime('%Y-%m-%d'),
                 PLOT_START_HOUR, PLOT_END_HOUR)

    for ics_path in ics_files:
        logging.info("파싱 시작: %s", ics_path)
        df, cal_name = parse_ics_to_dataframe(ics_path, viz_start, viz_end)
        logging.info("파싱 완료: %s / %d rows", cal_name, len(df))
        if df.empty:
            logging.info("이벤트 없음: %s", os.path.basename(ics_path))
            continue

        base_name = cal_name or fast_name_from_path(ics_path)
        base_name = "".join(c for c in base_name if c.isalnum() or c in (' ', '-', '_'))
        out_base = os.path.join(
            out_root,
            f"{base_name}_{viz_start.strftime('%Y%m%d')}-{viz_end.strftime('%Y%m%d')}_{PLOT_START_HOUR}-{PLOT_END_HOUR}"
        )
        create_visualization(df, display_workdays, PLOT_START_HOUR, PLOT_END_HOUR, cal_name, out_base)
        processed += 1

    if TK_AVAILABLE:
        if processed == 0:
            messagebox.showinfo("완료", "선택된 캘린더에서 시각화할 이벤트를 찾지 못했습니다.")
        else:
            messagebox.showinfo("완료", f"{processed}개 캘린더의 일정표 생성이 완료되었습니다.\n파일은 선택하신 폴더(또는 하위폴더)에 저장되었습니다.")
    else:
        logging.info("완료: %d개 캘린더 처리", processed)

def select_calendars_and_run():
    if not TK_AVAILABLE:
        print("tkinter 미탑재 환경입니다. 대신 --headless 모드를 사용하세요.")
        return

    # Root
    root = tk.Tk()
    root.withdraw()
    root.update()

    # Make the folder dialog reliably on top
    try:
        root.attributes("-topmost", True)
    except Exception:
        pass

    logging.info("폴더 선택 대기중…")
    messagebox.showinfo("안내", ".ics 파일이 들어있는 폴더를 선택하세요.")
    ics_folder = filedialog.askdirectory(title="📁 캘린더 폴더 선택", mustexist=True)
    try:
        root.attributes("-topmost", False)
    except Exception:
        pass

    if not ics_folder:
        messagebox.showinfo("취소", "폴더 선택이 취소되었습니다.")
        root.destroy()
        return

    logging.info("선택된 폴더: %s", ics_folder)
    messagebox.showinfo("검색 중", "하위 폴더를 포함해 .ics 파일을 검색합니다.\n파일 수에 따라 수 초 소요될 수 있습니다.")
     # -------- robust recursive .ics search (case-insensitive) --------
    def find_ics_files(root_dir):
        hits = []
        for dirpath, dirnames, filenames in os.walk(root_dir):
            for fn in filenames:
                if fn.lower().endswith(".ics"):  # case-insensitive
                    hits.append(os.path.join(dirpath, fn))
        return hits

    all_ics = find_ics_files(ics_folder)
    logging.info("발견된 .ics 파일 수: %d", len(all_ics))

    if not all_ics:
        messagebox.showwarning("경고", "선택된 폴더(및 하위폴더)에 .ics 파일이 없습니다.")
        root.destroy()
        return

        # -------- read human-friendly calendar names from ICS --------
    from icalendar import Calendar

    def read_calendar_title(ics_path: str, root_dir: str) -> tuple[str, str]:
        """
        Returns (display_title, disambig_suffix).
        display_title uses X-WR-CALNAME or NAME, fallback to filename.
        disambig_suffix is a short relpath used only when duplicates exist.
        """
        title = None
        try:
            with open(ics_path, "r", encoding="utf-8-sig", errors="replace") as f:
                cal = Calendar.from_ical(f.read())
            # Prefer X-WR-CALNAME, then NAME
            raw = cal.get("X-WR-CALNAME", cal.get("NAME"))
            if raw is not None:
                title = str(raw).strip()
        except Exception:
            pass
        if not title:
            title = fast_name_from_path(ics_path)
        rel = os.path.relpath(os.path.dirname(ics_path), start=root_dir)
        return title, rel

    # Build (title -> paths) first to detect duplicates
    title_buckets = {}
    meta_list = []  # [(title, rel, path)]
    for p in all_ics:
        t, rel = read_calendar_title(p, ics_folder)
        meta_list.append((t, rel, p))
        title_buckets.setdefault(t, []).append(p)

    # Create label->path map (disambiguate duplicates by adding relpath)
    cal_map = {}
    for t, rel, p in meta_list:
        if len(title_buckets[t]) == 1:
            label = t
        else:
            # duplicate title: add short disambiguator
            rel_disp = "." if rel in ("", ".") else rel
            label = f"{t} — {rel_disp}"
        # If label still collides (very rare), add filename
        if label in cal_map:
            label = f"{label} — {os.path.basename(p)}"
        cal_map[label] = p

    cal_names = sorted(cal_map.keys())
    logging.info("체크박스 항목 수: %d", len(cal_names))

    # -------- build the chooser on the ROOT window (avoid hidden Toplevel) --------
    try:
        root.deiconify()
    except Exception:
        pass
    root.title("🗓️ 캘린더 선택")
    root.geometry("420x520+120+120")

    try:
        root.lift()
        root.attributes("-topmost", True)
        root.after(250, lambda: root.attributes("-topmost", False))
        root.focus_force()
    except Exception:
        pass

    for child in root.winfo_children():
        child.destroy()

    Label(root, text="생성할 캘린더를 선택하세요:", pady=10).pack()

    canvas = Canvas(root)
    scrollbar = Scrollbar(root, orient="vertical", command=canvas.yview)
    scrollable = Frame(canvas)
    scrollable.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=scrollable, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    vars_ = {}
    for name in cal_names:
        var = BooleanVar(value=False)
        vars_[name] = var
        Checkbutton(scrollable, text=name, variable=var, anchor='w', padx=10).pack(fill='x', expand=True)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    def on_submit():
        selected = [cal_map[n] for n, v in vars_.items() if v.get()]
        logging.info("선택된 캘린더 수: %d", len(selected))
        if not selected:
            messagebox.showinfo("알림", "선택된 캘린더가 없습니다.")
            return
        process_files(selected, ics_folder)
        try:
            root.destroy()
        except Exception:
            pass

    Button(root, text="선택 완료 및 생성", command=on_submit).pack(pady=10)

    logging.info("선택창 표시 준비 완료")
    root.update_idletasks()
    root.mainloop()

# ---------------- CLI / Entry ----------------
def run_headless(ics_dir, calendars_csv, start_str, weeks, hours_str, out_dir):
    global NUMBER_OF_WEEKS, PLOT_START_HOUR, PLOT_END_HOUR
    start_d = date.fromisoformat(start_str) if start_str else date.today()
    NUMBER_OF_WEEKS = weeks if weeks else NUMBER_OF_WEEKS
    if hours_str:
        PLOT_START_HOUR, PLOT_END_HOUR = _parse_hours(hours_str)

    all_ics = glob.glob(os.path.join(ics_dir, "**", "*.ics"), recursive=True)
    if not all_ics:
        logging.error("선택된 폴더에 .ics 파일이 없습니다.")
        return

    names = [fast_name_from_path(p) for p in all_ics]
    cnt = Counter(names)
    cal_map = {}
    for p in all_ics:
        n = fast_name_from_path(p)
        key = n if cnt[n] == 1 else f"{n} — {os.path.relpath(os.path.dirname(p), start=ics_dir)}"
        cal_map[key] = p

    to_pick = list(cal_map.keys()) if not calendars_csv else [c.strip() for c in calendars_csv.split(",")]
    missing = [c for c in to_pick if c not in cal_map]
    if missing:
        logging.warning("다음 캘린더를 찾지 못했습니다(건너뜀): %s", missing)
    files = [cal_map[c] for c in to_pick if c in cal_map]
    if not files:
        logging.error("처리할 캘린더가 없습니다.")
        return

    display_workdays = _collect_display_days(start_d, NUMBER_OF_WEEKS)
    if not display_workdays:
        logging.error("시각화할 평일 범위를 계산할 수 없습니다.")
        return
    viz_start, viz_end = display_workdays[0], display_workdays[-1]
    out_root = out_dir or ics_dir

    processed = 0
    logging.info("Headless 생성: %s ~ %s / %02d-%02d", viz_start, viz_end, PLOT_START_HOUR, PLOT_END_HOUR)
    for fpath in files:
        df, cal_name = parse_ics_to_dataframe(fpath, viz_start, viz_end)
        if df.empty:
            logging.info("무시: %s (이벤트 없음)", os.path.basename(fpath))
            continue
        base = cal_name or fast_name_from_path(fpath)
        base = "".join(c for c in base if c.isalnum() or c in (' ', '-', '_'))
        out_base = os.path.join(out_root, f"{base}_{viz_start.strftime('%Y%m%d')}-{viz_end.strftime('%Y%m%d')}_{PLOT_START_HOUR}-{PLOT_END_HOUR}")
        create_visualization(df, display_workdays, PLOT_START_HOUR, PLOT_END_HOUR, cal_name, out_base)
        processed += 1
    logging.info("완료: %d개 캘린더", processed)

def parse_args():
    ap = argparse.ArgumentParser(description="ICS → A3 주간 일정 이미지/PDF 생성기 (KST)")
    ap.add_argument("--headless", action="store_true", help="GUI 없이 실행")
    ap.add_argument("--ics_dir", help="ICS 파일 폴더 경로")
    ap.add_argument("--calendars", help="선택할 캘린더명 CSV (미지정 시 폴더 내 전체)")
    ap.add_argument("--start", help="시작 날짜 YYYY-MM-DD (기본: 오늘)")
    ap.add_argument("--weeks", type=int, help="주 수 (기본 3)")
    ap.add_argument("--hours", help="시간 범위, 예: 07-18")
    ap.add_argument("--out", help="결과 저장 폴더 (기본: --ics_dir)")
    return ap.parse_args()

import logging
for name in (
    "fontTools",                # everything from FontTools
    "fontTools.subset",         # the subsetting module specifically
    "matplotlib.font_manager",  # font scanning
    "matplotlib.backends.backend_pdf",  # PDF writer
):
    logging.getLogger(name).setLevel(logging.WARNING)  # or logging.ERROR

if __name__ == "__main__":
    args = parse_args()
    if args.headless:
        if not args.ics_dir:
            print("사용법: --headless 모드에는 --ics_dir 가 필요합니다.")
            sys.exit(1)
        run_headless(args.ics_dir, args.calendars, args.start, args.weeks, args.hours, args.out)
    else:
        select_calendars_and_run()
