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

# motor_inch = [1, 109.5] # [total_step/radian, total_step/inch]
# motor_meter = [1, 4312] # [total_step/radian, total_step/meter]
motor_cal = [6400/(2*math.pi), 6400/(2*math.pi)] # steps/radian

motor_backlash = [0, 0] # [extra total_step, extra total_step]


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

if steps >= 0:
    pi.write(motor_dir_pins[motor], 0)
else:
    pi.write(motor_dir_pins[motor], 1)
    steps = -steps

pi.write(motor_enable_pins[motor], 0)
time.sleep(0.25)

pulses = []

async def shoulder_handler():
    
    total_step = abs(steps)

    vel = min_vel[motor]

    slow_step = total_step / 2

    for curr_step in range(total_step):
        gap = 1 / vel
        delay = gap * 0.5
        pi.write(motor_pul_pins[motor], 0)
        time.sleep(delay)
        pi.write(motor_pul_pins[motor], 1)
        time.sleep(delay)

        if curr_step < slow_step:
            vel += max_acc[motor] * gap
        elif curr_step >= total_step - slow_step:
            vel -= max_acc[motor] * gap

        if vel > max_vel[motor]:
            slow_step = curr_step
            vel = max_vel[motor]
        elif vel < min_vel[motor]:
            vel = min_vel[motor]
        await asyncio.sleep(0.25)

# pulses.append(pigpio.pulse(0, 1<<motor_enable_pins[motor], 100000))

# freq = tick / sec

# freq_low = 500
# freq_high = 500
# freq_accel = 10

# steps_accel = min((freq_high - freq_low) / freq_accel, steps / 2)

# freq = freq_low
# for i in range(steps):
#     len = round(1000000 / freq / 2)
#     pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[motor], len))
#     pulses.append(pigpio.pulse(1<<motor_pul_pins[motor], 0, len))
#     if i < steps_accel:
#         freq = min(freq + freq_accel, freq_high)
#     elif i > steps - steps_accel:
#         freq = max(freq - freq_accel, freq_low)

# pi.wave_add_generic(pulses)

########################################

# if len(sys.argv) == 3:
#     total_step = abs(steps)

#     vel = min_vel[motor]

#     slow_step = total_step / 2

#     for curr_step in range(total_step):
#         gap = 1 / vel
#         pulses.append(pigpio.pulse(1<<motor_pul_pins[motor], 0, round(gap*500000)))
#         pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[motor], round(gap*500000)))

#         if curr_step < slow_step:
#             vel += max_acc[motor] * gap
#         elif curr_step >= total_step - slow_step:
#             vel -= max_acc[motor] * gap

#         if vel > max_vel[motor]:
#             slow_step = curr_step
#             vel = max_vel[motor]
#         elif vel < min_vel[motor]:
#             vel = min_vel[motor]

# else:
#     freq = int(sys.argv[3])
#     for i in range(steps):
#         len = round((1000000 / freq) / 2)
#         pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[motor], len))
#         pulses.append(pigpio.pulse(1<<motor_pul_pins[motor], 0, len))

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

if len(sys.argv) == 3:
    total_step = abs(steps)

    vel = min_vel[motor]

    slow_step = total_step / 2

    for curr_step in range(total_step):
        gap = 1 / vel
        delay = gap * 0.5
        pi.write(motor_pul_pins[motor], 0)
        time.sleep(delay)
        pi.write(motor_pul_pins[motor], 1)
        time.sleep(delay)

        if curr_step < slow_step:
            vel += max_acc[motor] * gap
        elif curr_step >= total_step - slow_step:
            vel -= max_acc[motor] * gap

        if vel > max_vel[motor]:
            slow_step = curr_step
            vel = max_vel[motor]
        elif vel < min_vel[motor]:
            vel = min_vel[motor]

else:
    freq = int(sys.argv[3])
    delay = 0.5 / freq
    for i in range(steps):
        pi.write(motor_pul_pins[motor], 0)
        time.sleep(delay)
        pi.write(motor_pul_pins[motor], 1)
        time.sleep(delay)

# pi.wave_add_generic(pulses)

# stepper_wave = pi.wave_create()
# pi.wave_send_once(stepper_wave)

# print(pi.wave_get_micros()/1000000)

# len = round((1000000 / freq) / 2)
# pulses = [pigpio.pulse(0, 1<<motor_pul_pins[motor], len), pigpio.pulse(1<<motor_pul_pins[motor], 0, len)]
# pi.wave_add_generic(pulses)
# stepper_pulse = pi.wave_create()

# pi.wave_chain([
#     255, 0, 
#     stepper_pulse,
#     255, 1, steps & 255, steps >> 8
# ])

start_time = time.time()

while pi.wave_tx_busy():
    time.sleep(0.05)

print(time.time() - start_time)

time.sleep(0.25)

# pi.write(motor_enable_pins[motor], 1)

stop()

loop = asyncio.new_event_loop()
asyncio.set_event_loop(loop)

async def start_async():
    asyncio.create_task(light())
    await start_server.wait_closed()

asyncio.run(start_async())