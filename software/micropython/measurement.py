import rtc_storage
import pins_cfg
import time
import hcsr04 
import config
import machine
import os

sensor = hcsr04.HCSR04(trigger_pin=pins_cfg.trigger_pin, echo_pin=pins_cfg.echo_pin)
measurement_error_flag = False
datalog_file_name = "data_log.txt"
datalog_was_reset = False
speed_of_sound = None

def measure_group():
    global measurement_error_flag, speed_of_sound
    arr = []
    for i in range(config.in_group_measurements_n):
        if speed_of_sound:
            arr.append(sensor.distance_cm(speed_of_sound))
        else:
            arr.append(sensor.distance_cm())
            
        time.sleep_ms(config.in_group_delay_ms)
    
    distance = sum(arr) / len(arr)
    
    if distance == hcsr04.MAX_RANGE_IN_CM or distance < 0:
        measurement_error_flag = True
        print("ERROR: sensor out of range, check connection")
    
    return distance

def measure_datapoint(use_lightsleep = False):
    global measurement_error_flag, speed_of_sound
    measurement_error_flag = False
    arr = [measure_group(),]
    
    if speed_of_sound:
        print(f"measuring with speed of sound {speed_of_sound} cm/us")
    else:
        print(f"measuring with default speed of sound")
    
    for i in range(config.num_groups - 1):
        if use_lightsleep:
            machine.lightsleep(config.inter_group_delay_ms)
        else:
            time.sleep_ms(config.inter_group_delay_ms)
        arr.append(measure_group())
        
    distance = sorted(arr)[len(arr) // 2]
    
    return distance
    
  
def log_datapoint(use_lightsleep = False):
    global measurement_error_flag
    mtime = time.time()
    distance = measure_datapoint(use_lightsleep)
    rtc_storage.push_measurement(mtime, distance)
    try:
        if not measurement_error_flag:
            with open(datalog_file_name, "a") as f:
                f.write("{:.2f} {}\n".format(distance, mtime))
                f.flush()
    except:
        pass
    return distance
    
    


    
    