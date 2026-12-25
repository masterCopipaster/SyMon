import os
import sys
import math
from datetime import datetime
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, TextBox, RadioButtons, Button
from matplotlib.ticker import FixedLocator, FuncFormatter

if sys.stdout is None: sys.stdout = open(os.devnull, "w")
if sys.stderr is None: sys.stderr = open(os.devnull, "w")

from device_manager import (
    LOG_FILENAMES,
    load_config_vars_from_dir,
    ask_log_directory,
    show_msg,
    ask_confirm,
    download_logs_via_usb,
    clear_logs_via_usb,
    open_config_editor_window
)

def polyfit2(x_list, y_list):
    n = len(x_list)
    if n == 0:
        return 0.0, 0.0, 0.0
    if n == 1:
        return 0.0, 0.0, float(y_list[0])
    if n == 2:
        dx = float(x_list[1] - x_list[0])
        if abs(dx) < 1e-12:
            return 0.0, 0.0, (y_list[0] + y_list[1]) * 0.5
        b = (y_list[1] - y_list[0]) / dx
        c = y_list[0] - b * x_list[0]
        return 0.0, b, c

    sx = sx2 = sx3 = sx4 = 0.0
    sy = sxy = sx2y = 0.0
    for x, y in zip(x_list, y_list):
        x, y = float(x), float(y)
        x2 = x * x
        sx += x
        sx2 += x2
        sx3 += x2 * x
        sx4 += x2 * x2
        sy += y
        sxy += x * y
        sx2y += x2 * y

    m = [[sx4, sx3, sx2, sx2y], [sx3, sx2, sx, sxy], [sx2, sx, float(n), sy]]
    for i in range(3):
        max_row = max(range(i, 3), key=lambda k: abs(m[k][i]))
        m[i], m[max_row] = m[max_row], m[i]
        if abs(m[i][i]) < 1e-12:
            denom = n * sx2 - sx * sx
            if abs(denom) < 1e-12:
                return 0.0, 0.0, sy / n
            b = (n * sxy - sx * sy) / denom
            return 0.0, b, (sy - b * sx) / n
        for k in range(i + 1, 3):
            factor = m[k][i] / m[i][i]
            for j in range(i, 4):
                m[k][j] -= factor * m[i][j]

    c = m[2][3] / m[2][2]
    b = (m[1][3] - m[1][2] * c) / m[1][1]
    a = (m[0][3] - m[0][2] * c - m[0][1] * b) / m[0][0]
    return a, b, c

def smart_polyfit(x_list, y_list, min_improve=0.30, noise_floor=0.15):
    n = len(x_list)
    if n == 0:
        return 0.0, 0.0, 0.0
    if n == 1:
        return 0.0, 0.0, float(y_list[0])

    sx = sx2 = sy = sxy = 0.0
    for x, y in zip(x_list, y_list):
        x, y = float(x), float(y)
        sx += x
        sx2 += x * x
        sy += y
        sxy += x * y

    denom1 = n * sx2 - sx * sx
    if abs(denom1) < 1e-12:
        return 0.0, 0.0, sy / n

    b1 = (n * sxy - sx * sy) / denom1
    c1 = (sy - b1 * sx) / n
    if n < 3:
        return 0.0, b1, c1

    sx3 = sx4 = sx2y = 0.0
    for x, y in zip(x_list, y_list):
        x, y = float(x), float(y)
        x2 = x * x
        sx3 += x2 * x
        sx4 += x2 * x2
        sx2y += x2 * y

    m = [[sx4, sx3, sx2, sx2y], [sx3, sx2, sx, sxy], [sx2, sx, float(n), sy]]
    for i in range(3):
        max_row = max(range(i, 3), key=lambda k: abs(m[k][i]))
        m[i], m[max_row] = m[max_row], m[i]
        if abs(m[i][i]) < 1e-12:
            return 0.0, b1, c1
        for k in range(i + 1, 3):
            factor = m[k][i] / m[i][i]
            for j in range(i, 4):
                m[k][j] -= factor * m[i][j]

    c2 = m[2][3] / m[2][2]
    b2 = (m[1][3] - m[1][2] * c2) / m[1][1]
    a2 = (m[0][3] - m[0][2] * c2 - m[0][1] * b2) / m[0][0]

    if b2 >= 0.0 and a2 < 0.0:
        return 0.0, b1, c1

    span_x = max(abs(float(x)) for x in x_list)
    if abs(a2) * (span_x * span_x) < noise_floor:
        return 0.0, b1, c1

    sse1 = sum((float(y) - (b1 * float(x) + c1)) ** 2 for x, y in zip(x_list, y_list))
    sse2 = sum((float(y) - ((a2 * float(x) + b2) * float(x) + c2)) ** 2 for x, y in zip(x_list, y_list))

    if sse1 < 1e-9 or (sse1 - sse2) / sse1 < min_improve:
        return 0.0, b1, c1
    return a2, b2, c2

def solve_poly2(coeffs, target_y):
    a, b, c = coeffs
    c0 = c - float(target_y)
    if abs(a) < 1e-12:
        return (-c0 / b,) if abs(b) >= 1e-12 else ()
    d = b * b - 4.0 * a * c0
    if abs(d) < 1e-12:
        return (-b / (2.0 * a),)
    if d < 0.0:
        return ()
    sqrt_d = math.sqrt(d)
    q = -0.5 * (b + (sqrt_d if b >= 0.0 else -sqrt_d))
    x1 = q / a
    x2 = c0 / q if abs(q) > 1e-12 else (-b + sqrt_d) / (2.0 * a)
    return (x1, x2) if x1 <= x2 else (x2, x1)

MAX_TTL_CAP = 2592000.0

def parse_logs_from_dir(log_dir):
    if not log_dir or not os.path.isdir(log_dir):
        return []
    data_file = os.path.join(log_dir, "data_log.txt")
    pred_file = os.path.join(log_dir, "prediction_log.txt")
    sys_file = os.path.join(log_dir, "system_log.txt")
    if not os.path.exists(data_file):
        return []

    parsed_sessions, flat_session_map = [], []
    with open(data_file, "r") as f:
        curr_t, curr_d, last_t = [], [], None
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 2:
                try:
                    d, t = float(parts[0]), float(parts[1])
                except ValueError:
                    continue
                if last_t is not None and t < last_t - 1.0:
                    parsed_sessions.append({
                        "times": curr_t, "dists": curr_d, "logged_preds": [],
                        "bat_times": [], "bat_volts": [], "temp_times": [], "temp_vals": []
                    })
                    curr_t, curr_d = [], []
                curr_t.append(t)
                curr_d.append(d)
                flat_session_map.append((len(parsed_sessions), t))
                last_t = t
        if curr_t:
            parsed_sessions.append({
                "times": curr_t, "dists": curr_d, "logged_preds": [],
                "bat_times": [], "bat_volts": [], "temp_times": [], "temp_vals": []
            })

    if not parsed_sessions:
        return []

    if os.path.exists(pred_file):
        with open(pred_file, "r") as f:
            s_idx, last_pt = 0, None
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 5:
                    try:
                        pt = float(parts[0])
                        if last_pt is not None and pt < last_pt - 1.0:
                            s_idx = min(s_idx + 1, len(parsed_sessions) - 1)
                        parsed_sessions[s_idx]["logged_preds"].append({
                            "t": pt,
                            "ttl": min(max(0.0, float(parts[1])), MAX_TTL_CAP),
                            "coeffs": (float(parts[2]), float(parts[3]), float(parts[4])),
                            "roots": [float(r) for r in parts[5:]]
                        })
                        last_pt = pt
                    except ValueError:
                        pass

    if os.path.exists(sys_file):
        with open(sys_file, "r") as f:
            headers = v_idx = temp_idx = t_idx = last_st = None
            row_num = s_idx = 0
            for line in f:
                parts = line.strip().split()
                if not parts:
                    continue
                if "battery_voltage" in parts or "temp_c" in parts:
                    headers = parts
                    v_idx = headers.index("battery_voltage") if "battery_voltage" in headers else None
                    temp_idx = headers.index("temp_c") if "temp_c" in headers else None
                    t_idx = next((i for i, h in enumerate(headers) if h in ("time", "timestamp", "uptime", "t", "sec")), None)
                    continue
                if headers is not None:
                    if t_idx is not None and len(parts) > t_idx:
                        try:
                            t_val = float(parts[t_idx])
                            if last_st is not None and t_val < last_st - 1.0:
                                s_idx = min(s_idx + 1, len(parsed_sessions) - 1)
                            last_st = t_val
                        except ValueError:
                            t_val = float(row_num * 600)
                    elif row_num < len(flat_session_map):
                        s_idx, t_val = flat_session_map[row_num]
                    else:
                        s_idx, t_val = len(parsed_sessions) - 1, float(row_num * 600)

                    if v_idx is not None and len(parts) > v_idx:
                        try:
                            v = float(parts[v_idx])
                            if v > 0.1:
                                parsed_sessions[s_idx]["bat_times"].append(t_val)
                                parsed_sessions[s_idx]["bat_volts"].append(v)
                        except ValueError:
                            pass
                    if temp_idx is not None and len(parts) > temp_idx:
                        try:
                            tc = float(parts[temp_idx])
                            parsed_sessions[s_idx]["temp_times"].append(t_val)
                            parsed_sessions[s_idx]["temp_vals"].append(tc)
                        except ValueError:
                            pass
                    row_num += 1

    return parsed_sessions

CRITICAL_LEVEL = 30.0
MAX_DATAPOINTS = 10
ALARM_TIME_SEC = 3600.0
WARNING_TIME_SEC = 18000.0
BAT_WARN_LEVEL = 3.40

default_dir = os.path.dirname(os.path.abspath(__file__))
current_dir = default_dir
sessions = []

if len(sys.argv) > 1:
    arg_dir = os.path.abspath(sys.argv[1])
    sessions = parse_logs_from_dir(arg_dir)
    if sessions:
        current_dir = arg_dir

init_cfg = load_config_vars_from_dir(current_dir)
CRITICAL_LEVEL = float(init_cfg.get("critical_distance", CRITICAL_LEVEL))
MAX_DATAPOINTS = max(2, int(init_cfg.get("max_datapoints", MAX_DATAPOINTS)))
ALARM_TIME_SEC = float(init_cfg.get("alarm_before_time", ALARM_TIME_SEC))
WARNING_TIME_SEC = float(init_cfg.get("warning_before_time", WARNING_TIME_SEC))
BAT_WARN_LEVEL = float(init_cfg.get("battery_warning_voltage", BAT_WARN_LEVEL))

USB_VOLT_THRESHOLD = 4.35  # Всё, что выше 4.35 В — питание от USB, а не Li-Ion АКБ

def estimate_battery_life(t_arr, v_arr, warn_v=3.40):
    if not v_arr:
        return "Нет данных о напряжении (system_log.txt)", None, None

    # 1. Отфильтровываем замеры, сделанные при подключённом USB (> 4.35 В)
    bat_pairs = [(t, v) for t, v in zip(t_arr, v_arr) if 2.50 <= v <= USB_VOLT_THRESHOLD]
    if not bat_pairs:
        return f"Питание от USB ({v_arr[-1]:.2f} В) — нет автономных замеров АКБ", None, None

    f_t = [p[0] for p in bat_pairs]
    f_v = [p[1] for p in bat_pairs]
    v_curr = f_v[-1]

    if v_curr <= warn_v:
        return f"АКБ РАЗРЯЖЕНА ({v_curr:.3f} В <= {warn_v:.2f} В)!", 0.0, None

    v_table = [4.20, 4.05, 3.90, 3.75, 3.60, 3.45, 3.30, 3.00]
    soc_table = [100, 88, 72, 50, 28, 12, 5, 0]
    soc_curr = np.interp(v_curr, v_table[::-1], soc_table[::-1])
    soc_warn = np.interp(warn_v, v_table[::-1], soc_table[::-1])
    rem_soc = max(0.0, soc_curr - soc_warn)

    # Ищем последний реальный цикл разряда (игнорируем мелкий шум АЦП <= 0.03 В)
    start_idx = 0
    for i in range(1, len(f_v)):
        if f_v[i] - f_v[i - 1] > 0.03:
            start_idx = i

    t_sub = np.array(f_t[start_idx:], dtype=float)
    v_sub = np.array(f_v[start_idx:], dtype=float)

    dt_hours = (t_sub[-1] - t_sub[0]) / 3600.0 if len(t_sub) >= 2 else 0.0
    if dt_hours >= 0.5:
        slope_v_per_h, intercept_v = np.polyfit(t_sub / 3600.0, v_sub, 1)
        if slope_v_per_h < -1e-6:
            dv_mv_per_h = -slope_v_per_h * 1000.0
            nonlin = 1.35 if v_curr > 3.95 else 1.0
            hours_left = ((v_curr - warn_v) / (-slope_v_per_h)) * nonlin
            return (
                f"АКБ: {v_curr:.3f} В (~{soc_curr:.0f}%) | Спад: {dv_mv_per_h:.2f} мВ/ч | "
                f"Прогноз до {warn_v:.2f} В: ~{hours_left/24:.1f} сут ({hours_left:.0f} ч)"
            ), slope_v_per_h, (t_sub[0], t_sub[-1], intercept_v)

    hours = (2500.0 * (rem_soc / 100.0)) / 1.85
    return (
        f"АКБ: {v_curr:.3f} В (~{soc_curr:.0f}%) | Спад: мало данных | "
        f"Прогноз: ~{hours/24:.1f} сут ({hours:.0f} ч)"
    ), None, None

def build_preds_for_session(sess, crit_level, win_size, use_smart=True):
    fit_func = smart_polyfit if use_smart else polyfit2
    t_arr, y_arr = sess["times"], sess["dists"]
    res = []
    for i in range(len(t_arr)):
        s_idx = max(0, i - (win_size - 1))
        t_win, y_win = t_arr[s_idx:i + 1], y_arr[s_idx:i + 1]
        t0 = t_win[-1]
        coeffs = fit_func([t - t0 for t in t_win], y_win)
        roots = list(solve_poly2(coeffs, crit_level))
        f_roots = [r for r in roots if r > 0]
        ttl = 0.0 if coeffs[2] <= crit_level else (min(min(f_roots), MAX_TTL_CAP) if f_roots else 0.0)
        res.append({"t": t0, "ttl": ttl, "coeffs": coeffs, "roots": roots})
    return res

curr_sess_idx = max(0, len(sessions) - 1)
current_mode = "Smart (полином/прямая)"
ttl_scale_mode = "Линейная (до 24ч)"
active_preds = build_preds_for_session(sessions[curr_sess_idx], CRITICAL_LEVEL, MAX_DATAPOINTS, True) if sessions else []

fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(15.5, 10.6), sharex=True, gridspec_kw={'height_ratios': [2.6, 1.2, 1.2]})
plt.subplots_adjust(bottom=0.22, top=0.94, left=0.07, right=0.93, hspace=0.16)

data_line, = ax1.plot([], [], 'o-', color='#1f77b4', markersize=3.5, linewidth=1.1, label='Замеры до воды (см)')
window_pts, = ax1.plot([], [], 'o', color='#ffbb00', markersize=6, label=f'Окно аппроксимации ({MAX_DATAPOINTS} точек)')
poly_line, = ax1.plot([], [], '--', color='#ff7f0e', linewidth=2, label='Аппроксимация прогноза')
curr_point, = ax1.plot([], [], 'ro', markersize=8, label='Текущий шаг')
roots_plot, = ax1.plot([], [], 'rx', markersize=10, markeredgewidth=2.5, label='Корни пересечения')
crit_line = ax1.axhline(CRITICAL_LEVEL, color='red', linestyle=':', linewidth=1.5, label=f'Крит. уровень ({CRITICAL_LEVEL:.1f} см)')

ax1.set_ylabel('До воды (см)')
title_obj = ax1.set_title(f'Полевые данные датчика | Папка: {current_dir}' if sessions else 'Полевые данные датчика | Данные не загружены')
ax1.grid(True, linestyle='--', alpha=0.5)
ax1.legend(loc='upper right', fontsize=8.5)

ttl_line, = ax2.plot([], [], 's-', color='#2ca02c', markersize=3.5, linewidth=1.1, label='Расчётный TTL')
ttl_marker, = ax2.plot([], [], 'ro', markersize=8)
warn_ttl_line = ax2.axhline(WARNING_TIME_SEC, color='orange', linestyle='--', linewidth=1, alpha=0.8, label=f'Внимание ({WARNING_TIME_SEC/3600:.1f} ч)')
alarm_ttl_line = ax2.axhline(ALARM_TIME_SEC, color='red', linestyle='--', linewidth=1, alpha=0.8, label=f'Тревога ({ALARM_TIME_SEC/3600:.1f} ч)')
ax2.set_ylabel('TTL')
ax2.grid(True, linestyle='--', alpha=0.5, which='both')
ax2.legend(loc='upper right', fontsize=8.5)

bat_line, = ax3.plot([], [], '^-', color='#9467bd', markersize=4, linewidth=1.2, label='АКБ (В)')
bat_trend_line, = ax3.plot([], [], '--', color='#8c564b', alpha=0.7, label='Тренд АКБ')
bat_marker, = ax3.plot([], [], 'ro', markersize=7, zorder=5)
l_warn = ax3.axhline(BAT_WARN_LEVEL, color='red', linestyle=':', linewidth=1.5, label=f'Порог АКБ ({BAT_WARN_LEVEL:.2f} В)')
ax3.set_ylabel('АКБ (В)', color='#9467bd')
ax3.tick_params(axis='y', labelcolor='#9467bd')
ax3.grid(True, linestyle='--', alpha=0.5)

ax3_temp = ax3.twinx()
temp_line, = ax3_temp.plot([], [], 'o-', color='#ff5722', markersize=3.5, linewidth=1.2, alpha=0.85, label='Температура (°C)')
temp_marker, = ax3_temp.plot([], [], 'o', color='#d62728', markersize=7, zorder=5)
ax3_temp.set_ylabel('Температура (°C)', color='#ff5722')
ax3_temp.tick_params(axis='y', labelcolor='#ff5722')

def refresh_ax3_legend():
    lines_ax3 = [bat_line, bat_trend_line, l_warn, temp_line]
    ax3.legend(lines_ax3, [l.get_label() for l in lines_ax3], loc='upper right', fontsize=8.5)

refresh_ax3_legend()
ax3.set_xlabel('Время работы в текущей сессии (секунды)')

bat_info_box = ax3.text(0.015, 0.08, '', transform=ax3.transAxes, fontsize=9.2, bbox=dict(boxstyle='round', facecolor='#eef2ff', alpha=0.9))
info_text = ax1.text(0.015, 0.04, '', transform=ax1.transAxes, fontsize=9.5, bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.85))
status_text = ax1.text(0.015, 0.88, '', transform=ax1.transAxes, fontsize=11, fontweight='bold', bbox=dict(boxstyle='round', facecolor='lightgreen', alpha=0.9))

ax_slider = plt.axes([0.14, 0.125, 0.79, 0.024])
slider = Slider(ax_slider, 'Шаг', 0, max(1, len(active_preds) - 1), valinit=0, valstep=1)

sess_labels = [f"Сессия {i+1} ({len(s['times'])} т.)" for i, s in enumerate(sessions)] if sessions else ["Нет данных"]
ax_sess_radio = plt.axes([0.07, 0.01, 0.14, 0.095])
sess_radio = RadioButtons(ax_sess_radio, sess_labels, active=curr_sess_idx)

ax_radio = plt.axes([0.22, 0.01, 0.19, 0.095])
radio = RadioButtons(ax_radio, ('Smart (полином/прямая)', 'Восстановленный (полином)', 'Из лога'))

ax_textbox = plt.axes([0.485, 0.072, 0.055, 0.030])
textbox = TextBox(ax_textbox, 'Крит. ур.: ', initial=str(CRITICAL_LEVEL))

ax_port_box = plt.axes([0.595, 0.072, 0.115, 0.030])
port_box = TextBox(ax_port_box, 'Порт: ', initial='auto')

ax_btn_dir = plt.axes([0.422, 0.038, 0.138, 0.028])
btn_dir = Button(ax_btn_dir, 'Открыть папку...')

ax_btn_usb = plt.axes([0.568, 0.038, 0.142, 0.028])
btn_usb = Button(ax_btn_usb, 'Скачать с USB...', color='#e3f2fd', hovercolor='#bbdefb')

ax_btn_cfg = plt.axes([0.422, 0.006, 0.138, 0.027])
btn_cfg = Button(ax_btn_cfg, 'Config.py...', color='#fef9c3', hovercolor='#fef08a')

ax_btn_clear = plt.axes([0.568, 0.006, 0.142, 0.027])
btn_clear = Button(ax_btn_clear, 'Очистить USB', color='#ffebee', hovercolor='#ffcdd2')

ax_scale_radio = plt.axes([0.722, 0.01, 0.208, 0.095])
scale_radio = RadioButtons(ax_scale_radio, ('Линейная (до 24ч)', 'Логарифмическая', 'Крупный план (до 6ч)'))

def format_ttl_human(sec):
    if sec <= 0:
        return "0"
    if sec < 3600:
        return f"{sec/60:.0f}м"
    if sec < 86400:
        return f"{sec/3600:.1f}ч"
    return f"{sec/86400:.1f}д"

def get_status(p):
    if p["coeffs"][2] <= CRITICAL_LEVEL:
        return "ТРЕВОГА: КРИТ. УРОВЕНЬ!", "#ff4d4d"
    f_roots = [r for r in p["roots"] if r > 0]
    if f_roots:
        min_ttl = min(f_roots)
        if min_ttl <= ALARM_TIME_SEC:
            return f"ТРЕВОГА (<= {ALARM_TIME_SEC/3600:.1f} ч): {min_ttl/60:.1f} мин", "#ff4d4d"
        if min_ttl <= WARNING_TIME_SEC:
            return f"ВНИМАНИЕ (<= {WARNING_TIME_SEC/3600:.1f} ч): {min_ttl/3600:.2f} ч", "#ffae42"
    return "НОРМА (угрозы нет)", "#90ee90"

def apply_config_to_visualizer(cfg_ns, reload_plots=True):
    global CRITICAL_LEVEL, MAX_DATAPOINTS, ALARM_TIME_SEC, WARNING_TIME_SEC, BAT_WARN_LEVEL
    if not cfg_ns:
        return
    if "critical_distance" in cfg_ns:
        CRITICAL_LEVEL = float(cfg_ns["critical_distance"])
        crit_line.set_ydata([CRITICAL_LEVEL, CRITICAL_LEVEL])
        crit_line.set_label(f'Крит. уровень ({CRITICAL_LEVEL:.1f} см)')
        if textbox.text != str(CRITICAL_LEVEL):
            textbox.set_val(str(CRITICAL_LEVEL))
    if "max_datapoints" in cfg_ns:
        MAX_DATAPOINTS = max(2, int(cfg_ns["max_datapoints"]))
        window_pts.set_label(f'Окно аппроксимации ({MAX_DATAPOINTS} точек)')
    if "alarm_before_time" in cfg_ns:
        ALARM_TIME_SEC = float(cfg_ns["alarm_before_time"])
        alarm_ttl_line.set_ydata([ALARM_TIME_SEC, ALARM_TIME_SEC])
        alarm_ttl_line.set_label(f'Тревога ({ALARM_TIME_SEC/3600:.1f} ч)')
    if "warning_before_time" in cfg_ns:
        WARNING_TIME_SEC = float(cfg_ns["warning_before_time"])
        warn_ttl_line.set_ydata([WARNING_TIME_SEC, WARNING_TIME_SEC])
        warn_ttl_line.set_label(f'Внимание ({WARNING_TIME_SEC/3600:.1f} ч)')
    if "battery_warning_voltage" in cfg_ns:
        BAT_WARN_LEVEL = float(cfg_ns["battery_warning_voltage"])
        l_warn.set_ydata([BAT_WARN_LEVEL, BAT_WARN_LEVEL])
        l_warn.set_label(f'Порог АКБ ({BAT_WARN_LEVEL:.2f} В)')

    ax1.legend(loc='upper right', fontsize=8.5)
    ax2.legend(loc='upper right', fontsize=8.5)
    refresh_ax3_legend()
    if reload_plots:
        load_session_into_plots()

def apply_ttl_scale():
    ts = [p["t"] for p in active_preds]
    raw_ttls = [p["ttl"] for p in active_preds]
    if ttl_scale_mode == "Логарифмическая":
        ax2.set_yscale('symlog', linthresh=600)
        ttl_line.set_data(ts, raw_ttls)
        ticks = [0, 600, 3600, 18000, 86400, 604800, 2592000]
        ax2.yaxis.set_major_locator(FixedLocator(ticks))
        ax2.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: format_ttl_human(x)))
        ax2.set_ylim(-50, MAX_TTL_CAP * 1.3)
    elif ttl_scale_mode == "Крупный план (до 6ч)":
        ax2.set_yscale('linear')
        top_lim = max(21600.0, WARNING_TIME_SEC * 1.15)
        ttl_line.set_data(ts, [min(v, top_lim) for v in raw_ttls])
        step = max(3600, int(top_lim // 6))
        ax2.yaxis.set_major_locator(FixedLocator(list(range(0, int(top_lim) + 1, step))))
        ax2.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: format_ttl_human(x)))
        ax2.set_ylim(-500, top_lim * 1.04)
    else:
        ax2.set_yscale('linear')
        ttl_line.set_data(ts, [min(v, 86400.0) for v in raw_ttls])
        ax2.yaxis.set_major_locator(FixedLocator([0, 3600, 18000, 43200, 64800, 86400]))
        ax2.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: format_ttl_human(x)))
        ax2.set_ylim(-2000, 90000)

def get_clipped_ttl_val(val):
    if ttl_scale_mode == "Логарифмическая":
        return val
    if ttl_scale_mode == "Крупный план (до 6ч)":
        return min(val, max(21600.0, WARNING_TIME_SEC * 1.15))
    return min(val, 86400.0)

def rebuild_session_radio():
    global sess_labels, sess_radio, ax_sess_radio
    ax_sess_radio.remove()
    sess_labels = [f"Сессия {i+1} ({len(s['times'])} т.)" for i, s in enumerate(sessions)] if sessions else ["Нет данных"]
    ax_sess_radio = plt.axes([0.07, 0.01, 0.14, 0.095])
    sess_radio = RadioButtons(ax_sess_radio, sess_labels, active=curr_sess_idx)
    sess_radio.on_clicked(on_sess_change)

def clear_all_plots():
    for line in (data_line, window_pts, poly_line, curr_point, roots_plot, ttl_line, ttl_marker, bat_line, bat_trend_line, bat_marker, temp_line, temp_marker):
        line.set_data([], [])
    ax1.set_xlim(0, 3600)
    ax1.set_ylim(0, 100)
    ax3.set_ylim(3.0, 4.3)
    ax3_temp.set_ylim(0, 45)
    apply_ttl_scale()
    status_text.set_text("Статус: Ожидание данных")
    status_text.get_bbox_patch().set_facecolor("#e0e0e0")
    info_text.set_text("Нажмите «Открыть папку...» или «Скачать с USB...» для загрузки логов.")
    bat_info_box.set_text("Нет загруженных данных")
    fig.canvas.draw_idle()

def load_session_into_plots():
    global active_preds
    if not sessions:
        active_preds = []
        clear_all_plots()
        return

    sess = sessions[curr_sess_idx]
    t_arr, d_arr = sess["times"], sess["dists"]

    # Включаем автомасштабирование обратно (после ручных set_xlim/set_ylim)
    for ax in (ax1, ax2, ax3, ax3_temp):
        ax.set_autoscalex_on(True)
        ax.set_autoscaley_on(True)

    data_line.set_data(t_arr, d_arr)
    ax1.relim()
    ax1.autoscale_view()

    # Защита на случай сессии из 1 точки, чтобы ось X не схлопывалась
    if len(t_arr) == 1:
        ax1.set_xlim(max(0.0, t_arr[0] - 600.0), t_arr[0] + 600.0)
    elif len(t_arr) >= 2:
        span = max(60.0, t_arr[-1] - t_arr[0])
        ax1.set_xlim(t_arr[0] - span * 0.03, t_arr[-1] + span * 0.03)

    if current_mode == "Smart (полином/прямая)":
        active_preds = build_preds_for_session(sess, CRITICAL_LEVEL, MAX_DATAPOINTS, True)
    elif current_mode == "Восстановленный (полином)":
        active_preds = build_preds_for_session(sess, CRITICAL_LEVEL, MAX_DATAPOINTS, False)
    else:
        active_preds = sess["logged_preds"]

    b_t, b_v = sess["bat_times"], sess["bat_volts"]
    if b_v:
        # На графике АКБ показываем чистую кривую батареи без выброса 5 В от USB
        clean_bat = [(t, v) for t, v in zip(b_t, b_v) if 2.50 <= v <= USB_VOLT_THRESHOLD]
        if clean_bat:
            cb_t = [p[0] for p in clean_bat]
            cb_v = [p[1] for p in clean_bat]
            bat_line.set_data(cb_t, cb_v)
        else:
            bat_line.set_data(b_t, b_v)

        bat_summary, slope, trend_meta = estimate_battery_life(b_t, b_v, BAT_WARN_LEVEL)
        if slope is not None and trend_meta is not None:
            t_start_b, t_end_b, intercept_v = trend_meta
            t_tr = np.array([t_start_b, t_end_b])
            v_tr = intercept_v + slope * (t_tr / 3600.0)
            bat_trend_line.set_data(t_tr, v_tr)
            bat_trend_line.set_zorder(4)
            bat_trend_line.set_linewidth(1.8)
        else:
            bat_trend_line.set_data([], [])
    else:
        bat_line.set_data([], [])
        bat_trend_line.set_data([], [])
        bat_summary = "Нет данных о напряжении в этой сессии"

    t_t, t_v = sess["temp_times"], sess["temp_vals"]
    if t_v:
        temp_line.set_data(t_t, t_v)
        temp_summary = f" | T: {t_v[-1]:.1f}°C (мин {min(t_v):.1f} / макс {max(t_v):.1f}°C)"
    else:
        temp_line.set_data([], [])
        temp_summary = ""

    ax3.relim()
    ax3.autoscale_view()
    ax3_temp.relim()
    ax3_temp.autoscale_view()
    bat_info_box.set_text(bat_summary + temp_summary)

    max_idx = max(0, len(active_preds) - 1)
    slider.valmax = max(1, max_idx)
    slider.ax.set_xlim(0, max(1, max_idx))
    slider.set_val(0)
    apply_ttl_scale()
    update(0)

def update(val):
    if not sessions or not active_preds:
        if sessions:
            info_text.set_text(f"Сессия {curr_sess_idx + 1}: нет записей прогноза для выбранного режима")
            fig.canvas.draw_idle()
        return

    sess = sessions[curr_sess_idx]
    idx = min(int(slider.val), len(active_preds) - 1)
    p = active_preds[idx]
    t0, (a, b, c) = p["t"], p["coeffs"]

    win_idx = [i for i, t in enumerate(sess["times"]) if t <= t0][-MAX_DATAPOINTS:]
    if win_idx:
        wt = [sess["times"][i] for i in win_idx]
        window_pts.set_data(wt, [sess["dists"][i] for i in win_idx])
        t_start = wt[0]
    else:
        window_pts.set_data([], [])
        t_start = t0 - 3000

    f_roots = [r for r in p["roots"] if r > 0]
    horizon = min(max(f_roots) * 1.1, 25000) if f_roots else 3600
    dt_grid = np.linspace(t_start - t0, horizon, 250)
    poly_line.set_data(t0 + dt_grid, a * (dt_grid ** 2) + b * dt_grid + c)
    curr_point.set_data([t0], [c])

    if p["roots"]:
        rx = [t0 + r for r in p["roots"] if -10000 <= r <= 30000]
        roots_plot.set_data(rx, [CRITICAL_LEVEL] * len(rx))
    else:
        roots_plot.set_data([], [])

    ttl_marker.set_data([t0], [get_clipped_ttl_val(p["ttl"])])

    if sess["bat_times"]:
        b_i = min(range(len(sess["bat_times"])), key=lambda i: abs(sess["bat_times"][i] - t0))
        bat_marker.set_data([sess["bat_times"][b_i]], [sess["bat_volts"][b_i]])
    else:
        bat_marker.set_data([], [])

    t_str = ""
    if sess["temp_times"]:
        t_i = min(range(len(sess["temp_times"])), key=lambda i: abs(sess["temp_times"][i] - t0))
        temp_marker.set_data([sess["temp_times"][t_i]], [sess["temp_vals"][t_i]])
        t_str = f" | T: {sess['temp_vals'][t_i]:.1f}°C"
    else:
        temp_marker.set_data([], [])

    st_lbl, st_col = get_status(p)
    status_text.set_text(f"[Сессия {curr_sess_idx + 1}/{len(sessions)}] Статус: {st_lbl}")
    status_text.get_bbox_patch().set_facecolor(st_col)

    m_type = "ПРЯМАЯ (a=0)" if abs(a) < 1e-12 else "ПАРАБОЛА (a!=0)"
    r_str = ", ".join([f"{r:.0f} с ({format_ttl_human(abs(r))})" for r in p["roots"]]) if p["roots"] else "нет"
    ttl_s = f"{p['ttl']:.0f} с ({format_ttl_human(p['ttl'])})" if p['ttl'] > 0 else "0 (нет пересечения)"
    info_text.set_text(
        f"Режим: {current_mode} -> [{m_type}] | Время: {t0:.0f} с ({t0/3600:.2f} ч) | Уровень: {c:.2f} см{t_str}\n"
        f"Коэфф: a={a:.2e}, b={b:.2e}, c={c:.2f} | Окно: {MAX_DATAPOINTS} т.\n"
        f"TTL: {ttl_s} | Корни (dt): {r_str}"
    )
    fig.canvas.draw_idle()

def on_sess_change(label):
    global curr_sess_idx
    if sessions and label in sess_labels:
        curr_sess_idx = sess_labels.index(label)
        load_session_into_plots()

def on_mode_change(label):
    global current_mode
    current_mode = label
    load_session_into_plots()

def on_scale_change(label):
    global ttl_scale_mode
    ttl_scale_mode = label
    apply_ttl_scale()
    update(slider.val)

def on_crit_submit(text):
    try:
        apply_config_to_visualizer({"critical_distance": float(text.replace(',', '.'))})
    except ValueError:
        pass

def on_open_dir(event):
    global current_dir, sessions, curr_sess_idx
    chosen = ask_log_directory(current_dir)
    if not chosen:
        return
    new_sessions = parse_logs_from_dir(chosen)
    if not new_sessions:
        show_msg("Ошибка", f"В папке {chosen} не найден корректный файл data_log.txt!", is_error=True)
        return
    current_dir, sessions, curr_sess_idx = chosen, new_sessions, len(new_sessions) - 1
    title_obj.set_text(f'Полевые данные датчика | Папка: {current_dir}')
    rebuild_session_radio()
    dir_cfg = load_config_vars_from_dir(current_dir)
    apply_config_to_visualizer(dir_cfg, True) if dir_cfg else load_session_into_plots()

def on_usb_download(event):
    global current_dir, sessions, curr_sess_idx
    base_dir = ask_log_directory(current_dir, "Выберите папку, куда сохранить логи с датчика (USB)")
    if not base_dir:
        return
    save_dir = os.path.join(base_dir, datetime.now().strftime("logs_%Y-%m-%d_%H-%M-%S"))
    os.makedirs(save_dir, exist_ok=True)
    port_val = port_box.text
    title_obj.set_text(f"Подключение к ESP32 ({port_val.strip() or 'auto'}) и загрузка логов...")
    fig.canvas.draw_idle()
    plt.pause(0.05)

    downloaded, errs = download_logs_via_usb(save_dir, port_val)
    if "data_log.txt" not in downloaded:
        title_obj.set_text(f'Полевые данные датчика | Папка: {current_dir}' if sessions else 'Полевые данные датчика | Данные не загружены')
        fig.canvas.draw_idle()
        show_msg("Ошибка загрузки по USB", "Не удалось скачать data_log.txt:\n" + "\n".join(errs), is_error=True)
        return

    new_sessions = parse_logs_from_dir(save_dir)
    if new_sessions:
        current_dir, sessions, curr_sess_idx = save_dir, new_sessions, len(new_sessions) - 1
        title_obj.set_text(f'Полевые данные датчика | Папка: {current_dir}')
        rebuild_session_radio()
        dir_cfg = load_config_vars_from_dir(save_dir)
        apply_config_to_visualizer(dir_cfg, True) if dir_cfg else load_session_into_plots()
        show_msg("Загрузка завершена", f"Загружены: {', '.join(downloaded)}\nСохранено в: {save_dir}")

def on_usb_clear(event):
    port_val = port_box.text
    if not ask_confirm("Подтверждение очистки", f"Удалить логи с ESP32 (порт: {port_val.strip() or 'auto'})?\n{', '.join(LOG_FILENAMES)}"):
        return
    title_obj.set_text(f"Очистка файлов логов на ESP32 ({port_val.strip() or 'auto'})...")
    fig.canvas.draw_idle()
    plt.pause(0.05)

    deleted, not_found, errs = clear_logs_via_usb(port_val)
    title_obj.set_text(f'Полевые данные датчика | Папка: {current_dir}' if sessions else 'Полевые данные датчика | Данные не загружены')
    fig.canvas.draw_idle()

    if errs:
        show_msg("Ошибка очистки", "\n".join(errs), is_error=True)
    else:
        rep = ([f"Удалено: {', '.join(deleted)}"] if deleted else []) + ([f"Отсутствовали: {', '.join(not_found)}"] if not_found else [])
        show_msg("Очистка завершена", "\n".join(rep))

def on_open_config(event):
    open_config_editor_window(port_box.text, current_dir, lambda ns: apply_config_to_visualizer(ns, True))

slider.on_changed(update)
sess_radio.on_clicked(on_sess_change)
radio.on_clicked(on_mode_change)
scale_radio.on_clicked(on_scale_change)
textbox.on_submit(on_crit_submit)
btn_dir.on_clicked(on_open_dir)
btn_usb.on_clicked(on_usb_download)
btn_clear.on_clicked(on_usb_clear)
btn_cfg.on_clicked(on_open_config)

load_session_into_plots()
plt.show()
