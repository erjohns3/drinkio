import threading
import pigpio
import time
import sys
import json
import signal
import pathlib

pi = pigpio.pi()

def stop():
    pi.set_PWM_dutycycle(PUMP_PIN, 0)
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

print(f'flow pulse')

pi.set_mode(PUMP_PIN, pigpio.OUTPUT)
pi.set_PWM_frequency(PUMP_PIN, 100)

pi.write(ENABLE_PIN, 0)

time.sleep(1)

pi.set_PWM_dutycycle(PUMP_PIN, 50)

time.sleep(5)

stop()

exit()
