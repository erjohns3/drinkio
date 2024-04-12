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

frequency = int(sys.argv[1])

if frequency == 0:
    pi.write(ENABLE_PIN, 1)
    exit()
else:
    pi.write(DIR_PIN, 0)

pi.write(ENABLE_PIN, 0)

time.sleep(0.1)

while True:

    pi.wave_clear()

    pulse_len = round(1000000/(frequency*MICRO)/2)

    pi.wave_add_generic([
        pigpio.pulse(0, 1<<PUMP_PIN, pulse_len),
        pigpio.pulse(1<<PUMP_PIN, 0, pulse_len),
    ])

    pump_pulse = pi.wave_create()
    pi.wave_send_repeat(pump_pulse)

    print(f'frequency: {frequency}')

    time.sleep(1)

    frequency += 10

# time.sleep(0.1)

pi.wave_tx_stop()

stop()

exit()
    