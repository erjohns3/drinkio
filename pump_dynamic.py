import threading
import pigpio
import time
import sys
import json
import signal
import pathlib

pi = pigpio.pi()

def stop():
    # pi.write(ENABLE_PIN, 1)
    pi.wave_tx_stop()
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

ENABLE_PIN = 23
DIR_PIN = 24
PUMP_PIN = 25

frequency = int(sys.argv[1])
steps = int(sys.argv[2])

if frequency == 0 or steps == 0:
    pi.write(ENABLE_PIN, 1)
    exit()
elif steps > 0:
    pi.write(DIR_PIN, 1)
else:
    pi.write(DIR_PIN, 0)

steps = abs(steps)

pi.set_mode(PUMP_PIN, pigpio.OUTPUT)

print(f'flow pulse: {steps}')


pump_lut = [
    (0.00, 0.000),
    (0.05, 0.046),
    (0.10, 0.106),
    (0.15, 0.152),
    (0.20, 0.185),
    (0.25, 0.199),
    (0.30, 0.206),
    (0.35, 0.212),
    (0.40, 0.218),
    (0.45, 0.258),
    (0.50, 0.311),
    (0.55, 0.364),
    (0.60, 0.437),
    (0.65, 0.497),
    (0.70, 0.563),
    (0.75, 0.636),
    (0.80, 0.722),
    (0.85, 0.781),
    (0.90, 0.861),
    (0.95, 0.947),
    (1.00, 1.000),
]

pump_lut = [
    (0.00, 0.000),
    (0.15, 0.152),
    (0.20, 0.185),
    (0.25, 0.199),
    (0.30, 0.206),
    (0.35, 0.212),
    (0.40, 0.218),
    (1.00, 1.000),
]

roller_time = 1 / frequency * 200 / 3

MICRO = 16

microsteps_roller = MICRO * 200 / 3

microsteps = [0] * round(microsteps_roller)

step = 0

for i in range(len(pump_lut)-1):
    volume_diff = pump_lut[i+1][1] - pump_lut[i][1]
    step_next = round(pump_lut[i+1][0] * microsteps_roller)
    step_diff = (pump_lut[i+1][0] - pump_lut[i][0]) * microsteps_roller
    delay = volume_diff / step_diff * roller_time
    pulse_len = max(2, round(delay * 1000000))
    print(pulse_len)
    while step < step_next:
        microsteps[step] = pulse_len
        step += 1

# print(microsteps)

pi.wave_clear()

pulses = []

for step in range(len(microsteps)):
    pulse_len = microsteps[step]
    pulses.append(pigpio.pulse(0, 1<<PUMP_PIN, 3))
    pulses.append(pigpio.pulse(1<<PUMP_PIN, 0, pulse_len-3))
pi.wave_add_generic(pulses)

roller_wave = pi.wave_create()

pi.write(ENABLE_PIN, 0)

time.sleep(0.1)

rollers = round(steps / 200 * 3)

print(rollers)

pi.wave_chain([
    255, 0, 
    roller_wave,
    255, 1, rollers & 255, rollers >> 8
])

while pi.wave_tx_busy():
    time.sleep(0.1)

# time.sleep(0.1)

pi.wave_tx_stop()

stop()

exit()
    