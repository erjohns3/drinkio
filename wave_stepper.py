import threading
import pigpio
import time
import sys
import json
import signal
import pathlib

pi = pigpio.pi()

pi.wave_clear()

def stop():
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

ENABLE_PIN = 22
DIR_PIN = 27
STEP_PIN = 17

# ENABLE_PIN = 25
# DIR_PIN = 24
# STEP_PIN = 23

# STEPPER_FREQ = int(sys.argv[1])

steps = int(sys.argv[1])

if steps == 0:
    pi.write(ENABLE_PIN, 1)
    exit()

if steps >= 0:
    pi.write(DIR_PIN, 0)
else:
    pi.write(DIR_PIN, 1)
    steps = -steps

pi.set_mode(STEP_PIN, pigpio.OUTPUT)

print(f'steps: {steps}')

pulses = []

# freq = tick / sec

freq_low = 500
freq_high = 500
freq_accel = 10

steps_accel = min((freq_high - freq_low) / freq_accel, steps / 2)

freq = freq_low
for i in range(steps):
    len = round(1000000 / freq / 2)
    pulses.append(pigpio.pulse(0, 1<<STEP_PIN, len))
    pulses.append(pigpio.pulse(1<<STEP_PIN, 0, len))
    if i < steps_accel:
        freq = min(freq + freq_accel, freq_high)
    elif i > steps - steps_accel:
        freq = max(freq - freq_accel, freq_low)

pi.wave_add_generic(pulses)

# pulse_len = round(1000000 / STEPPER_FREQ / 2)
# pi.wave_add_generic([
#     pigpio.pulse(1<<STEP_PIN, 0, pulse_len),
#     pigpio.pulse(0, 1<<STEP_PIN, pulse_len)
# ])
stepper_wave = pi.wave_create()

pi.write(ENABLE_PIN, 0)

time.sleep(0.25)

pi.wave_send_once(stepper_wave)

# pi.wave_chain([
#     255, 0, 
#     stepper_pulse,
#     255, 1, steps & 255, steps >> 8
# ])

while pi.wave_tx_busy():
    time.sleep(0.1)

time.sleep(0.25)

pi.wave_tx_stop()

stop()

exit()
