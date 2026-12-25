import struct
import binascii
import machine
import esp32
import config

_MAGIC = 0x574C4F47  # Сигнатура "WLOG"
_WINDOW_SIZE = config.max_datapoints

# Формат пакета:
# <I  : MAGIC (4 байта)
# I   : CRC32 (4 байта)
# I   : last_alert_time (4 байта, unsigned int)
# f   : smooth_temp (4 байта, float)
# B   : count — текущее число точек в окне (1 байт)
# 3x  : выравнивание (3 байта)
# N*I : times — массив временных меток (4 * max_datapoints байт)
# N*f : dists — массив расстояний (4 * max_datapoints байт)
_PAYLOAD_FMT = "<IfB3x" + ("I" * _WINDOW_SIZE) + ("f" * _WINDOW_SIZE)
_FULL_FMT = "<II" + _PAYLOAD_FMT[1:]
_STRUCT_SIZE = struct.calcsize(_FULL_FMT)

_rtc = machine.RTC()

# Состояние модуля (инициализируется при импорте)
last_alert_time = 0
smooth_temp = None
times = []
dists = []


def reset():
    """Сбрасывает состояние в памяти и очищает RTC."""
    global last_alert_time, smooth_temp, times, dists
    last_alert_time = 0
    smooth_temp = None
    times = []
    dists = []
    save()


def load():
    """Загружает состояние из RTC. Возвращает True, если данные валидны."""
    global last_alert_time, smooth_temp, times, dists
    raw = _rtc.memory()
    if not raw or len(raw) != _STRUCT_SIZE:
        last_alert_time = 0
        smooth_temp = None
        times = []
        dists = []
        return False

    unpacked = struct.unpack(_FULL_FMT, raw)
    if unpacked[0] != _MAGIC:
        last_alert_time = 0
        smooth_temp = None
        times = []
        dists = []
        return False

    # Проверка контрольной суммы CRC32 по полезной нагрузке (начиная с 8-го байта)
    if (binascii.crc32(raw[8:]) & 0xFFFFFFFF) != unpacked[1]:
        last_alert_time = 0
        smooth_temp = None
        times = []
        dists = []
        return False

    last_alert_time = unpacked[2]
    temp_val = unpacked[3]
    smooth_temp = None if temp_val != temp_val else temp_val  # Проверка на NaN

    count = min(unpacked[4], _WINDOW_SIZE)
    times = list(unpacked[5 : 5 + count])
    dists = list(unpacked[5 + _WINDOW_SIZE : 5 + _WINDOW_SIZE + count])
    return True


def save():
    """Упаковывает текущее состояние с CRC32 и записывает в RTC."""
    count = len(times)
    padded_times = times + [0] * (_WINDOW_SIZE - count)
    padded_dists = dists + [0.0] * (_WINDOW_SIZE - count)
    temp_to_pack = float("nan") if smooth_temp is None else float(smooth_temp)

    payload = struct.pack(
        _PAYLOAD_FMT,
        int(last_alert_time),
        temp_to_pack,
        count,
        *(padded_times + padded_dists)
    )
    crc = binascii.crc32(payload) & 0xFFFFFFFF
    _rtc.memory(struct.pack("<II", _MAGIC, crc) + payload)


def update_temperature(alpha=0.15, is_usb=False):
    """
    Читает температуру чипа и сглаживает её по EMA.
    При is_usb=True не обновляет температуру (защита от самонагрева по USB).
    """
    global smooth_temp
    raw_t = float(esp32.mcu_temperature())

    if is_usb and smooth_temp is not None:
        return smooth_temp

    if smooth_temp is None:
        smooth_temp = raw_t
    else:
        smooth_temp = alpha * raw_t + (1.0 - alpha) * smooth_temp

    save()
    return smooth_temp


def push_measurement(timestamp_sec, distance_cm):
    """Добавляет замер в бегущее окно (вытесняя самый старый) и сохраняет в RTC."""
    times.append(int(timestamp_sec))
    dists.append(float(distance_cm))

    if len(times) > _WINDOW_SIZE:
        times.pop(0)
        dists.pop(0)

    save()


def get_window():
    """Возвращает кортеж списков (times, dists) из бегущего окна."""
    return list(times), list(dists)


def get_last_alert_time():
    """Возвращает время последнего оповещения."""
    return last_alert_time


def set_last_alert_time(timestamp_sec):
    """Обновляет время последнего оповещения и сохраняет в RTC."""
    global last_alert_time
    last_alert_time = int(timestamp_sec)
    save()


# Автоматическая загрузка состояния из RTC при импорте модуля
load()
