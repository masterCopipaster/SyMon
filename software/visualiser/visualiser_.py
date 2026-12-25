import os
import re
import sys
import math
import tempfile
import subprocess
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Slider, TextBox, RadioButtons, Button
from matplotlib.ticker import FixedLocator, FuncFormatter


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

    if b2 >= 0.0 and a2 < 0.0:
        return 0.0, b1, c1

    span_x = max(abs(float(x)) for x in x_list)
    if abs(a2) * (span_x * span_x) < noise_floor:
        return 0.0, b1, c1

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


# --- 2. Работа с файлами, USB (mpremote) ---
MAX_TTL_CAP = 2592000.0
LOG_FILENAMES = ("data_log.txt", "prediction_log.txt", "system_log.txt")


def ask_log_directory(initial_dir, title="Выберите директорию с файлами логов"):
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    selected = filedialog.askdirectory(initialdir=initial_dir, title=title)
    root.destroy()
    return selected


def show_msg(title, text, is_error=False):
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    if is_error:
        messagebox.showerror(title, text)
    else:
        messagebox.showinfo(title, text)
    root.destroy()


def ask_confirm(title, text):
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    ans = messagebox.askyesno(title, text, icon="warning")
    root.destroy()
    return ans


def build_mpremote_cmd(port_str, *subargs):
    cmd = [sys.executable, "-m", "mpremote"]
    clean_port = port_str.strip() if port_str else ""
    if clean_port and clean_port.lower() != "auto":
        cmd.extend(["connect", clean_port])
    cmd.extend(subargs)
    return cmd


def download_logs_via_usb(target_dir, port_str=""):
    downloaded = []
    errors = []

    for fname in LOG_FILENAMES:
        dest_path = os.path.join(target_dir, fname)
        cmd = build_mpremote_cmd(port_str, "fs", "cp", f":{fname}", dest_path)
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            if res.returncode == 0 and os.path.exists(dest_path) and os.path.getsize(dest_path) > 0:
                downloaded.append(fname)
            else:
                err_msg = (res.stderr or res.stdout or "файл не найден на плате").strip()
                errors.append(f"{fname}: {err_msg}")
        except subprocess.TimeoutExpired:
            errors.append(f"{fname}: таймаут ответа от платы (проверьте порт и не занят ли он Thonny)")
        except Exception as e:
            errors.append(f"{fname}: {e}")

    return downloaded, errors


def clear_logs_via_usb(port_str=""):
    deleted = []
    not_found = []
    errors = []

    for fname in LOG_FILENAMES:
        cmd = build_mpremote_cmd(port_str, "fs", "rm", f":{fname}")
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            if res.returncode == 0:
                deleted.append(fname)
            else:
                err_text = (res.stderr or res.stdout or "").strip()
                if "ENOENT" in err_text or "No such file" in err_text:
                    not_found.append(fname)
                else:
                    errors.append(f"{fname}: {err_text or 'ошибка удаления'}")
        except subprocess.TimeoutExpired:
            errors.append(f"{fname}: таймаут ответа от платы (проверьте порт и не занят ли он Thonny)")
        except Exception as e:
            errors.append(f"{fname}: {e}")

    return deleted, not_found, errors


# --- 3. Динамический парсер и редактор config.py ---
DEFAULT_CONFIG_TEMPLATE = """#measurements
in_group_delay_ms = 100
in_group_measurements_n = 3
inter_group_delay_ms = 5000
num_groups = 3
temp_filtering_alpha = 0.10
use_temp_correction = True

#prediction algorythm
min_datapoints = 2
max_datapoints = 10
alarm_before_time = 3600
warning_before_time = 3600 * 5
critical_distance = 30.0
sampling_time_normal = 600
sampling_time_fast = 300
sampling_time_data_collection = 60
silent_mode_notify_period = 3600

#battery
battery_warning_voltage = 3.4
"""


def parse_config_text(text):
    lines = text.splitlines()
    items = []
    pending_comment = ""

    assign_re = re.compile(r"^(\s*)([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$")

    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        if not stripped:
            pending_comment = ""
            continue

        if stripped.startswith("#"):
            c_text = stripped.lstrip("#").strip()
            next_is_blank = (idx + 1 >= len(lines)) or (not lines[idx + 1].strip())
            if next_is_blank or not stripped.startswith("# "):
                items.append({"kind": "section", "title": c_text})
                pending_comment = ""
            else:
                pending_comment = (pending_comment + " " + c_text).strip()
            continue

        m = assign_re.match(raw_line)
        if m:
            indent, name, rhs = m.groups()
            val_part = rhs
            inline_comment = ""
            in_quote = None
            for pos, ch in enumerate(rhs):
                if ch in ("'", '"') and (pos == 0 or rhs[pos - 1] != "\\"):
                    if in_quote is None:
                        in_quote = ch
                    elif in_quote == ch:
                        in_quote = None
                elif ch == "#" and in_quote is None:
                    val_part = rhs[:pos].rstrip()
                    inline_comment = rhs[pos + 1:].strip()
                    break

            full_comment = inline_comment or pending_comment
            pending_comment = ""
            is_bool = val_part.strip() in ("True", "False")

            items.append({
                "kind": "param",
                "line_idx": idx,
                "indent": indent,
                "name": name,
                "val_str": val_part.strip(),
                "inline_comment": inline_comment,
                "hint": full_comment,
                "is_bool": is_bool
            })
        else:
            pending_comment = ""

    return lines, items


def build_updated_config_text(lines, items, new_values_map):
    out_lines = list(lines)
    for item in items:
        if item["kind"] != "param":
            continue
        name = item["name"]
        if name not in new_values_map:
            continue
        new_val = new_values_map[name].strip()
        comment_suffix = f"  # {item['inline_comment']}" if item["inline_comment"] else ""
        out_lines[item["line_idx"]] = f"{item['indent']}{name} = {new_val}{comment_suffix}"
    return "\n".join(out_lines) + "\n"


def fetch_config_from_usb(port_str=""):
    with tempfile.NamedTemporaryFile(delete=False, suffix=".py") as tmp:
        tmp_path = tmp.name
    try:
        cmd = build_mpremote_cmd(port_str, "fs", "cp", ":config.py", tmp_path)
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        if res.returncode == 0 and os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 0:
            with open(tmp_path, "r", encoding="utf-8") as f:
                return f.read(), None
        err = (res.stderr or res.stdout or "config.py не найден на плате").strip()
        return None, err
    except Exception as e:
        return None, str(e)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def upload_config_and_reset_usb(config_text, port_str=""):
    try:
        compile(config_text, "config.py", "exec")
    except SyntaxError as se:
        return False, f"Синтаксическая ошибка в значении параметра (строка {se.lineno}): {se.msg}"

    with tempfile.NamedTemporaryFile("w", encoding="utf-8", delete=False, suffix=".py") as tmp:
        tmp.write(config_text)
        tmp_path = tmp.name

    try:
        cp_cmd = build_mpremote_cmd(port_str, "fs", "cp", tmp_path, ":config.py")
        res_cp = subprocess.run(cp_cmd, capture_output=True, text=True, timeout=15)
        if res_cp.returncode != 0:
            err = (res_cp.stderr or res_cp.stdout or "ошибка записи файла").strip()
            return False, f"Не удалось записать config.py на плату:\n{err}"

        test_cmd = build_mpremote_cmd(
            port_str, "exec",
            "import sys; sys.modules.pop('config', None); import config; print('CFG_OK')"
        )
        res_imp = subprocess.run(test_cmd, capture_output=True, text=True, timeout=15)
        if res_imp.returncode != 0 or "CFG_OK" not in (res_imp.stdout or ""):
            err = (res_imp.stderr or res_imp.stdout or "ошибка импорта config").strip()
            return False, f"Файл записан, но возникла ошибка при import config на плате:\n{err}"

        rst_cmd = build_mpremote_cmd(port_str, "exec", "import machine; machine.reset()")
        try:
            subprocess.run(rst_cmd, capture_output=True, text=True, timeout=5)
        except subprocess.TimeoutExpired:
            pass

        return True, "Файл config.py успешно записан, проверен через import config и устройство перезагружено!"
    except subprocess.TimeoutExpired:
        return False, "Таймаут связи с ESP32 (убедитесь, что порт не занят Thonny)."
    except Exception as e:
        return False, str(e)
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def open_config_editor_window(port_str, local_dir, on_critical_updated_cb):
    cfg_text, _ = fetch_config_from_usb(port_str)
    if cfg_text is not None:
        source_label = f"Загружено с ESP32 по USB (порт: {port_str.strip() or 'auto'})"
    else:
        local_cfg = os.path.join(local_dir, "config.py")
        if os.path.exists(local_cfg):
            with open(local_cfg, "r", encoding="utf-8") as f:
                cfg_text = f.read()
            source_label = f"USB недоступен — открыт локальный файл: {local_cfg}"
        else:
            cfg_text = DEFAULT_CONFIG_TEMPLATE
            source_label = "USB недоступен — загружен шаблон по умолчанию"

    lines, items = parse_config_text(cfg_text)

    win = tk.Tk()
    win.title("Редактор конфигурации датчика (config.py)")
    win.geometry("660x680")
    win.attributes("-topmost", True)

    top_frame = tk.Frame(win, padx=12, pady=8, bg="#eef2ff")
    top_frame.pack(fill="x")
    tk.Label(top_frame, text=source_label, bg="#eef2ff", fg="#1e3a8a", font=("Segoe UI", 9, "bold")).pack(anchor="w")

    container = tk.Frame(win)
    container.pack(fill="both", expand=True, padx=10, pady=6)

    canvas = tk.Canvas(container, highlightthickness=0)
    scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
    form_frame = tk.Frame(canvas)

    form_frame.bind(
        "<Configure>",
        lambda e: canvas.configure(scrollregion=canvas.bbox("all"))
    )
    canvas.create_window((0, 0), window=form_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    def _on_mousewheel(event):
        canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    canvas.bind_all("<MouseWheel>", _on_mousewheel)

    widget_vars = {}

    row_idx = 0
    for item in items:
        if item["kind"] == "section":
            sec_lbl = tk.Label(
                form_frame,
                text=f"▸ {item['title'].upper()}",
                font=("Segoe UI", 10, "bold"),
                fg="#0f172a",
                pady=6
            )
            sec_lbl.grid(row=row_idx, column=0, columnspan=3, sticky="w", padx=4, pady=(10, 2))
            row_idx += 1
        elif item["kind"] == "param":
            name = item["name"]
            tk.Label(form_frame, text=name, font=("Consolas", 10, "bold")).grid(
                row=row_idx, column=0, sticky="w", padx=(12, 10), pady=4
            )

            if item["is_bool"]:
                b_var = tk.BooleanVar(value=(item["val_str"] == "True"))
                chk = tk.Checkbutton(form_frame, variable=b_var, text="Включено (True)")
                chk.grid(row=row_idx, column=1, sticky="w", pady=4)
                widget_vars[name] = ("bool", b_var)
            else:
                s_var = tk.StringVar(value=item["val_str"])
                ent = tk.Entry(form_frame, textvariable=s_var, width=22, font=("Consolas", 10))
                ent.grid(row=row_idx, column=1, sticky="w", pady=4)
                widget_vars[name] = ("str", s_var)

            if item["hint"]:
                tk.Label(form_frame, text=f"# {item['hint']}", fg="#475569", font=("Segoe UI", 9)).grid(
                    row=row_idx, column=2, sticky="w", padx=(10, 4), pady=4
                )
            row_idx += 1

    def collect_new_config():
        new_map = {}
        for name, (kind, var) in widget_vars.items():
            if kind == "bool":
                new_map[name] = "True" if var.get() else "False"
            else:
                val = var.get().strip()
                if not val:
                    raise ValueError(f"Параметр '{name}' не может быть пустым!")
                new_map[name] = val
        return build_updated_config_text(lines, items, new_map), new_map

    def on_save_usb():
        try:
            updated_text, new_map = collect_new_config()
        except ValueError as ve:
            messagebox.showerror("Ошибка ввода", str(ve), parent=win)
            return

        ok, msg = upload_config_and_reset_usb(updated_text, port_str)
        if ok:
            if os.path.isdir(local_dir):
                try:
                    with open(os.path.join(local_dir, "config.py"), "w", encoding="utf-8") as f:
                        f.write(updated_text)
                except OSError:
                    pass

            if "critical_distance" in new_map:
                try:
                    crit_val = float(eval(new_map["critical_distance"], {"__builtins__": None}, {}))
                    on_critical_updated_cb(crit_val)
                except Exception:
                    pass

            messagebox.showinfo("Успех", msg, parent=win)
            win.destroy()
        else:
            messagebox.showerror("Ошибка записи на ESP32", msg, parent=win)

    def on_save_local():
        try:
            updated_text, _ = collect_new_config()
        except ValueError as ve:
            messagebox.showerror("Ошибка ввода", str(ve), parent=win)
            return

        save_path = filedialog.asksaveasfilename(
            parent=win,
            initialdir=local_dir,
            initialfile="config.py",
            defaultextension=".py",
            filetypes=[("Python config", "*.py")],
            title="Сохранить config.py локально"
        )
        if save_path:
            with open(save_path, "w", encoding="utf-8") as f:
                f.write(updated_text)
            messagebox.showinfo("Сохранено", f"Файл сохранён:\n{save_path}", parent=win)

    btn_frame = tk.Frame(win, padx=12, pady=10, bg="#f8fafc")
    btn_frame.pack(fill="x", side="bottom")

    tk.Button(
        btn_frame,
        text="Записать на ESP32 (USB), проверить и перезагрузить",
        command=on_save_usb,
        bg="#2563eb", fg="white", font=("Segoe UI", 9, "bold"), padx=12, pady=6
    ).pack(side="left")

    tk.Button(
        btn_frame,
        text="Сохранить локально...",
        command=on_save_local,
        padx=10, pady=6
    ).pack(side="left", padx=8)

    tk.Button(
        btn_frame,
        text="Закрыть",
        command=win.destroy,
        padx=10, pady=6
    ).pack(side="right")

    win.mainloop()


# --- 4. Парсинг логов по сессиям ---
def parse_logs_from_dir(log_dir):
    if not log_dir or not os.path.isdir(log_dir):
        return []

    data_file = os.path.join(log_dir, "data_log.txt")
    pred_file = os.path.join(log_dir, "prediction_log.txt")
    sys_file = os.path.join(log_dir, "system_log.txt")

    if not os.path.exists(data_file):
        return []

    parsed_sessions = []
    flat_session_map = []

    with open(data_file, "r") as f:
        curr_t = []
        curr_d = []
        last_t = None
        for line in f:
            parts = line.strip().split()
            if len(parts) >= 2:
                try:
                    d = float(parts[0])
                    t = float(parts[1])
                except ValueError:
                    continue
                if last_t is not None and t < last_t - 1.0:
                    parsed_sessions.append({
                        "times": curr_t,
                        "dists": curr_d,
                        "logged_preds": [],
                        "bat_times": [],
                        "bat_volts": [],
                        "temp_times": [],
                        "temp_vals": []
                    })
                    curr_t = []
                    curr_d = []
                curr_t.append(t)
                curr_d.append(d)
                flat_session_map.append((len(parsed_sessions), t))
                last_t = t

        if curr_t:
            parsed_sessions.append({
                "times": curr_t,
                "dists": curr_d,
                "logged_preds": [],
                "bat_times": [],
                "bat_volts": [],
                "temp_times": [],
                "temp_vals": []
            })

    if not parsed_sessions:
        return []

    if os.path.exists(pred_file):
        with open(pred_file, "r") as f:
            s_idx = 0
            last_pt = None
            for line in f:
                parts = line.strip().split()
                if len(parts) >= 5:
                    try:
                        pt = float(parts[0])
                        if last_pt is not None and pt < last_pt - 1.0:
                            s_idx = min(s_idx + 1, len(parsed_sessions) - 1)
                        raw_ttl = float(parts[1])
                        parsed_sessions[s_idx]["logged_preds"].append({
                            "t": pt,
                            "ttl": min(max(0.0, raw_ttl), MAX_TTL_CAP),
                            "coeffs": (float(parts[2]), float(parts[3]), float(parts[4])),
                            "roots": [float(r) for r in parts[5:]]
                        })
                        last_pt = pt
                    except ValueError:
                        pass

    if os.path.exists(sys_file):
        with open(sys_file, "r") as f:
            headers = None
            v_idx = temp_idx = t_idx = None
            row_num = 0
            s_idx = 0
            last_st = None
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
                        s_idx = len(parsed_sessions) - 1
                        t_val = float(row_num * 600)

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


# --- Инициализация при старте ---
default_dir = os.path.dirname(os.path.abspath(__file__))
current_dir = default_dir
sessions = []

if len(sys.argv) > 1:
    arg_dir = os.path.abspath(sys.argv[1])
    sessions = parse_logs_from_dir(arg_dir)
    if sessions:
        current_dir = arg_dir
    else:
        print(f"Предупреждение: в переданной директории '{arg_dir}' не найдены корректные логи.")


# --- 5. Оценка батареи ---
BAT_WARN_LEVEL = 3.30


def estimate_battery_life(t_arr, v_arr, warn_v=3.30):
    if not v_arr:
        return "Нет данных о напряжении (system_log.txt)", None

    v_curr = v_arr[-1]
    if v_curr <= warn_v:
        return f"АКБ РАЗРЯЖЕНА ({v_curr:.3f} В <= {warn_v:.2f} В)!", 0.0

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
                f"АКБ: {v_curr:.3f} В (~{soc_curr:.0f}%) | Спад: {dv_mv_per_h:.2f} мВ/ч | "
                f"Прогноз: ~{days_left:.1f} сут ({hours_left:.0f} ч)"
            ), slope_v_per_h

    est_current_ma = 1.85
    rem_mah = 2500.0 * (rem_soc / 100.0)
    hours_left = rem_mah / est_current_ma
    return (
        f"АКБ: {v_curr:.3f} В (~{soc_curr:.0f}%) | Прогноз (2500 мАч): ~{hours_left/24.0:.1f} сут ({hours_left:.0f} ч)"
    ), None


# --- 6. Генерация прогнозов строго внутри выбранной сессии ---
def build_preds_for_session(sess, crit_level, use_smart=True):
    fit_func = smart_polyfit if use_smart else polyfit2
    t_arr = sess["times"]
    y_arr = sess["dists"]
    reconstructed = []
    for i in range(len(t_arr)):
        start_idx = max(0, i - 9)
        t_win = t_arr[start_idx:i + 1]
        y_win = y_arr[start_idx:i + 1]
        t0 = t_win[-1]
        dt_win = [t - t0 for t in t_win]
        coeffs = fit_func(dt_win, y_win)
        roots = list(solve_poly2(coeffs, crit_level))

        future_roots = [r for r in roots if r > 0]
        if coeffs[2] <= crit_level:
            ttl = 0.0
        elif future_roots:
            ttl = min(min(future_roots), MAX_TTL_CAP)
        else:
            ttl = 0.0

        reconstructed.append({
            "t": t0,
            "ttl": ttl,
            "coeffs": coeffs,
            "roots": roots
        })
    return reconstructed


# --- 7. Интерфейс ---
CRITICAL_LEVEL = 30.0
curr_sess_idx = max(0, len(sessions) - 1)
current_mode = "Smart (полином/прямая)"
ttl_scale_mode = "Линейная (до 24ч)"
active_preds = build_preds_for_session(sessions[curr_sess_idx], CRITICAL_LEVEL, use_smart=True) if sessions else []

fig, (ax1, ax2, ax3) = plt.subplots(
    3, 1, figsize=(15.5, 10.6), sharex=True,
    gridspec_kw={'height_ratios': [2.6, 1.2, 1.2]}
)
plt.subplots_adjust(bottom=0.22, top=0.94, left=0.07, right=0.93, hspace=0.16)

# График 1
data_line, = ax1.plot([], [], 'o-', color='#1f77b4', markersize=3.5, linewidth=1.1, label='Замеры до воды (см)')
window_pts, = ax1.plot([], [], 'o', color='#ffbb00', markersize=6, label='Окно аппроксимации (10 точек)')
poly_line, = ax1.plot([], [], '--', color='#ff7f0e', linewidth=2, label='Аппроксимация прогноза')
curr_point, = ax1.plot([], [], 'ro', markersize=8, label='Текущий шаг')
roots_plot, = ax1.plot([], [], 'rx', markersize=10, markeredgewidth=2.5, label='Корни пересечения')
crit_line = ax1.axhline(CRITICAL_LEVEL, color='red', linestyle=':', linewidth=1.5, label=f'Крит. уровень ({CRITICAL_LEVEL:.1f} см)')

ax1.set_ylabel('До воды (см)')
init_title = f'Полевые данные датчика | Папка: {current_dir}' if sessions else 'Полевые данные датчика | Данные не загружены (выберите папку или скачайте с USB)'
title_obj = ax1.set_title(init_title)
ax1.grid(True, linestyle='--', alpha=0.5)
ax1.legend(loc='upper right', fontsize=8.5)

# График 2 (TTL)
ttl_line, = ax2.plot([], [], 's-', color='#2ca02c', markersize=3.5, linewidth=1.1, label='Расчётный TTL')
ttl_marker, = ax2.plot([], [], 'ro', markersize=8)
ax2.axhline(18000, color='orange', linestyle='--', linewidth=1, alpha=0.8, label='Внимание (5 ч)')
ax2.axhline(3600, color='red', linestyle='--', linewidth=1, alpha=0.8, label='Тревога (1 ч)')
ax2.set_ylabel('TTL')
ax2.grid(True, linestyle='--', alpha=0.5, which='both')
ax2.legend(loc='upper right', fontsize=8.5)

# График 3 (АКБ + Температура)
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

lines_ax3 = [bat_line, bat_trend_line, l_warn, temp_line]
ax3.legend(lines_ax3, [l.get_label() for l in lines_ax3], loc='upper right', fontsize=8.5)
ax3.set_xlabel('Время работы в текущей сессии (секунды)')

bat_info_box = ax3.text(0.015, 0.08, '', transform=ax3.transAxes, fontsize=9.2,
                        bbox=dict(boxstyle='round', facecolor='#eef2ff', alpha=0.9))
info_text = ax1.text(0.015, 0.04, '', transform=ax1.transAxes, fontsize=9.5,
                     bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.85))
status_text = ax1.text(0.015, 0.88, '', transform=ax1.transAxes, fontsize=11, fontweight='bold',
                       bbox=dict(boxstyle='round', facecolor='lightgreen', alpha=0.9))

# --- Виджеты управления ---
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
    future_roots = [r for r in p["roots"] if r > 0]
    if future_roots:
        min_ttl = min(future_roots)
        if min_ttl <= 3600:
            return f"ТРЕВОГА (<= 1 ч): {min_ttl/60:.1f} мин", "#ff4d4d"
        elif min_ttl <= 18000:
            return f"ВНИМАНИЕ (<= 5 ч): {min_ttl/3600:.2f} ч", "#ffae42"
    return "НОРМА (угрозы нет)", "#90ee90"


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
        clipped = [min(v, 21600.0) for v in raw_ttls]
        ttl_line.set_data(ts, clipped)
        ticks = [0, 3600, 7200, 10800, 14400, 18000, 21600]
        ax2.yaxis.set_major_locator(FixedLocator(ticks))
        ax2.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: format_ttl_human(x)))
        ax2.set_ylim(-500, 22500)
    else:
        ax2.set_yscale('linear')
        clipped = [min(v, 86400.0) for v in raw_ttls]
        ttl_line.set_data(ts, clipped)
        ticks = [0, 3600, 18000, 43200, 64800, 86400]
        ax2.yaxis.set_major_locator(FixedLocator(ticks))
        ax2.yaxis.set_major_formatter(FuncFormatter(lambda x, pos: format_ttl_human(x)))
        ax2.set_ylim(-2000, 90000)


def get_clipped_ttl_val(val):
    if ttl_scale_mode == "Логарифмическая":
        return val
    if ttl_scale_mode == "Крупный план (до 6ч)":
        return min(val, 21600.0)
    return min(val, 86400.0)


def rebuild_session_radio():
    global sess_labels, sess_radio, ax_sess_radio
    ax_sess_radio.remove()
    sess_labels = [f"Сессия {i+1} ({len(s['times'])} т.)" for i, s in enumerate(sessions)] if sessions else ["Нет данных"]
    ax_sess_radio = plt.axes([0.07, 0.01, 0.14, 0.095])
    sess_radio = RadioButtons(ax_sess_radio, sess_labels, active=curr_sess_idx)
    sess_radio.on_clicked(on_sess_change)


def clear_all_plots():
    data_line.set_data([], [])
    window_pts.set_data([], [])
    poly_line.set_data([], [])
    curr_point.set_data([], [])
    roots_plot.set_data([], [])
    ttl_line.set_data([], [])
    ttl_marker.set_data([], [])
    bat_line.set_data([], [])
    bat_trend_line.set_data([], [])
    bat_marker.set_data([], [])
    temp_line.set_data([], [])
    temp_marker.set_data([], [])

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

    data_line.set_data(sess["times"], sess["dists"])
    ax1.relim()
    ax1.autoscale_view()

    if current_mode == "Smart (полином/прямая)":
        active_preds = build_preds_for_session(sess, CRITICAL_LEVEL, use_smart=True)
    elif current_mode == "Восстановленный (полином)":
        active_preds = build_preds_for_session(sess, CRITICAL_LEVEL, use_smart=False)
    else:
        active_preds = sess["logged_preds"]

    b_t, b_v = sess["bat_times"], sess["bat_volts"]
    if b_v:
        bat_line.set_data(b_t, b_v)
        bat_summary, slope = estimate_battery_life(b_t, b_v, BAT_WARN_LEVEL)
        if slope is not None and len(b_t) >= 2:
            t_trend = np.array([b_t[0], b_t[-1]])
            v_trend = b_v[-1] + slope * ((t_trend - b_t[-1]) / 3600.0)
            bat_trend_line.set_data(t_trend, v_trend)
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
    t0 = p["t"]
    a, b, c = p["coeffs"]

    win_indices = [i for i, t in enumerate(sess["times"]) if t <= t0][-10:]
    if win_indices:
        wt = [sess["times"][i] for i in win_indices]
        wy = [sess["dists"][i] for i in win_indices]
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

    ttl_marker.set_data([t0], [get_clipped_ttl_val(p["ttl"])])

    if sess["bat_times"]:
        closest_b_idx = min(range(len(sess["bat_times"])), key=lambda i: abs(sess["bat_times"][i] - t0))
        bat_marker.set_data([sess["bat_times"][closest_b_idx]], [sess["bat_volts"][closest_b_idx]])
    else:
        bat_marker.set_data([], [])

    curr_temp_str = ""
    if sess["temp_times"]:
        closest_t_idx = min(range(len(sess["temp_times"])), key=lambda i: abs(sess["temp_times"][i] - t0))
        temp_marker.set_data([sess["temp_times"][closest_t_idx]], [sess["temp_vals"][closest_t_idx]])
        curr_temp_str = f" | T: {sess['temp_vals'][closest_t_idx]:.1f}°C"
    else:
        temp_marker.set_data([], [])

    st_label, st_color = get_status(p)
    status_text.set_text(f"[Сессия {curr_sess_idx + 1}/{len(sessions)}] Статус: {st_label}")
    status_text.get_bbox_patch().set_facecolor(st_color)

    model_type = "ПРЯМАЯ (a=0)" if abs(a) < 1e-12 else "ПАРАБОЛА (a!=0)"
    roots_str = ", ".join([f"{r:.0f} с ({format_ttl_human(abs(r))})" for r in p["roots"]]) if p["roots"] else "нет"
    ttl_str = f"{p['ttl']:.0f} с ({format_ttl_human(p['ttl'])})" if p['ttl'] > 0 else "0 (нет пересечения)"
    info_text.set_text(
        f"Режим: {current_mode} -> [{model_type}] | Время: {t0:.0f} с ({t0/3600:.2f} ч) | Уровень: {c:.2f} см{curr_temp_str}\n"
        f"Коэфф: a={a:.2e}, b={b:.2e}, c={c:.2f}\n"
        f"TTL: {ttl_str} | Корни (dt): {roots_str}"
    )
    fig.canvas.draw_idle()


def on_sess_change(label):
    global curr_sess_idx
    if not sessions or label not in sess_labels:
        return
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


def apply_new_critical_level(new_val):
    global CRITICAL_LEVEL
    CRITICAL_LEVEL = float(new_val)
    crit_line.set_ydata([CRITICAL_LEVEL, CRITICAL_LEVEL])
    crit_line.set_label(f'Крит. уровень ({CRITICAL_LEVEL:.1f} см)')
    ax1.legend(loc='upper right', fontsize=8.5)
    textbox.set_val(str(CRITICAL_LEVEL))
    load_session_into_plots()


def on_crit_submit(text):
    try:
        val = float(text.replace(',', '.'))
        apply_new_critical_level(val)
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

    current_dir = chosen
    sessions = new_sessions
    curr_sess_idx = len(sessions) - 1
    title_obj.set_text(f'Полевые данные датчика | Папка: {current_dir}')
    rebuild_session_radio()
    load_session_into_plots()


def on_usb_download(event):
    global current_dir, sessions, curr_sess_idx
    base_dir = ask_log_directory(current_dir, "Выберите папку, куда сохранить логи с датчика (USB)")
    if not base_dir:
        return

    stamp = datetime.now().strftime("logs_%Y-%m-%d_%H-%M-%S")
    save_dir = os.path.join(base_dir, stamp)
    os.makedirs(save_dir, exist_ok=True)

    port_val = port_box.text
    title_obj.set_text(f"Подключение к ESP32 ({port_val.strip() or 'auto'}) и загрузка логов...")
    fig.canvas.draw_idle()
    plt.pause(0.05)

    downloaded, errs = download_logs_via_usb(save_dir, port_val)
    if "data_log.txt" not in downloaded:
        prev_title = f'Полевые данные датчика | Папка: {current_dir}' if sessions else 'Полевые данные датчика | Данные не загружены'
        title_obj.set_text(prev_title)
        fig.canvas.draw_idle()
        show_msg(
            "Ошибка загрузки по USB",
            f"Не удалось скачать data_log.txt с ESP32 (порт: {port_val.strip() or 'auto'}).\n"
            "Убедитесь, что датчик подключен по USB, установлен mpremote (pip install mpremote) "
            "и порт не занят программой Thonny.\n\nДетали:\n" + "\n".join(errs),
            is_error=True
        )
        return

    new_sessions = parse_logs_from_dir(save_dir)
    if new_sessions:
        current_dir = save_dir
        sessions = new_sessions
        curr_sess_idx = len(sessions) - 1
        title_obj.set_text(f'Полевые данные датчика | Папка: {current_dir}')
        rebuild_session_radio()
        load_session_into_plots()
        show_msg(
            "Загрузка завершена",
            f"Успешно загружены файлы: {', '.join(downloaded)}\nСохранено в: {save_dir}"
        )


def on_usb_clear(event):
    port_val = port_box.text
    confirmed = ask_confirm(
        "Подтверждение очистки",
        f"Вы уверены, что хотите безвозвратно удалить файлы логов с флеш-памяти ESP32 (порт: {port_val.strip() or 'auto'})?\n\n"
        f"Будут удалены: {', '.join(LOG_FILENAMES)}"
    )
    if not confirmed:
        return

    title_obj.set_text(f"Очистка файлов логов на ESP32 ({port_val.strip() or 'auto'})...")
    fig.canvas.draw_idle()
    plt.pause(0.05)

    deleted, not_found, errs = clear_logs_via_usb(port_val)
    prev_title = f'Полевые данные датчика | Папка: {current_dir}' if sessions else 'Полевые данные датчика | Данные не загружены'
    title_obj.set_text(prev_title)
    fig.canvas.draw_idle()

    if errs:
        show_msg(
            "Ошибка при очистке логов",
            "Не удалось очистить некоторые файлы (проверьте порт и что он не занят Thonny):\n\n"
            + "\n".join(errs),
            is_error=True
        )
    else:
        report = []
        if deleted:
            report.append(f"Удалено: {', '.join(deleted)}")
        if not_found:
            report.append(f"Отсутствовали на плате: {', '.join(not_found)}")
        show_msg("Очистка завершена", "\n".join(report))


def on_open_config(event):
    open_config_editor_window(port_box.text, current_dir, apply_new_critical_level)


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
