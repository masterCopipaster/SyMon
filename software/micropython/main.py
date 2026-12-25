import time
import machine
import sound
import measurement
import os
import prediction
import battery
import esp
import esp32
import config
import rtc_storage


#if "logs" not in os.listdir():
#    os.mkdir("logs")

# Регистр USB_SERIAL_JTAG_FRAM_NUM_REG на ESP32-C3:
# Базовый адрес USB_SERIAL_JTAG = 0x60043000, смещение FRAM_NUM_REG = 0x0024
_USB_FRAM_NUM_REG = 0x60043024

def is_usb_connected():
    frames1 = machine.mem32[_USB_FRAM_NUM_REG] & 0x7FF 
    time.sleep_ms(3)
    frames2 = machine.mem32[_USB_FRAM_NUM_REG] & 0x7FF
    return frames1 != frames2

def smart_sleep(ms):
    if is_usb_connected():
        print("USB connected not going deepsleep")
        time.sleep_ms(ms)
    else:
        machine.deepsleep(ms)

def log_status(filename, status_dict, sep=" "):
    keys = sorted(status_dict.keys())
    
    # Проверяем, пустой ли файл или его ещё нет
    try:
        is_empty = (os.stat(filename)[6] == 0)
    except OSError:
        is_empty = True

    try:
        with open(filename, "a") as f:
            if is_empty:
                f.write(sep.join(keys) + "\n")
            values = [str(status_dict[k]) for k in keys]
            f.write(sep.join(values) + "\n")
    except:
        print(f"cannot open {filename}")
        pass


# 1. Читаем температуру кристалла сразу при старте (пока чип холодный после сна)
usb = is_usb_connected()
temp_c = rtc_storage.update_temperature(alpha=config.temp_filtering_alpha, is_usb=usb)

# 2. Точная скорость звука в воздухе (м/с -> см/мкс) при текущей температуре
# v (м/с) = 331.3 + 0.606 * T
sound_speed_cm_us = (331.3 + 0.606 * temp_c) / 10000.0    

if config.use_temp_correction:
    measurement.speed_of_sound = sound_speed_cm_us #обновляем корректировку 
    
battery.init()
battery.read_voltage() #мерим вхолостую первый раз


system_status = {}

if machine.reset_cause() != machine.DEEPSLEEP_RESET:
    sound.line_take()
    sound.play_sequence(sound.sound_div + sound.PIANO_RIFF_8_17)
    sound.line_release()

while 1:
    system_status["battery_voltage"] = battery.read_voltage()
    system_status["battery_warning"] = not battery.battery_ok()
    
    system_status["temp_c"] = temp_c
    
    current_distance = measurement.log_datapoint(use_lightsleep = not is_usb_connected())
    print(current_distance)
    system_status["sensor_warning"] = measurement.measurement_error_flag
    
    pred_res = prediction.make_prediction()
    pred_res.log()
    print(pred_res)
    
    system_status["flood_warning"] = pred_res.warning_status
    system_status["state_silent"] = ( not system_status["battery_warning"] and
        not system_status["sensor_warning"] and
        system_status["flood_warning"] == "ok" and
        pred_res.status == "ok" )
    
    system_status["time"] = time.time()
    print(system_status)
    
    sound_seq = (
        (sound.MARIO_MELODY + sound.sound_div) + 
        (([["tone", 300, 1000]] + sound.sound_div) * round(current_distance / 10)) +
        (sound.MARIO_GAME_OVER + sound.sound_div if system_status["sensor_warning"] else [] ) +
        (sound.BATAREYKA_MELODY + sound.sound_div if system_status["battery_warning"] else [] ) +
        (sound.IMPERIAL_MARCH + sound.sound_div if pred_res.warning_status == "warning" else [] ) +
        (sound.alarm_sound + sound.sound_div if pred_res.warning_status == "alarm" else [] ) +
        (sound.FROLIC_MELODY + sound.sound_div if pred_res.warning_status == "PZDC" else [] ) +
        (sound.VICTORY_FANFARE if system_status["state_silent"] else [])
        )
     
    last_notify_time = rtc_storage.get_last_alert_time()
        
    if ((time.time() - rtc_storage.get_last_alert_time()) > config.silent_mode_notify_period) or not (system_status["state_silent"]) :
        print(sound_seq)
        sound.line_take()
        sound.play_sequence(sound_seq)
        sound.line_release()
        rtc_storage.set_last_alert_time(time.time()) #врремя последнего оповещения
    else:
        print("staying silent")
    
    log_status("system_log.txt", system_status)
    
    #time.sleep(pred_res.recommended_sample_time)
    smart_sleep(pred_res.recommended_sample_time * 1000)



