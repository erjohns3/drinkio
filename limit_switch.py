import threading
import pigpio
import time
import sys
import json
import signal
import math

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

def limit_switch(gpio, level, tick):
   print(gpio, level, tick)
#    pi.wave_tx_stop()
#    pi.wave_clear()

signal.signal(signal.SIGINT, signal_handler)

limit_pins = [20, 26, 19]

motor_enable_pins = [5, 23]
motor_dir_pins = [6, 24]
motor_pul_pins = [13, 25]

# motor = int(sys.argv[1])
# steps = int(sys.argv[2])
freq = 10

for motor in range(1):
    pi.set_mode(motor_enable_pins[motor], pigpio.OUTPUT)
    pi.set_mode(motor_pul_pins[motor], pigpio.OUTPUT)
    pi.set_mode(motor_dir_pins[motor], pigpio.OUTPUT)

    pi.set_mode(limit_pins[motor], pigpio.INPUT)
    pi.set_pull_up_down(limit_pins[motor], pigpio.PUD_UP)
    pi.callback(limit_pins[motor], pigpio.FALLING_EDGE, limit_switch)

# if steps >= 0:
#     pi.write(motor_dir_pins[motor], 0)
# else:
#     pi.write(motor_dir_pins[motor], 1)
#     steps = -steps

# pi.write(motor_enable_pins[motor], 0)
# time.sleep(0.25)

# pulses = []

# pulses.append(pigpio.pulse(0, 1<<motor_enable_pins[motor], 100000))

# for i in range(steps):
#     len = round((1000000 / freq) / 2)
#     pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[motor], len))
#     pulses.append(pigpio.pulse(1<<motor_pul_pins[motor], 0, len))

# pi.wave_add_generic(pulses)

# stepper_wave = pi.wave_create()
# pi.wave_send_once(stepper_wave)

# start_time = time.time()

# while pi.wave_tx_busy():
#     time.sleep(0.05)

# print(time.time() - start_time)

# time.sleep(0.25)

input('waiting...')

# pi.write(motor_enable_pins[motor], 1)

# while True:
#     input('Waiting...')

stop()

exit()
