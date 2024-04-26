import threading
import pigpio
import time
import sys
import json
import signal
import math
import asyncio

import pathlib

pi = pigpio.pi()

pi.wave_clear()

def stop():
    pi.wave_tx_stop()
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

def limit(gpio, level, tick):
    pi.wave_tx_stop()
    diff = pigpio.tickDiff(start_tick, tick)
    steps = diff / (delay*2)
    print(steps)
    exit()


signal.signal(signal.SIGINT, signal_handler)

limit_pins = [19, 20, 21]

motor_enable_pins = [17, 5]
motor_dir_pins = [27, 6]
motor_pul_pins = [22, 13]

motor_dir = [1, 0]

start_tick = 0

motor_cal = [1600/(2*math.pi), 800/(2*math.pi)] # steps/radian

motor = int(sys.argv[1])

print(f'motor: {motor}')

pi.set_mode(limit_pins[motor], pigpio.INPUT)

pi.set_mode(motor_enable_pins[motor], pigpio.OUTPUT)
pi.set_mode(motor_pul_pins[motor], pigpio.OUTPUT)
pi.set_mode(motor_dir_pins[motor], pigpio.OUTPUT)

pi.write(motor_enable_pins[motor], 0)
pi.write(motor_dir_pins[motor], motor_dir[motor])

pi.callback(limit_pins[motor], pigpio.EITHER_EDGE, limit)

time.sleep(0.1)

delay = round(60 * 500000 / motor_cal[motor])

pi.wave_add_generic([
    pigpio.pulse(0, 1<<motor_pul_pins[motor], delay),
    pigpio.pulse(1<<motor_pul_pins[motor], 0, delay)
])

stepper_wave = pi.wave_create()
start_tick = pi.get_current_tick()
pi.wave_send_repeat(stepper_wave)

while pi.wave_tx_busy():
    time.sleep(0.05)

stop()
