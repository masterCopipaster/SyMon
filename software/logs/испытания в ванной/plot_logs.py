import os
import math
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, TextBox, RadioButtons

# --- 1. Математика: обычный полином и адаптивный smart_polyfit ---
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
        x = float(x)
        y = float(y)
        x2 = x * x
        sx += x
        sx2 += x2
        sx3 += x2 * x
        sx4 += x2 * x2
        sy += y
        sxy += x * y
        sx2y += x2 * y

    m = [
        [sx4, sx3, sx2, sx2y],
        [sx3, sx2, sx,  sxy],
        [sx2, sx,  float(n), sy]
    ]
    for i in range(3):
        max_row = i
        for k in range(i + 1, 3):
            if abs(m[k][i]) > abs(m[max_row][i]):
                max_row = k
        m[i], m[max_row] = m[max_row], m[i]
        if abs(m[i][i]) < 1e-12:
            denom = n * sx2 - sx * sx
            if abs(denom) < 1e-12:
                return 0.0, 0.0, sy / n
            b = (n * sxy - sx * sy) / denom
            c = (sy - b * sx) / n
            return 0.0, b, c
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
        x = float(x)
        y = float(y)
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
        x = float(x)
        y = float(y)
        x2 = x * x
        sx3 += x2 * x
        sx4 += x2 * x2
        sx2y += x2 * y

    m = [
        [sx4, sx3, sx2, sx2y],
        [sx3, sx2, sx,  sxy],
        [sx2, sx,  float(n), sy]
    ]

    for i in range(3):
        max_row = i
        for k in range(i + 1, 3):
            if abs(m[k][i]) > abs(m[max_row][i]):
                max_row = k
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

    # Защита от фантомного загиба вниз на ровной или уходящей воде
    if b2 >= 0.0 and a2 < 0.0:
        return 0.0, b1, c1

    # Проверка, превышает ли кривизна уровень шума датчика
    span_x = max(abs(float(x)) for x in x_list)
    if abs(a2) * (span_x * span_x) < noise_floor:
        return 0.0, b1, c1

    # Сравнение ошибки параболы и прямой
    sse1 = 0.0
    sse2 = 0.0
    for x, y in zip(x_list, y_list):
        x = float(x)
        y = float(y)
        err1 = y - (b1 * x + c1)
        err2 = y - ((a2 * x + b2) * x + c2)
        sse1 += err1 * err1
        sse2 += err2 * err2

    if sse1 < 1e-9 or (sse1 - sse2) / sse1 < min_improve:
        return 0.0, b1, c1

    return a2, b2, c2

def solve_poly2(coeffs, target_y):
    a, b, c = coeffs
    c0 = c - float(target_y)
    if abs(a) < 1e-12:
        if abs(b) < 1e-12:
            return ()
        return (-c0 / b,)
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

# --- 2. Загрузка логов ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_LOG_FILE = os.path.join(BASE_DIR, "data_log.txt")
PRED_LOG_FILE = os.path.join(BASE_DIR, "prediction_log.txt")
SYS_LOG_FILE = os.path.join(BASE_DIR, "system_log.txt")

times_data = []
dists_data = []
with open(DATA_LOG_FILE, "r") as f:
    for line in f:
        parts = line.strip().split()
        if len(parts) >= 2:
            dists_data.append(float(parts[0]))
            times_data.append(float(parts[1]))

logged_preds = []
if os.path.exists(PRED_LOG_FILE):
    with open(PRED_LOG_FILE, "r") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 5:
                logged_preds.append({
                    "t": float(parts[0]),
                    "ttl": float(parts[1]),
                    "coeffs": (float(parts[2]), float(parts[3]), float(parts[4])),
                    "roots": [float(r) for r in parts[5:]]
                })

bat_times = []
bat_volts = []
if os.path.exists(SYS_LOG_FILE):
    with open(SYS_LOG_FILE, "r") as f:
        headers = None
        v_idx = t_idx = None
        row_num = 0
        for line in f:
            parts = line.strip().split()
            if not parts:
                continue
            if "battery_voltage" in parts:
                headers = parts
                v_idx = headers.index("battery_voltage")
                t_idx = next((i for i, h in enumerate(headers) if h in ("time", "timestamp", "uptime", "t", "sec")), None)
                continue
            if v_idx is not None and len(parts) > v_idx:
                try:
                    v = float(parts[v_idx])
                    if v <= 0.1:
                        row_num += 1
                        continue
                    if t_idx is not None and len(parts) > t_idx:
                        t_val = float(parts[t_idx])
                    elif row_num < len(times_data):
                        t_val = times_data[row_num]
                    else:
                        t_val = float(row_num * 600)
                    bat_times.append(t_val)
                    bat_volts.append(v)
                except ValueError:
                    pass
                row_num += 1

# --- 3. Оценка батареи ---
BAT_WARN_LEVEL = 3.30

def estimate_battery_life(t_arr, v_arr, warn_v=3.30):
    if not v_arr:
        return "Нет данных о напряжении (файл system_log.txt пуст или не найден)", None

    v_curr = v_arr[-1]
    if v_curr <= warn_v:
        return f"РАЗРЯЖЕНА ({v_curr:.3f} В <= {warn_v:.2f} В) — требуется замена!", 0.0

    v_table = [4.20, 4.05, 3.90, 3.75, 3.60, 3.45, 3.30, 3.00]
    soc_table = [100, 88, 72, 50, 28, 12, 5, 0]
    soc_curr = np.interp(v_curr, v_table[::-1], soc_table[::-1])
    soc_warn = np.interp(warn_v, v_table[::-1], soc_table[::-1])
    rem_soc = max(0.0, soc_curr - soc_warn)

    start_idx = 0
    for i in range(1, len(v_arr)):
        if v_arr[i] - v_arr[i - 1] > 0.015:
            start_idx = i

    t_sub = np.array(t_arr[start_idx:])
    v_sub = np.array(v_arr[start_idx:])

    dt_hours = (t_sub[-1] - t_sub[0]) / 3600.0 if len(t_sub) >= 2 else 0.0
    if dt_hours >= 1.0:
        slope_v_per_h = np.polyfit(t_sub / 3600.0, v_sub, 1)[0]
        if slope_v_per_h < -1e-5:
            dv_mv_per_h = -slope_v_per_h * 1000.0
            nonlin_factor = 1.35 if v_curr > 3.95 else 1.0
            hours_left = ((v_curr - warn_v) / (-slope_v_per_h)) * nonlin_factor
            days_left = hours_left / 24.0
            return (
                f"Текущее: {v_curr:.3f} В (~{soc_curr:.0f}%) | Спад: {dv_mv_per_h:.2f} мВ/ч | "
                f"Прогноз до {warn_v:.2f} В: ~{days_left:.1f} сут ({hours_left:.0f} ч)"
            ), slope_v_per_h

    est_current_ma = 1.85
    rem_mah = 2500.0 * (rem_soc / 100.0)
    hours_left = rem_mah / est_current_ma
    return (
        f"Текущее: {v_curr:.3f} В (~{soc_curr:.0f}%) | Мало данных для тренда спада | "
        f"Оценка по ёмкости 2500 мАч: ~{hours_left/24.0:.1f} сут ({hours_left:.0f} ч)"
    ), None

# --- 4. Генерация прогнозов (обычный полином и Smart-режим) ---
def build_preds(crit_level, use_smart=True):
    fit_func = smart_polyfit if use_smart else polyfit2
    reconstructed = []
    for i in range(len(times_data)):
        start_idx = max(0, i - 9)
        t_win = times_data[start_idx:i + 1]
        y_win = dists_data[start_idx:i + 1]
        t0 = t_win[-1]
        dt_win = [t - t0 for t in t_win]
        coeffs = fit_func(dt_win, y_win)
        roots = list(solve_poly2(coeffs, crit_level))

        future_roots = [r for r in roots if r > 0]
        if coeffs[2] <= crit_level:
            ttl = 0.0
        elif future_roots:
            ttl = min(future_roots)
        else:
            ttl = 0.0

        reconstructed.append({
            "t": t0,
            "ttl": ttl,
            "coeffs": coeffs,
            "roots": roots
        })
    return reconstructed

# --- 5. Интерфейс (3 графика) ---
CRITICAL_LEVEL = 30.0
current_mode = "Smart (полином/прямая)"
active_preds = build_preds(CRITICAL_LEVEL, use_smart=True)

fig, (ax1, ax2, ax3) = plt.subplots(
    3, 1, figsize=(13, 10.2), sharex=True,
    gridspec_kw={'height_ratios': [2.8, 1.1, 1.1]}
)
plt.subplots_adjust(bottom=0.19, top=0.95, left=0.08, right=0.97, hspace=0.16)

# График 1
ax1.plot(times_data, dists_data, 'o-', color='#1f77b4', markersize=3.5, linewidth=1.1, label='Замеры до воды (см)')
window_pts, = ax1.plot([], [], 'o', color='#ffbb00', markersize=6, label='Окно аппроксимации (10 точек)')
poly_line, = ax1.plot([], [], '--', color='#ff7f0e', linewidth=2, label='Аппроксимация прогноза')
curr_point, = ax1.plot([], [], 'ro', markersize=8, label='Текущий шаг')
roots_plot, = ax1.plot([], [], 'rx', markersize=10, markeredgewidth=2.5, label='Корни пересечения')
crit_line = ax1.axhline(CRITICAL_LEVEL, color='red', linestyle=':', linewidth=1.5, label=f'Крит. уровень ({CRITICAL_LEVEL:.1f} см)')

ax1.set_ylabel('До воды (см)')
ax1.set_title('Полевые данные датчика: сравнение Smart-алгоритма, полинома и состояния АКБ')
ax1.grid(True, linestyle='--', alpha=0.5)
ax1.legend(loc='upper right', fontsize=8.5)

# График 2
ttl_line, = ax2.plot([], [], 's-', color='#2ca02c', markersize=3.5, linewidth=1.1, label='Расчётный TTL (с)')
ttl_marker, = ax2.plot([], [], 'ro', markersize=8)
ax2.axhline(18000, color='orange', linestyle='--', linewidth=1, alpha=0.8, label='Внимание (5 ч)')
ax2.axhline(3600, color='red', linestyle='--', linewidth=1, alpha=0.8, label='Тревога (1 ч)')
ax2.set_ylabel('TTL (сек)')
ax2.grid(True, linestyle='--', alpha=0.5)
ax2.legend(loc='upper right', fontsize=8.5)

# График 3
bat_marker, = ax3.plot([], [], 'ro', markersize=7)
if bat_volts:
    ax3.plot(bat_times, bat_volts, '^-', color='#9467bd', markersize=4, linewidth=1.2, label='Напряжение АКБ (В)')
    bat_summary, slope = estimate_battery_life(bat_times, bat_volts, BAT_WARN_LEVEL)
    if slope is not None and len(bat_times) >= 2:
        t_trend = np.array([bat_times[0], bat_times[-1]])
        v_trend = bat_volts[-1] + slope * ((t_trend - bat_times[-1]) / 3600.0)
        ax3.plot(t_trend, v_trend, '--', color='#8c564b', alpha=0.7, label='Тренд разряда')
else:
    bat_summary = "Нет данных о напряжении (проверьте наличие файла system_log.txt)"

ax3.axhline(BAT_WARN_LEVEL, color='red', linestyle=':', linewidth=1.5, label=f'Порог батареи ({BAT_WARN_LEVEL:.2f} В)')
ax3.set_xlabel('Время работы устройства (секунды)')
ax3.set_ylabel('АКБ (В)')
ax3.grid(True, linestyle='--', alpha=0.5)
ax3.legend(loc='upper right', fontsize=8.5)

ax3.text(0.015, 0.08, bat_summary, transform=ax3.transAxes, fontsize=9.5,
         bbox=dict(boxstyle='round', facecolor='#eef2ff', alpha=0.9))

info_text = ax1.text(0.015, 0.04, '', transform=ax1.transAxes, fontsize=9.5,
                     bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.85))
status_text = ax1.text(0.015, 0.88, '', transform=ax1.transAxes, fontsize=11, fontweight='bold',
                       bbox=dict(boxstyle='round', facecolor='lightgreen', alpha=0.9))

ax_slider = plt.axes([0.15, 0.105, 0.78, 0.025])
slider = Slider(ax_slider, 'Шаг', 0, max(0, len(active_preds) - 1), valinit=0, valstep=1)

ax_radio = plt.axes([0.08, 0.01, 0.24, 0.082])
radio = RadioButtons(ax_radio, ('Smart (полином/прямая)', 'Восстановленный (полином)', 'Из лога'))

ax_textbox = plt.axes([0.48, 0.03, 0.12, 0.038])
textbox = TextBox(ax_textbox, 'Крит. уровень (см): ', initial=str(CRITICAL_LEVEL))

def get_status(p):
    if p["coeffs"][2] <= CRITICAL_LEVEL:
        return "ТРЕВОГА: КРИТ. УРОВЕНЬ!", "#ff4d4d"
    future_roots = [r for r in p["roots"] if r > 0]
    if future_roots:
        min_ttl = min(future_roots)
        if min_ttl <= 3600:
            return f"ТРЕВОГА (<= 1 ч): {min_ttl/60:.1f} мин", "#ff4d4d"
        elif min_ttl <= 18000:
            return f"ВНИМАНИЕ (<= 5 ч): {min_ttl/3600:.2f} ч", "#ffae42"
    return "НОРМА (угрозы нет)", "#90ee90"

def refresh_ttl_series():
    ts = [p["t"] for p in active_preds]
    ttls = [min(p["ttl"], 86400) for p in active_preds]
    ttl_line.set_data(ts, ttls)
    ax2.relim()
    ax2.autoscale_view()

def update(val):
    if not active_preds:
        return
    idx = min(int(slider.val), len(active_preds) - 1)
    p = active_preds[idx]
    t0 = p["t"]
    a, b, c = p["coeffs"]

    win_indices = [i for i, t in enumerate(times_data) if t <= t0][-10:]
    if win_indices:
        wt = [times_data[i] for i in win_indices]
        wy = [dists_data[i] for i in win_indices]
        window_pts.set_data(wt, wy)
        t_start = wt[0]
    else:
        window_pts.set_data([], [])
        t_start = t0 - 3000

    future_roots = [r for r in p["roots"] if r > 0]
    horizon = min(max(future_roots) * 1.1, 25000) if future_roots else 3600
    dt_grid = np.linspace(t_start - t0, horizon, 250)
    y_grid = a * (dt_grid ** 2) + b * dt_grid + c

    poly_line.set_data(t0 + dt_grid, y_grid)
    curr_point.set_data([t0], [c])

    if p["roots"]:
        rx = [t0 + r for r in p["roots"] if -10000 <= r <= 30000]
        ry = [CRITICAL_LEVEL] * len(rx)
        roots_plot.set_data(rx, ry)
    else:
        roots_plot.set_data([], [])

    ttl_marker.set_data([t0], [min(p["ttl"], 86400)])

    if bat_times:
        closest_b_idx = min(range(len(bat_times)), key=lambda i: abs(bat_times[i] - t0))
        bat_marker.set_data([bat_times[closest_b_idx]], [bat_volts[closest_b_idx]])

    st_label, st_color = get_status(p)
    status_text.set_text(f"Статус: {st_label}")
    status_text.get_bbox_patch().set_facecolor(st_color)

    model_type = "ПРЯМАЯ (a=0)" if abs(a) < 1e-12 else "ПАРАБОЛА (a!=0)"
    roots_str = ", ".join([f"{r:.0f} с ({r/3600:.2f} ч)" for r in p["roots"]]) if p["roots"] else "нет"
    info_text.set_text(
        f"Режим: {current_mode} -> [{model_type}] | Время: {t0:.0f} с ({t0/3600:.2f} ч) | Уровень: {c:.2f} см\n"
        f"Коэфф: a={a:.2e}, b={b:.2e}, c={c:.2f}\n"
        f"TTL: {p['ttl']:.0f} с | Корни (dt): {roots_str}"
    )
    fig.canvas.draw_idle()

def rebuild_current_mode():
    global active_preds
    if current_mode == "Smart (полином/прямая)":
        active_preds = build_preds(CRITICAL_LEVEL, use_smart=True)
    elif current_mode == "Восстановленный (полином)":
        active_preds = build_preds(CRITICAL_LEVEL, use_smart=False)
    else:
        active_preds = logged_preds

def on_mode_change(label):
    global current_mode
    current_mode = label
    rebuild_current_mode()
    slider.valmax = max(0, len(active_preds) - 1)
    slider.ax.set_xlim(0, slider.valmax)
    slider.set_val(min(int(slider.val), slider.valmax))
    refresh_ttl_series()
    update(slider.val)

def on_crit_submit(text):
    global CRITICAL_LEVEL
    try:
        CRITICAL_LEVEL = float(text.replace(',', '.'))
        crit_line.set_ydata([CRITICAL_LEVEL, CRITICAL_LEVEL])
        crit_line.set_label(f'Крит. уровень ({CRITICAL_LEVEL:.1f} см)')
        ax1.legend(loc='upper right', fontsize=8.5)
        if current_mode != "Из лога":
            rebuild_current_mode()
            refresh_ttl_series()
        update(slider.val)
    except ValueError:
        pass

slider.on_changed(update)
radio.on_clicked(on_mode_change)
textbox.on_submit(on_crit_submit)

refresh_ttl_series()
update(0)
plt.show()
