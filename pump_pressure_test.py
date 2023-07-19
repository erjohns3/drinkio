import threading
import pigpio
import time
import sys
import json
import signal
import pathlib
import math
import board
import adafruit_mprls

i2c = board.I2C()
mpr = adafruit_mprls.MPRLS(i2c, psi_min=0, psi_max=25)

pi = pigpio.pi()

def stop():
    pi.write(ENABLE_PIN, 1)
    pi.wave_tx_stop()
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

ENABLE_PIN = 22
PUMP_PIN = 27
PUMP_FREQ = 400

freqs = [10, 20, 50, 100, 200, 300, 400]

pi.set_mode(PUMP_PIN, pigpio.OUTPUT)

pi.write(ENABLE_PIN, 0)

time.sleep(1)

for freq in freqs:

    flow_pulse = freq * 2
    pulse_len = round(1000000/freq/2)
    pi.wave_add_generic([
        pigpio.pulse(1<<PUMP_PIN, 0, pulse_len),
        pigpio.pulse(0, 1<<PUMP_PIN, pulse_len)
    ])
    pump_pulse = pi.wave_create()

    for x in range(5):
        
        pi.wave_chain([
            255, 0, 
            pump_pulse,
            255, 1, flow_pulse & 255, flow_pulse >> 8
        ])

        low = 100000
        high = -1
        diff = -1

        while pi.wave_tx_busy():
            curr = mpr.pressure
            if curr < low:
                low = curr
            if curr > high:
                high = curr
            if high - low > diff:
                diff = high - low
            time.sleep(0.01)

        print(f'{freq}, {math.floor(low)}, {math.floor(high)}, {math.floor(diff)}')

        time.sleep(1)

stop()

exit()
