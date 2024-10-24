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
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

ENABLE_PIN = 22
PUMP_PIN = 27
PUMP_FREQ = 400
PUMP_RATE = 0.00095239697
TUBE_VOLUME = 0.581

PAN_PIN = 12
PAN_SPEED = 500
TILT_PIN = 13
TILT_UP = 1200
TILT_DOWN = 1500
TILT_SPEED = 300
SERVO_PERIOD = 0.02
FLOW_PERIOD = 0.25

tilt_curr = TILT_UP

pi.set_mode(PUMP_PIN, pigpio.OUTPUT)
pi.set_mode(TILT_PIN, pigpio.OUTPUT)

flow_pulse = int(sys.argv[1])

print(f'flow pulse: {flow_pulse}')

pulse_len = round(1000000/PUMP_FREQ/2)
pi.wave_add_generic([
    pigpio.pulse(1<<PUMP_PIN, 0, pulse_len),
    pigpio.pulse(0, 1<<PUMP_PIN, pulse_len)
])
pump_pulse = pi.wave_create()

pi.write(ENABLE_PIN, 0)

time.sleep(1)

pump_rises = int(sys.argv[1])

while tilt_curr != TILT_DOWN:
    tilt_curr = min(tilt_curr + (TILT_SPEED * SERVO_PERIOD), TILT_DOWN)
    pi.set_servo_pulsewidth(TILT_PIN, int(tilt_curr))
    time.sleep(SERVO_PERIOD)

dirty = True
flow_ticks = 0

pi.wave_chain([
    255, 0, 
    pump_pulse,
    255, 1, pump_rises & 255, pump_rises >> 8
])

while pi.wave_tx_busy():
    time.sleep(FLOW_PERIOD)

pi.wave_tx_stop()

while tilt_curr != TILT_UP:
    tilt_curr = max(tilt_curr - (TILT_SPEED * SERVO_PERIOD), TILT_UP)
    pi.set_servo_pulsewidth(TILT_PIN, int(tilt_curr))
    time.sleep(SERVO_PERIOD)

print("tilt up done", flush=True)

pi.wave_chain([
    255, 0, 
    pump_pulse,
    255, 3
])

time.sleep(10)
pi.wave_tx_stop()

stop()

exit()
