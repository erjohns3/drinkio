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

MICRO = 128

ENABLE_PIN = 23
DIR_PIN = 24
PUMP_PIN = 25

pi.set_mode(ENABLE_PIN, pigpio.OUTPUT)
pi.set_mode(DIR_PIN, pigpio.OUTPUT)
pi.set_mode(PUMP_PIN, pigpio.OUTPUT)

PUMP_FREQ = int(sys.argv[1])
steps = float(sys.argv[2])

if PUMP_FREQ == 0 or steps == 0:
    pi.write(ENABLE_PIN, 1)
    exit()
elif steps > 0:
    pi.write(DIR_PIN, 1)
else:
    pi.write(DIR_PIN, 0)

steps = abs(steps)

pi.write(ENABLE_PIN, 0)

pi.wave_clear()

pulses = []
pulse_len = round(1000000/(PUMP_FREQ*MICRO)/2)

microsteps = round(steps * MICRO)

for i in range(microsteps):
    pulses.append(pigpio.pulse(0, 1<<PUMP_PIN, pulse_len))
    pulses.append(pigpio.pulse(1<<PUMP_PIN, 0, pulse_len))
pi.wave_add_generic(pulses)

pump_pulse = pi.wave_create()

microsteps_total = 0

time.sleep(0.1)

while not input():

    pi.wave_send_once(pump_pulse)

    while pi.wave_tx_busy():
        time.sleep(0.1)

    microsteps_total += microsteps

    print(f'percentage: {round(microsteps_total/128/66.6667*100)}, steps: {microsteps_total/128}, microsteps: {microsteps_total}')

# time.sleep(0.1)

pi.wave_tx_stop()

stop()

exit()
    