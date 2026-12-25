import os
import io
import sys
import contextlib
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from mpremote.main import State
from mpremote.commands import do_connect, do_filesystem, do_exec, CommandError

LOG_FILENAMES = ("data_log.txt", "prediction_log.txt", "system_log.txt")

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

def read_text_and_encoding(filepath):
    with open(filepath, "rb") as f:
        raw = f.read()
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw.decode("utf-8-sig"), "utf-8-sig"
    try:
        return raw.decode("utf-8"), "utf-8"
    except UnicodeDecodeError:
        return raw.decode("cp1251", errors="replace"), "cp1251"

def eval_config_namespace(config_text):
    ns = {}
    try:
        code = compile(config_text, "config.py", "exec")
        exec(code, {"__builtins__": {"True": True, "False": False, "None": None}}, ns)
    except Exception:
        pass
    return ns

def load_config_vars_from_dir(log_dir):
    if not log_dir or not os.path.isdir(log_dir):
        return {}
    cfg_path = os.path.join(log_dir, "config.py")
    if os.path.exists(cfg_path):
        try:
            txt, _ = read_text_and_encoding(cfg_path)
            return eval_config_namespace(txt)
        except OSError:
            pass
    return {}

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
    messagebox.showerror(title, text) if is_error else messagebox.showinfo(title, text)
    root.destroy()

def ask_confirm(title, text):
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    ans = messagebox.askyesno(title, text, icon="warning")
    root.destroy()
    return ans

class _Args:
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)

    def __getattr__(self, name):
        return False

def _open_board_state(port_str=""):
    state = State()
    clean_port = port_str.strip() if port_str else ""
    dev = "auto" if (not clean_port or clean_port.lower() == "auto") else clean_port
    do_connect(state, _Args(device=[dev], next_command=[]))
    return state

def _close_board_state(state):
    if state and getattr(state, "transport", None):
        try:
            state.transport.close()
        except Exception:
            pass

def download_logs_via_usb(target_dir, port_str=""):
    downloaded, errors = [], []
    state = None
    try:
        state = _open_board_state(port_str)
        for fname in LOG_FILENAMES + ("config.py",):
            dest_path = os.path.join(target_dir, fname)
            try:
                do_filesystem(state, _Args(command=["cp"], path=[f":{fname}", dest_path], recursive=False))
                if os.path.exists(dest_path) and os.path.getsize(dest_path) > 0:
                    downloaded.append(fname)
            except Exception as e:
                if fname in LOG_FILENAMES:
                    errors.append(f"{fname}: {e}")
    except Exception as e:
        errors.append(f"Ошибка подключения к плате: {e}")
    finally:
        _close_board_state(state)
    return downloaded, errors

def clear_logs_via_usb(port_str=""):
    deleted, not_found, errors = [], [], []
    state = None
    try:
        state = _open_board_state(port_str)
        for fname in LOG_FILENAMES:
            try:
                do_filesystem(state, _Args(command=["rm"], path=[f":{fname}"], recursive=False))
                deleted.append(fname)
            except Exception as e:
                err_s = str(e)
                if "ENOENT" in err_s or "No such file" in err_s:
                    not_found.append(fname)
                else:
                    errors.append(f"{fname}: {err_s}")
    except Exception as e:
        errors.append(f"Ошибка подключения к плате: {e}")
    finally:
        _close_board_state(state)
    return deleted, not_found, errors

def parse_config_text(text):
    lines = text.splitlines()
    items = []
    pending_comment = ""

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

        if "=" in raw_line:
            left, rhs = raw_line.split("=", 1)
            name = left.strip()
            if name.isidentifier():
                indent = left[:len(left) - len(left.lstrip())]
                val_part, inline_comment, in_quote = rhs, "", None
                for pos, ch in enumerate(rhs):
                    if ch in ("'", '"') and (pos == 0 or rhs[pos - 1] != "\\"):
                        in_quote = ch if in_quote is None else (None if in_quote == ch else in_quote)
                    elif ch == "#" and in_quote is None:
                        val_part = rhs[:pos].rstrip()
                        inline_comment = rhs[pos + 1:].strip()
                        break

                items.append({
                    "kind": "param", "line_idx": idx, "indent": indent, "name": name,
                    "val_str": val_part.strip(), "inline_comment": inline_comment,
                    "hint": inline_comment or pending_comment,
                    "is_bool": val_part.strip() in ("True", "False")
                })
                pending_comment = ""
                continue
        pending_comment = ""
    return lines, items

def build_updated_config_text(lines, items, new_values_map):
    out_lines = list(lines)
    for item in items:
        if item["kind"] == "param" and item["name"] in new_values_map:
            new_val = new_values_map[item["name"]].strip()
            suffix = f"  # {item['inline_comment']}" if item["inline_comment"] else ""
            out_lines[item["line_idx"]] = f"{item['indent']}{item['name']} = {new_val}{suffix}"
    return "\n".join(out_lines) + "\n"

def fetch_config_from_usb(port_str=""):
    import tempfile
    with tempfile.NamedTemporaryFile(delete=False, suffix=".py") as tmp:
        tmp_path = tmp.name
    state = None
    try:
        state = _open_board_state(port_str)
        do_filesystem(state, _Args(command=["cp"], path=[":config.py", tmp_path], recursive=False))
        if os.path.exists(tmp_path) and os.path.getsize(tmp_path) > 0:
            txt, enc = read_text_and_encoding(tmp_path)
            return txt, enc, None
        return None, "cp1251", "config.py не найден на плате"
    except Exception as e:
        return None, "cp1251", str(e)
    finally:
        _close_board_state(state)
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

def upload_config_and_reset_usb(config_text, port_str="", target_encoding="cp1251"):
    import tempfile
    try:
        compile(config_text, "config.py", "exec")
    except SyntaxError as se:
        return False, f"Синтаксическая ошибка в значении (строка {se.lineno}): {se.msg}"

    try:
        encoded_bytes = config_text.encode(target_encoding)
    except UnicodeEncodeError as ue:
        return False, f"Не удалось закодировать текст в {target_encoding}: {ue}"

    with tempfile.NamedTemporaryFile("wb", delete=False, suffix=".py") as tmp:
        tmp.write(encoded_bytes)
        tmp_path = tmp.name

    state = None
    try:
        state = _open_board_state(port_str)
        do_filesystem(state, _Args(command=["cp"], path=[tmp_path, ":config.py"], recursive=False))

        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            do_exec(state, _Args(expr=["import sys; sys.modules.pop('config', None); import config; print('CFG_OK')"], follow=True))
        if "CFG_OK" not in buf.getvalue():
            return False, f"Ошибка при проверке import config на плате:\n{buf.getvalue()}"

        try:
            do_exec(state, _Args(expr=["import machine; machine.reset()"], follow=False))
        except Exception:
            pass

        return True, f"Файл config.py записан ({target_encoding}), проверен и устройство перезагружено!"
    except Exception as e:
        return False, f"Ошибка связи с ESP32: {e}"
    finally:
        _close_board_state(state)
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

def open_config_editor_window(port_str, local_dir, on_config_applied_cb):
    cfg_text, detected_enc, _ = fetch_config_from_usb(port_str)
    if cfg_text is not None:
        source_label = f"С ESP32 (порт: {port_str.strip() or 'auto'}) | Кодировка: {detected_enc}"
    else:
        local_cfg = os.path.join(local_dir, "config.py")
        if os.path.exists(local_cfg):
            cfg_text, detected_enc = read_text_and_encoding(local_cfg)
            source_label = f"Локальный файл ({detected_enc}): {local_cfg}"
        else:
            cfg_text, detected_enc = DEFAULT_CONFIG_TEMPLATE, "cp1251"
            source_label = "Шаблон по умолчанию"

    lines, items = parse_config_text(cfg_text)

    win = tk.Toplevel()
    win.title("Редактор конфигурации датчика (config.py)")
    win.geometry("700x690")
    win.attributes("-topmost", True)
    win.grab_set()

    top_frame = tk.Frame(win, padx=12, pady=8, bg="#eef2ff")
    top_frame.pack(fill="x")
    tk.Label(top_frame, text=source_label, bg="#eef2ff", fg="#1e3a8a", font=("Segoe UI", 9, "bold")).pack(side="left")

    enc_frame = tk.Frame(top_frame, bg="#eef2ff")
    enc_frame.pack(side="right")
    tk.Label(enc_frame, text="Кодировка:", bg="#eef2ff", font=("Segoe UI", 9)).pack(side="left", padx=(0, 4))
    enc_var = tk.StringVar(master=win, value=detected_enc)
    ttk.Combobox(enc_frame, textvariable=enc_var, values=("cp1251", "utf-8-sig", "utf-8"), width=10, state="readonly").pack(side="left")

    container = tk.Frame(win)
    container.pack(fill="both", expand=True, padx=10, pady=6)

    canvas = tk.Canvas(container, highlightthickness=0)
    scrollbar = ttk.Scrollbar(container, orient="vertical", command=canvas.yview)
    form_frame = tk.Frame(canvas)

    form_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=form_frame, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side="left", fill="both", expand=True)
    scrollbar.pack(side="right", fill="y")

    def _on_mousewheel(event):
        if canvas.winfo_exists():
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
    canvas.bind_all("<MouseWheel>", _on_mousewheel)

    widget_vars, row_idx = {}, 0
    for item in items:
        if item["kind"] == "section":
            tk.Label(form_frame, text=f"▸ {item['title'].upper()}", font=("Segoe UI", 10, "bold"), fg="#0f172a", pady=6).grid(
                row=row_idx, column=0, columnspan=3, sticky="w", padx=4, pady=(10, 2)
            )
            row_idx += 1
        elif item["kind"] == "param":
            name = item["name"]
            tk.Label(form_frame, text=name, font=("Consolas", 10, "bold")).grid(row=row_idx, column=0, sticky="w", padx=(12, 10), pady=4)
            if item["is_bool"]:
                b_var = tk.BooleanVar(master=win, value=(item["val_str"] == "True"))
                tk.Checkbutton(form_frame, variable=b_var, text="Включено (True)").grid(row=row_idx, column=1, sticky="w", pady=4)
                widget_vars[name] = ("bool", b_var)
            else:
                s_var = tk.StringVar(master=win, value=item["val_str"])
                tk.Entry(form_frame, textvariable=s_var, width=22, font=("Consolas", 10)).grid(row=row_idx, column=1, sticky="w", pady=4)
                widget_vars[name] = ("str", s_var)
            if item["hint"]:
                tk.Label(form_frame, text=f"# {item['hint']}", fg="#475569", font=("Segoe UI", 9)).grid(row=row_idx, column=2, sticky="w", padx=(10, 4), pady=4)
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
        return build_updated_config_text(lines, items, new_map)

    def on_close():
        canvas.unbind_all("<MouseWheel>")
        win.destroy()

    def on_save_usb():
        try:
            updated_text = collect_new_config()
        except ValueError as ve:
            messagebox.showerror("Ошибка ввода", str(ve), parent=win)
            return
        target_enc = enc_var.get()
        ok, msg = upload_config_and_reset_usb(updated_text, port_str, target_enc)
        if ok:
            if os.path.isdir(local_dir):
                try:
                    with open(os.path.join(local_dir, "config.py"), "wb") as f:
                        f.write(updated_text.encode(target_enc))
                except OSError:
                    pass
            on_config_applied_cb(eval_config_namespace(updated_text))
            messagebox.showinfo("Успех", msg, parent=win)
            on_close()
        else:
            messagebox.showerror("Ошибка записи на ESP32", msg, parent=win)

    def on_save_local():
        try:
            updated_text = collect_new_config()
        except ValueError as ve:
            messagebox.showerror("Ошибка ввода", str(ve), parent=win)
            return
        target_enc = enc_var.get()
        save_path = filedialog.asksaveasfilename(
            parent=win, initialdir=local_dir, initialfile="config.py",
            defaultextension=".py", filetypes=[("Python config", "*.py")],
            title="Сохранить config.py локально"
        )
        if save_path:
            with open(save_path, "wb") as f:
                f.write(updated_text.encode(target_enc))
            on_config_applied_cb(eval_config_namespace(updated_text))
            messagebox.showinfo("Сохранено", f"Файл сохранён ({target_enc}):\n{save_path}", parent=win)

    btn_frame = tk.Frame(win, padx=12, pady=10, bg="#f8fafc")
    btn_frame.pack(fill="x", side="bottom")
    tk.Button(btn_frame, text="Записать на ESP32 (USB), проверить и перезагрузить", command=on_save_usb, bg="#2563eb", fg="white", font=("Segoe UI", 9, "bold"), padx=12, pady=6).pack(side="left")
    tk.Button(btn_frame, text="Сохранить локально...", command=on_save_local, padx=10, pady=6).pack(side="left", padx=8)
    tk.Button(btn_frame, text="Закрыть", command=on_close, padx=10, pady=6).pack(side="right")

    win.protocol("WM_DELETE_WINDOW", on_close)
    win.wait_window()
