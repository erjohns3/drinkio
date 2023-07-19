import threading
import pigpio
import time
import sys
import json
import signal
import pathlib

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
DIR_PIN = 4
PUMP_FREQ = int(sys.argv[1])

flow_pulse = int(sys.argv[2])

if PUMP_FREQ == 0:
    pi.write(ENABLE_PIN, 1)
    exit()

pi.set_mode(PUMP_PIN, pigpio.OUTPUT)

print(f'flow pulse: {flow_pulse}')

pulse_len = round(1000000/PUMP_FREQ/2)
pi.wave_add_generic([
    pigpio.pulse(1<<PUMP_PIN, 0, pulse_len),
    pigpio.pulse(0, 1<<PUMP_PIN, pulse_len)
])
pump_pulse = pi.wave_create()

pi.write(ENABLE_PIN, 0)
pi.write(DIR_PIN, 1)

time.sleep(0.5)

pi.wave_chain([
    255, 0, 
    pump_pulse,
    255, 1, flow_pulse & 255, flow_pulse >> 8
])

while pi.wave_tx_busy():
    time.sleep(0.1)

time.sleep(0.5)

pi.wave_tx_stop()

stop()

exit()
