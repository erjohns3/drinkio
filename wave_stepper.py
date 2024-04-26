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

signal.signal(signal.SIGINT, signal_handler)

# motor_enable_pins = [22, 5, 23]
# motor_dir_pins = [27, 6, 24]
# motor_pul_pins = [17, 13, 25]

# motor_enable_pins = [22, 23]
# motor_dir_pins = [27, 24]
# motor_pul_pins = [17, 25]

motor_enable_pins = [5, 23]
motor_dir_pins = [6, 24]
motor_pul_pins = [13, 25]

# motor_inch = [1, 109.5] # [step_total/radian, step_total/inch]
# motor_meter = [1, 4312] # [step_total/radian, step_total/meter]
motor_cal = [6400/(2*math.pi), 6400/(2*math.pi)] # steps/radian

motor_backlash = [0, 0] # [extra step_total, extra step_total]


max_acc = [0.5, 1]
max_vel = [2, 2]
for motor in range(2):
    max_vel[motor] *= motor_cal[motor]
    max_acc[motor] *= motor_cal[motor]

min_vel = [10, 10]

motor = int(sys.argv[1])
steps = int(sys.argv[2])

print(f'motor: {motor}, steps: {steps}')

pi.set_mode(motor_enable_pins[motor], pigpio.OUTPUT)
pi.set_mode(motor_pul_pins[motor], pigpio.OUTPUT)
pi.set_mode(motor_dir_pins[motor], pigpio.OUTPUT)

if steps == 0:
    pi.write(motor_enable_pins[motor], 1)
    exit()

# if steps >= 0:
#     pi.write(motor_dir_pins[motor], 0)
# else:
#     pi.write(motor_dir_pins[motor], 1)
#     steps = -steps

# pi.write(motor_enable_pins[motor], 0)
# time.sleep(0.25)

# async def shoulder_handler():
    
#     step_total = abs(steps)

#     vel = min_vel[motor]

#     step_slow = step_total / 2

#     for curr_step in range(step_total):
#         gap = 1 / vel
#         delay = gap * 0.5
#         pi.write(motor_pul_pins[motor], 0)
#         time.sleep(delay)
#         pi.write(motor_pul_pins[motor], 1)
#         time.sleep(delay)

#         if curr_step < step_slow:
#             vel += max_acc[motor] * gap
#         elif curr_step >= step_total - step_slow:
#             vel -= max_acc[motor] * gap

#         if vel > max_vel[motor]:
#             step_slow = curr_step
#             vel = max_vel[motor]
#         elif vel < min_vel[motor]:
#             vel = min_vel[motor]
#         await asyncio.sleep(0.25)

########################################

high = 0
low = (1<<motor_enable_pins[motor])
if steps > 0:
    low = low | (1<<motor_dir_pins[motor])
else:
    high = high | (1<<motor_dir_pins[motor])

print(f'{high}, {low}')

pulses = []

pulses.append(pigpio.pulse(high, low, 100000))

step_total = abs(steps)

if len(sys.argv) == 3:

    vel = min_vel[motor]

    step_slow = step_total / 2

    for curr_step in range(step_total):
        gap = 1 / vel
        pulses.append(pigpio.pulse(1<<motor_pul_pins[motor], 0, round(gap*500000)))
        pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[motor], round(gap*500000)))

        if curr_step < step_slow:
            vel += max_acc[motor] * gap
        elif curr_step >= step_total - step_slow:
            vel -= max_acc[motor] * gap

        if vel > max_vel[motor]:
            step_slow = curr_step
            vel = max_vel[motor]
        elif vel < min_vel[motor]:
            vel = min_vel[motor]

else:
    freq = int(sys.argv[3])
    for step in range(step_total):
        len = round((1000000 / freq) / 2)
        pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[motor], len))
        pulses.append(pigpio.pulse(1<<motor_pul_pins[motor], 0, len))

pi.wave_add_generic(pulses)

print(f'seconds: {pi.wave_get_micros()/1000000} / {pi.wave_get_max_micros()/1000000}')
print(f'pulses: {pi.wave_get_pulses()} / {pi.wave_get_max_pulses()}')
print(f'pulses: {pi.wave_get_cbs()} / {pi.wave_get_max_cbs()}')

stepper_wave = pi.wave_create()
pi.wave_send_once(stepper_wave)

start_time = time.time()

while pi.wave_tx_busy():
    time.sleep(0.05)

print(time.time() - start_time)

##############################

# pulses.append(pigpio.pulse(1<<motor_enable_pins[motor], 0, 100000))

# freq = int(sys.argv[3])
# delay = 1 / freq

# min_sleep = 10000
# max_sleep = 0
# avg_sleep = 0
# total_sleep = 0

# devs = [0]*7

# for i in range(freq*5):
#     start = time.perf_counter()
#     time.sleep(delay)
#     duration = time.perf_counter() - start
#     total_sleep += duration
#     min_sleep = min(min_sleep, duration)
#     max_sleep = max(max_sleep, duration)

# avg_sleep = total_sleep / (freq*5)

# print(f'freq: {freq}, avg: {avg_sleep}, min: {min_sleep}, max: {max_sleep}')

# if len(sys.argv) == 3:
#     step_total = abs(steps)

#     vel = min_vel[motor]

#     step_slow = step_total / 2

#     for curr_step in range(step_total):
#         gap = 1 / vel
#         delay = gap * 0.5
#         pi.write(motor_pul_pins[motor], 0)
#         time.sleep(delay)
#         pi.write(motor_pul_pins[motor], 1)
#         time.sleep(delay)

#         if curr_step < step_slow:
#             vel += max_acc[motor] * gap
#         elif curr_step >= step_total - step_slow:
#             vel -= max_acc[motor] * gap

#         if vel > max_vel[motor]:
#             step_slow = curr_step
#             vel = max_vel[motor]
#         elif vel < min_vel[motor]:
#             vel = min_vel[motor]

# else:
#     freq = int(sys.argv[3])
#     delay = 0.5 / freq
#     for i in range(steps):
#         pi.write(motor_pul_pins[motor], 0)
#         time.sleep(delay)
#         pi.write(motor_pul_pins[motor], 1)
#         time.sleep(delay)

# time.sleep(0.25)
# pi.write(motor_enable_pins[motor], 1)

stop()
