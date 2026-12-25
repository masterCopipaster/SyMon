from machine import ADC, Pin
import pins_cfg
import config

DIVIDER = 2

batPIN = pins_cfg.bat_pin
batADC = None

def init():
    global batADC, batPIN
    batADC = ADC(batPIN, atten = ADC.ATTN_11DB)
    batADC.width(ADC.WIDTH_12BIT)
    print("battery init on pin {} with divider {}".format(batPIN, DIVIDER))
    pass
    
def read_voltage():
    global batADC
    return batADC.read_uv() * DIVIDER / 1e6 

def battery_ok():
    return read_voltage() >= config.battery_warning_voltage