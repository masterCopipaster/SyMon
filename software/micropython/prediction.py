import rtc_storage
import math
import measurement
import config
import time
from collections import deque

def smart_polyfit(x_list, y_list, min_improve=config.smart_polyfit_min_delta, noise_floor=config.smart_polyfit_noize_floor):
    """
    Адаптивный polyfit двойного назначения: y = a*x^2 + b*x + c.
    Автоматически возвращает прямую (a = 0.0), если:
    1. Точек < 3.
    2. Ускорение (a) не даёт существенного выигрыша по точности по сравнению с прямой.
    3. Вклад квадратичного члена на окне замеров меньше шума датчика (noise_floor).
    4. Ветви параболы противоречат текущему направлению движения (например, b >= 0, но a < 0).
    """
    n = len(x_list)
    if n == 0:
        return 0.0, 0.0, 0.0
    if n == 1:
        return 0.0, 0.0, float(y_list[0])

    # 1. Всегда сначала строим линейную регрессию (y = b1*x + c1)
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

    # 2. Считаем дополнительные суммы для параболы (y = a2*x^2 + b2*x + c2)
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

    # 3. Проверка 1: физическая согласованность в локальных координатах (x_last = 0)
    # Если вода сейчас стоит или уходит (b2 >= 0), не даём случайному шуму гнуть параболу вниз (a2 < 0)
    if b2 >= 0.0 and a2 < 0.0:
        return 0.0, b1, c1

    # 4. Проверка 2: максимальный вклад квадратичного члена на ширине окна замеров
    span_x = max(abs(float(x)) for x in x_list)
    quad_effect = abs(a2) * (span_x * span_x)
    if quad_effect < noise_floor:
        return 0.0, b1, c1

    # 5. Проверка 3: насколько парабола реально точнее прямой (сравнение суммы квадратов ошибок)
    sse1 = 0.0
    sse2 = 0.0
    for x, y in zip(x_list, y_list):
        x = float(x)
        y = float(y)
        err1 = y - (b1 * x + c1)
        err2 = y - ((a2 * x + b2) * x + c2)
        sse1 += err1 * err1
        sse2 += err2 * err2

    # Если прямая и так почти идеальна или парабола снизила ошибку меньше чем на min_improve (30%)
    if sse1 < 1e-9 or (sse1 - sse2) / sse1 < min_improve:
        return 0.0, b1, c1

    return a2, b2, c2

def polyfit2(x_list, y_list):
    """
    Аппроксимация полиномом до 2-го порядка: y = a*x^2 + b*x + c.
    - >= 3 точек: квадратичная аппроксимация (МНК)
    - 2 точки: линейная интерполяция (a = 0)
    - 1 точка: константа (a = 0, b = 0)
    Возвращает кортеж коэффициентов (a, b, c).
    """
    n = len(x_list)
    if n != len(y_list) or n == 0:
        raise ValueError("Списки x и y должны быть непустыми и одинаковой длины")

    # Случай 1: одна точка -> горизонтальная прямая y = c
    if n == 1:
        return 0.0, 0.0, float(y_list[0])

    # Случай 2: две точки -> прямая y = b*x + c (a = 0)
    if n == 2:
        x0, x1 = float(x_list[0]), float(x_list[1])
        y0, y1 = float(y_list[0]), float(y_list[1])
        dx = x1 - x0
        if abs(dx) < 1e-12:
            # Если x совпадают, возвращаем среднее y
            return 0.0, 0.0, (y0 + y1) * 0.5
        b = (y1 - y0) / dx
        c = y0 - b * x0
        return 0.0, b, c

    # Случай 3: 3 и более точек -> парабола y = a*x^2 + b*x + c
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
            # Если все x лежат на одной прямой или совпадают — откатываемся к прямой МНК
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
    
    
def solve_poly2(coeffs, target_y):
    """
    Решает уравнение a*x^2 + b*x + c = target_y.
    Возвращает кортеж вещественных корней:
    - (x1, x2) — если два корня (отсортированы по возрастанию)
    - (x,) — если один корень (касание параболы или прямая a = 0)
    - () — если вещественных корней нет (или прямая параллельна оси X)
    """
    a, b, c = coeffs
    c0 = c - float(target_y)  # Переносим C в левую часть: a*x^2 + b*x + c0 = 0

    # 1. Вырожденный случай: линейное уравнение b*x + c0 = 0
    if abs(a) < 1e-12:
        if abs(b) < 1e-12:
            return ()  # Константа: либо решений нет, либо их бесконечно много
        return (-c0 / b,)

    # 2. Квадратное уравнение: считаем дискриминант D = b^2 - 4*a*c0
    d = b * b - 4.0 * a * c0

    # Учёт погрешности float около нуля (вершина параболы касается уровня target_y)
    if abs(d) < 1e-12:
        return (-b / (2.0 * a),)

    if d < 0.0:
        return ()  # Вещественных корней нет

    sqrt_d = math.sqrt(d)
    # Численно устойчивый расчёт корней (избегаем потери точности при b^2 >> 4ac)
    q = -0.5 * (b + (sqrt_d if b >= 0.0 else -sqrt_d))
    x1 = q / a
    x2 = c0 / q if abs(q) > 1e-12 else (-b + sqrt_d) / (2.0 * a)

    return (x1, x2) if x1 <= x2 else (x2, x1)

import config
        
def read_last_points(filename, max_len=config.max_datapoints, sep=None):
    xs = deque((), max_len)
    ys = deque((), max_len)

    with open(filename, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split(sep)
            if len(parts) >= 2:
                try:
                    x = float(parts[0])
                    y = float(parts[1])
                    xs.append(x)
                    ys.append(y)
                except ValueError:
                    continue

    return list(xs), list(ys)
    
    
prediction_log_filename = "prediction_log.txt"

class approx_result:
    
    def __init__(self):
        self.status = "empty" #"ok" "few_data"
        self.num_datapoints = 0
        self.mtime = 0
        self.roots = []
        self.coeffs = []
        self.predicted_cross_time = 0
        self.warning_status = "ok" #"warning" "alarm"
        self.recommended_sample_time = 0
    
    def __str__(self):
        return str(self.__dict__)

    def __repr__(self):
        return self.__str__()
    
    def log_str(self):
        return f'{self.mtime} {self.predicted_cross_time} {" ".join([str(c) for c in self.coeffs])} {" ".join([str(c) for c in self.roots])}\n'
    
    def log(self, filename = prediction_log_filename):
        try:
            with open(filename, "a") as f:
                f.write(self.log_str())
                f.flush()
        except:
            pass
        
        
def make_prediction():
    
    #data_h, data_time = read_last_points(measurement.datalog_file_name)
    rtc_storage.load()
    data_time, data_h = rtc_storage.get_window()
    
    for i in range(len(data_time)):
        print(data_h[i], data_time[i])
    
    res = approx_result()
    res.num_datapoints = len(data_h)
    res.mtime = time.time()
    
    for i in range(len(data_time)): #центруем уравнение 
        data_time[i] -= res.mtime
    
    if res.num_datapoints < config.max_datapoints:
        res.status = "few_data"
        res.recommended_sample_time = config.sampling_time_data_collection
    else:
        res.status = "ok"
        res.recommended_sample_time = config.sampling_time_normal
    
    if res.num_datapoints == 0:
        res.status = "empty"
        #res.log()
        return res
        
    #res.coeffs = polyfit2(data_time, data_h)
    res.coeffs = smart_polyfit(data_time, data_h)
    
    if min(data_h) < config.critical_distance:
        res.warning_status = "PZDC"
    
    if len(data_h) == 1:
        #res.log()
        return res
        
    res.roots = solve_poly2(res.coeffs, config.critical_distance)
    
    if len(res.roots) == 0:
        #res.log()
        return res
    
    if len(res.roots) == 1:
        res.predicted_cross_time = res.roots[0]

    if len(res.roots) == 2:
        res.predicted_cross_time = res.roots[1]
    
    if res.predicted_cross_time > 0:
        if res.predicted_cross_time < config.alarm_before_time:
            res.warning_status = "alarm"
            res.recommended_sample_time = config.sampling_time_fast
        elif res.predicted_cross_time < config.warning_before_time:
            res.warning_status = "warning"
            res.recommended_sample_time = config.sampling_time_fast
        else:
            res.warning_status = "ok"
    
    if min(data_h) < config.critical_distance:
        res.warning_status = "PZDC"
    
    if measurement.measurement_error_flag:
       res.recommended_sample_time = config.sampling_time_data_collection
       
    #res.log()
    return res
        
    
        
        
    
    
    
    
    
    