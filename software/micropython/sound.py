import time
import machine
import esp32
import pins_cfg

sound_pin = machine.Pin(pins_cfg.sound_pin)
takeline = machine.Pin(pins_cfg.takeline_pin, mode=machine.Pin.OUT, pull=None)
sound_pwm = None

SWEEP_TIMESTEP = 15

# Define a tone function that takes as input a Pin object representing the buzzer, a frequency in Hz, and a duration in milliseconds
def tone(_pin, frequency, duration):
    pin = machine.PWM(_pin)
    pin.freq(frequency) # Set the frequency
    pin.duty(512) # Set the duty cycle
    time.sleep_ms(duration) # Pause for the duration in milliseconds
    pin.duty(0) # Set the duty cycle to 0 to stop the tone
    pin.deinit()
    
 
def line_take():
    global sound_pwm
    takeline.on()
    sound_pwm = machine.PWM(sound_pin)
    sound_pwm.duty(0)
    
def line_release():
    sound_pwm.deinit()
    takeline.off()
    
def play_sequence(seq):
    global sound_pwm
    for elem in seq:
        name = elem[0]
        duration = elem[1]
        if name == "tone":
            sound_pwm.freq(elem[2])
            if len(elem) == 4:
                sound_pwm.duty(elem[3])
            else:
                sound_pwm.duty(512)
            time.sleep_ms(duration)
        elif name == "mute":
            sound_pwm.duty(0)
            time.sleep_ms(duration)
        elif name == "sweep":
            fstart = elem[2]
            fend = elem[3]
            playtime = 0
            freq = fstart
            fstep = (fend - fstart) / (duration / SWEEP_TIMESTEP) 
            
            if len(elem) == 5:
                sound_pwm.duty(elem[4])
            else:
                sound_pwm.duty(512)
                
            while playtime < duration:
                sound_pwm.freq(int(round(freq)))
                freq += fstep
                playtime += SWEEP_TIMESTEP
                time.sleep_ms(SWEEP_TIMESTEP)
        else:
            print("unknown sound type")
                
    sound_pwm.duty(0)
  
import _thread 

done_lock = _thread.allocate_lock()

def start_sequence_async_worker(seq, linecontrol):
    try:
        if linecontrol:
            line_take()
            
        play_sequence(seq)
        
        if linecontrol:
            line_release()
    finally:
        done_lock.release()  # Гарантированно отпускаем при выходе

def play_sequence_async(seq, linecontrol = False):
    done_lock.acquire()
    _thread.start_new_thread(start_sequence_async_worker, (seq, linecontrol, ))
    
def join_sound_thread():
    done_lock.acquire()
    done_lock.release()
    
alarm_sound = [["sweep", 300, 500, 1000], ["sweep", 300, 1000, 500], 
        ["sweep", 300, 500, 1000], ["sweep", 300, 1000, 500],
        ["sweep", 300, 500, 1000], ["sweep", 300, 1000, 500]]

warning_sound = [["tone", 300, 440], ["mute", 500], ["tone", 300, 440], ["mute", 500], ["tone", 300, 440]]
    
sensor_warning_sound = [["tone", 300, 800], ["mute", 500], ["tone", 300, 800], ["mute", 500], ["tone", 300, 800]]
battery_warning_sound = [["tone", 300, 1000], ["mute", 500], ["tone", 300, 1000], ["mute", 500], ["tone", 300, 1000]]

hello_sound = [["mute", 500], ["tone", 300, 400], ["mute", 300], ["tone", 300, 400]]
ok_sound = [["tone", 300, 500], ["mute", 300], ["tone", 300, 500]]
sound_div = [["mute", 500]]

FROLIC_MELODY = [
    # Вступление тубы ("бум-па-бам!")
    ["tone", 140, 147, 130], ["mute", 30],
    ["tone", 140, 185, 150], ["mute", 30],
    ["tone", 280, 247, 180], ["mute", 90],

    # Такт 1: туба + тихая флейта на фоне (duty 120)
    ["tone", 180, 247, 160], ["mute", 55],
    ["tone", 180, 247, 160], ["mute", 55],
    ["tone", 180, 247, 160], ["mute", 55],
    ["tone", 180, 247, 160], ["mute", 55],
    ["tone", 210, 233, 150], ["mute", 20],
    ["tone", 210, 220, 140], ["mute", 20],
    ["tone", 260, 208, 130], ["mute", 30],
    ["tone", 75, 1319, 120], ["tone", 75, 1480, 140], ["tone", 110, 1319, 90], ["mute", 40],

    # Такт 2: переваливающаяся туба с акцентами
    ["tone", 220, 247, 180], ["mute", 30],
    ["tone", 220, 208, 130], ["mute", 30],
    ["tone", 220, 220, 150], ["mute", 30],
    ["tone", 220, 208, 130], ["mute", 30],
    ["tone", 220, 220, 150], ["mute", 30],
    ["tone", 260, 233, 170], ["mute", 30],
    ["tone", 75, 1175, 120], ["tone", 75, 1319, 140], ["tone", 110, 1175, 90], ["mute", 40],

    # Такт 3: туба с глубоким басом F#3 и высоким тремоло
    ["tone", 180, 247, 160], ["mute", 55],
    ["tone", 180, 247, 160], ["mute", 55],
    ["tone", 180, 247, 160], ["mute", 55],
    ["tone", 180, 247, 160], ["mute", 55],
    ["tone", 240, 185, 120], ["mute", 30],
    ["tone", 240, 220, 150], ["mute", 30],
    ["tone", 360, 247, 190], ["mute", 40],
    ["tone", 70, 1480, 130], ["tone", 70, 1568, 150], ["tone", 70, 1480, 120], ["tone", 90, 1319, 80], ["mute", 50],

    # Такт 4 (кульминация): спуск тубы
    ["tone", 180, 220, 160], ["mute", 55],
    ["tone", 180, 220, 160], ["mute", 55],
    ["tone", 180, 220, 160], ["mute", 55],
    ["tone", 180, 220, 160], ["mute", 55],
    ["tone", 210, 208, 140], ["mute", 20],
    ["tone", 210, 196, 130], ["mute", 20],
    ["tone", 260, 185, 120], ["mute", 30],
    ["tone", 75, 1047, 120], ["tone", 75, 1175, 140], ["tone", 110, 1047, 90], ["mute", 40],

    # Такт 5: раскачка перед финалом
    ["tone", 220, 220, 170], ["mute", 30],
    ["tone", 220, 185, 120], ["mute", 30],
    ["tone", 220, 196, 140], ["mute", 30],
    ["tone", 220, 185, 120], ["mute", 30],
    ["tone", 220, 196, 140], ["mute", 30],
    ["tone", 260, 208, 160], ["mute", 30],
    ["tone", 75, 988, 120], ["tone", 75, 1175, 140], ["tone", 110, 988, 90], ["mute", 40],

    # Финальная фраза + высокий "дзынь!" с затуханием
    ["tone", 200, 196, 150], ["mute", 50],
    ["tone", 200, 196, 150], ["mute", 50],
    ["tone", 310, 294, 210], ["mute", 25],
    ["tone", 310, 262, 190], ["mute", 25],
    ["tone", 310, 247, 180], ["mute", 25],
    ["tone", 360, 196, 140], ["mute", 60],

    ["tone", 250, 262, 180], ["mute", 20],
    ["tone", 250, 294, 200], ["mute", 20],
    ["tone", 310, 247, 170], ["mute", 20],
    ["tone", 420, 196, 140], ["mute", 30],
    ["tone", 70, 784, 150], ["tone", 70, 988, 220], ["tone", 70, 1175, 300], ["tone", 260, 1568, 120]
]

IMPERIAL_MARCH = [
    ["tone", 420, 196, 125], ["mute", 60],
    ["tone", 420, 196, 125], ["mute", 60],
    ["tone", 420, 196, 125], ["mute", 60],
    ["tone", 310, 156, 100], ["mute", 30],
    ["tone", 130, 233, 190], ["mute", 20],
    ["tone", 420, 196, 125], ["mute", 60],
    ["tone", 310, 156, 100], ["mute", 30],
    ["tone", 130, 233, 190], ["mute", 20],
    ["tone", 450, 196, 140],
    ["tone", 450, 196, 60], ["mute", 100],

    ["tone", 420, 294, 280], ["mute", 60],
    ["tone", 420, 294, 280], ["mute", 60],
    ["tone", 420, 294, 280], ["mute", 60],
    ["tone", 310, 311, 340], ["mute", 30],
    ["tone", 130, 233, 190], ["mute", 20],
    ["tone", 420, 185, 115], ["mute", 60],
    ["tone", 310, 156, 100], ["mute", 30],
    ["tone", 130, 233, 190], ["mute", 20],
    ["tone", 450, 196, 140],
    ["tone", 450, 196, 55]
]

VICTORY_FANFARE = [
    ["tone", 130, 523, 250], ["mute", 35],
    ["tone", 130, 523, 250], ["mute", 35],
    ["tone", 130, 523, 250], ["mute", 35],
    ["tone", 360, 523, 350], ["mute", 45],

    ["tone", 360, 415, 220], ["mute", 45],
    ["tone", 360, 466, 250], ["mute", 45],

    ["tone", 240, 523, 380], ["mute", 30],
    ["tone", 130, 466, 280], ["mute", 25],

    # Финальная нота с затуханием: 512 -> 250 -> 95 -> 30
    ["tone", 350, 523, 512],
    ["tone", 250, 523, 250],
    ["tone", 200, 523, 95],
    ["tone", 180, 523, 30]
] 

MARIO_MELODY = [
    # Знаменитое вступление: E5 E5 E5 C5 E5 G5 G4
    ["tone", 110, 659, 450], ["mute", 40],
    ["tone", 110, 659, 450], ["mute", 150],
    ["tone", 110, 659, 450], ["mute", 150],
    ["tone", 110, 523, 380], ["mute", 40],
    ["tone", 110, 659, 450], ["mute", 150],
    ["tone", 220, 784, 512], ["mute", 260],
    ["tone", 220, 392, 180], ["mute", 260],  # Глубокий бас G4

    # Основная фраза 1: C5 G4 E4 A4 B4 Bb4 A4
    ["tone", 220, 523, 420], ["mute", 150],
    ["tone", 220, 392, 200], ["mute", 150],
    ["tone", 220, 330, 180], ["mute", 150],
    ["tone", 150, 440, 320], ["mute", 70],
    ["tone", 150, 494, 350], ["mute", 70],
    ["tone", 110, 466, 300], ["mute", 40],
    ["tone", 220, 440, 320], ["mute", 110],

    # Триоль и восходящий ход: G4 E5 G5 A5 F5 G5 E5 C5 D5 B4
    ["tone", 140, 392, 220], ["mute", 30],
    ["tone", 140, 659, 450], ["mute", 30],
    ["tone", 140, 784, 512], ["mute", 30],
    ["tone", 220, 880, 512], ["mute", 90],
    ["tone", 110, 698, 420], ["mute", 40],
    ["tone", 110, 784, 480], ["mute", 120],
    ["tone", 180, 659, 450], ["mute", 90],
    ["tone", 110, 523, 380], ["mute", 40],
    ["tone", 110, 587, 400], ["mute", 40],
    ["tone", 220, 494, 350], ["mute", 180],

    # Бонус: звук подбора монетки в конце (B5 -> E6 с затуханием)
    ["tone", 80,  988,  450],
    ["tone", 260, 1319, 512],
    ["tone", 160, 1319, 140]
]

MARIO_GAME_OVER = [
    # Первое нисходящее "бум-бам-бам": C5 -> G4 -> E4
    ["tone", 160, 523, 420], ["mute", 160],
    ["tone", 160, 392, 320], ["mute", 160],
    ["tone", 260, 330, 260], ["mute", 70],

    # Грустная триоль: A4 -> B4 -> A4
    ["tone", 145, 440, 380], ["mute", 20],
    ["tone", 145, 494, 420], ["mute", 20],
    ["tone", 145, 440, 380], ["mute", 30],

    # Протяжное завершение: Ab4 -> Bb4 -> Ab4 -> G4 -> F4 -> G4 (с затуханием)
    ["tone", 220, 415, 340], ["mute", 25],
    ["tone", 220, 466, 380], ["mute", 25],
    ["tone", 220, 415, 340], ["mute", 40],

    # Финальный "вздох" с падением громкости и тембра
    ["tone", 180, 392, 280],
    ["tone", 180, 349, 200],
    ["tone", 320, 392, 130],
    ["tone", 250, 392, 50]
]

BATAREYKA_MELODY = [
    # Вступление — размеренный гитарный бой Em -> D -> C -> H7 (щипок струн: duty 180 -> 80)
    ["tone", 240, 330, 180], ["tone", 190, 330, 80], ["mute", 40],   # E4 (Em)
    ["tone", 240, 294, 180], ["tone", 190, 294, 80], ["mute", 40],   # D4 (D)
    ["tone", 240, 262, 180], ["tone", 190, 262, 80], ["mute", 40],   # C4 (C)
    ["tone", 320, 247, 200], ["tone", 270, 247, 70], ["mute", 160],  # B3 (H7)

    # Припев: "О-о-о-и-я-и-ё!" (E4 - G4 - F#4 - E4 - D4)
    ["tone", 430, 330, 380], ["mute", 40],   # О-о-о (E4)
    ["tone", 215, 392, 420], ["mute", 30],   # и (G4)
    ["tone", 215, 370, 400], ["mute", 30],   # я (F#4)
    ["tone", 215, 330, 380], ["mute", 30],   # и (E4)
    ["tone", 560, 294, 420], ["tone", 300, 294, 160], ["mute", 110], # ё-о! (D4 с затуханием)

    # "Ба-та-рей-ка!" (D4 - D4 - E4 - D4 - C4)
    ["tone", 200, 294, 360], ["mute", 35],   # Ба (D4)
    ["tone", 200, 294, 360], ["mute", 35],   # та (D4)
    ["tone", 380, 330, 450], ["mute", 35],   # рей (E4)
    ["tone", 215, 294, 380], ["mute", 30],   # ка (D4)
    ["tone", 560, 262, 420], ["tone", 300, 262, 140], ["mute", 120], # а! (C4)

    # Вторая строка: "О-о-о-и-я-и-ё!" (C4 - E4 - D4 - C4 - B3)
    ["tone", 430, 262, 360], ["mute", 40],   # О-о-о (C4)
    ["tone", 215, 330, 420], ["mute", 30],   # и (E4)
    ["tone", 215, 294, 390], ["mute", 30],   # я (D4)
    ["tone", 215, 262, 360], ["mute", 30],   # и (C4)
    ["tone", 560, 247, 400], ["tone", 300, 247, 150], ["mute", 110], # ё-о! (B3)

    # Финальное "Ба-та-рей-ка!" (B3 - B3 - C4 - B3 - E4)
    ["tone", 200, 247, 340], ["mute", 35],   # Ба (B3)
    ["tone", 200, 247, 340], ["mute", 35],   # та (B3)
    ["tone", 380, 262, 420], ["mute", 35],   # рей (C4)
    ["tone", 215, 247, 360], ["mute", 30],   # ка (B3)
    # Тянущийся финальный аккорд Em с плавным затуханием струны:
    ["tone", 470, 330, 512],
    ["tone", 340, 330, 240],
    ["tone", 300, 330, 100],
    ["tone", 270, 330, 35]
]

# Каждая нота начинается с 15-мс "удара молоточка" (2-я гармоника + duty 512)
PIANO_RIFF_8_17 = [
    # 0:08 — Вступление риффа: низкие G2-B2-D3 -> высокие E4-D4 -> низкие B2-G2
    ["tone", 15, 196, 512], ["tone", 147, 98,  170], ["mute", 98],   # G2
    ["tone", 15, 247, 512], ["tone", 147, 123, 180], ["mute", 98],   # B2
    ["tone", 15, 294, 512], ["tone", 147, 147, 190], ["mute", 98],   # D3
    ["tone", 15, 659, 512], ["tone", 220, 330, 340], ["mute", 125],  # E4 (акцент)
    ["tone", 15, 587, 512], ["tone", 147, 294, 300], ["mute", 98],   # D4
    ["tone", 15, 247, 512], ["tone", 147, 123, 180], ["mute", 98],   # B2
    ["tone", 15, 196, 512], ["tone", 255, 98,  170], ["tone", 145, 98, 75], ["mute", 160],  # G2

    # 0:10 — Вторая фраза: G2-Bb2-B2 -> D4 -> B2-A2-G2
    ["tone", 15, 196, 512], ["tone", 147, 98,  170], ["mute", 98],   # G2
    ["tone", 14, 233, 512], ["tone", 131, 117, 175], ["mute", 72],   # Bb2
    ["tone", 15, 247, 512], ["tone", 147, 123, 185], ["mute", 98],   # B2
    ["tone", 15, 587, 512], ["tone", 220, 294, 340], ["mute", 125],  # D4 (акцент)
    ["tone", 15, 247, 512], ["tone", 147, 123, 185], ["mute", 98],   # B2
    ["tone", 15, 220, 512], ["tone", 147, 110, 175], ["mute", 98],   # A2
    ["tone", 15, 196, 512], ["tone", 255, 98,  170], ["tone", 145, 98, 75], ["mute", 160],  # G2

    # 0:12.5 — Субдоминанта: бас C3 -> высокий каскад E4-G4-A4-G4-E4 -> бас C3
    ["tone", 15, 262, 512], ["tone", 147, 131, 185], ["mute", 98],   # C3
    ["tone", 15, 659, 512], ["tone", 147, 330, 310], ["mute", 98],   # E4
    ["tone", 15, 784, 512], ["tone", 147, 392, 340], ["mute", 98],   # G4
    ["tone", 15, 880, 512], ["tone", 220, 440, 380], ["mute", 125],  # A4 (пик)
    ["tone", 15, 784, 512], ["tone", 147, 392, 320], ["mute", 98],   # G4
    ["tone", 15, 659, 512], ["tone", 147, 330, 290], ["mute", 98],   # E4
    ["tone", 15, 262, 512], ["tone", 255, 131, 180], ["tone", 145, 131, 80], ["mute", 160],  # C3

    # 0:15 — Завершение квадрата: бас D3 -> высокие F#4-A4-G4-E4-D4 -> финальный бас G2
    ["tone", 15, 294, 512], ["tone", 147, 147, 195], ["mute", 98],   # D3
    ["tone", 15, 740, 512], ["tone", 147, 370, 320], ["mute", 98],   # F#4
    ["tone", 15, 880, 512], ["tone", 220, 440, 360], ["mute", 125],  # A4
    ["tone", 15, 784, 512], ["tone", 147, 392, 330], ["mute", 98],   # G4
    ["tone", 15, 659, 512], ["tone", 147, 330, 300], ["mute", 98],   # E4
    ["tone", 15, 587, 512], ["tone", 165, 294, 290], ["mute", 108],  # D4
    # Финальный басовый аккорд фортепиано с глубоким затуханием
    ["tone", 18, 196, 512],
    ["tone", 322, 98, 200],
    ["tone", 252, 98, 110],
    ["tone", 235, 98, 45]
]
# Спасибо GEMINI за концерт))
            
    
    
    
    
    
