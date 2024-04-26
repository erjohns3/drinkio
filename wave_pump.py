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

PULSE_LEN = 10

MICRO = 16

ENABLE_PIN = 23
DIR_PIN = 24
PUMP_PIN = 25

pi.set_mode(ENABLE_PIN, pigpio.OUTPUT)
pi.set_mode(DIR_PIN, pigpio.OUTPUT)
pi.set_mode(PUMP_PIN, pigpio.OUTPUT)

frequency = int(sys.argv[1])
steps = int(sys.argv[2])

print(f'steps: {steps}, frequency: {frequency}')

if frequency == 0 or steps == 0:
    pi.write(ENABLE_PIN, 1)
    exit()

pi.wave_clear()

pulses = [pigpio.pulse(0, 1<<ENABLE_PIN, 1000)]

if steps > 0:
    pulses.append(pigpio.pulse(1<<DIR_PIN, 0, 10000))
else:
    pulses.append(pigpio.pulse(0, 1<<DIR_PIN, 10000))

pi.wave_add_generic(pulses)
setup_wave = pi.wave_create()

pulses = []

steps = abs(steps)

microstep_period = round(1000000/(frequency*MICRO)/2)

for i in range(MICRO):
    pulses.append(pigpio.pulse(0, 1<<PUMP_PIN, microstep_period))
    pulses.append(pigpio.pulse(1<<PUMP_PIN, 0, microstep_period))
pi.wave_add_generic(pulses)

step_wave = pi.wave_create()

pi.wave_chain([
    setup_wave,
    255, 0,
    step_wave,
    255, 1, steps & 255, steps >> 8
])

while pi.wave_tx_busy():
    time.sleep(0.1)

pi.wave_tx_stop()

stop()

exit()
    