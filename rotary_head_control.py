import math
import time
import signal
import sys
import asyncio
from os import path
import json

import argparse
import pathlib

import pigpio

parser = argparse.ArgumentParser()
parser.add_argument('--testing', action='store_true', default=False)
parser.add_argument('--nocal', action='store_true', default=False)
parser.add_argument('--pos', nargs="*")
args = parser.parse_args()

def stop():
    disable()
    pi.wave_tx_stop()
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

def disable():
    for pin in motor_enable_pins:
        pi.set_mode(pin, pigpio.OUTPUT)
        pi.write(pin, 1)

signal.signal(signal.SIGINT, signal_handler)

pi = pigpio.pi()

def hypotenuse(a, b):
    return math.sqrt(a*a + b*b)

def adjacent(a, c):
    return math.sqrt(c*c - a*a)

def cosine_angle(a, b, c):
    return math.acos((a*a + b*b - c*c) / (2 * a * b))

def cosine_opposite(a, b, y):
    return math.sqrt(a**2 + b**2 - 2*a*b*math.cos(y))

def cosine_adjacent(b, c, y):
    return b*math.cos(y) * math.sqrt(c**2 - b**2 * math.sin(y)**2)

len_ab = 17
len_bc = 11.25
len_cd = 1

len_bd = hypotenuse(len_bc, len_cd)
angle_cbd = math.atan(len_cd / len_bc)

joints_curr = [0, 0]
joints_desired = [0, 0]
joints_vel = [0, 0]

joints_limit = [0.1963, 6.2204]
joints_min = [0.1*math.pi, 0.1*math.pi]
joints_max = [1.9*math.pi, 1.9*math.pi]

motor_enable_pins = [17, 5]
motor_dir_pins = [27, 6]
motor_pul_pins = [22, 13]

limit_pins = [19, 20, 21]

for motor in range(2):
    pi.set_mode(motor_enable_pins[motor], pigpio.OUTPUT)
    pi.set_mode(motor_pul_pins[motor], pigpio.OUTPUT)
    pi.set_mode(motor_dir_pins[motor], pigpio.OUTPUT)
    pi.set_mode(limit_pins[motor], pigpio.INPUT)
    pi.set_pull_up_down(limit_pins[motor], pigpio.PUD_UP)

pi.set_mode(limit_pins[2], pigpio.INPUT)

exit()

motor_cal = [1600/(2*math.pi), 800/(2*math.pi)] # steps/radian

motor_backlash = [0, 0] # [extra total_steps, extra total_steps]

max_acc = [0.5, 1]
max_vel = [2, 2]
cal_vel = [0.4, 0.4]
for motor in range(2):
    max_vel[motor] *= motor_cal[motor]
    max_acc[motor] *= motor_cal[motor]
    cal_vel[motor] *= motor_cal[motor]

min_vel = [5,5]

right_hand = True

for motor in range(2):
    pi.write(motor_pul_pins[motor], 1)
    pi.write(motor_enable_pins[motor], 0)

# def limit_switch(gpio, level, tick):
#    print(gpio, level, tick)

# cb1 = pi.callback(limit_pins[motor], pigpio.FALLING_EDGE, limit_switch)

async def cal_joint(motor):
    if joints_limit[motor] < math.pi:
        pi.write(motor_dir_pins[motor], 1)
    else:
        pi.write(motor_dir_pins[motor], 0)

    vel = cal_vel[motor]
    delay = 1 / vel
    joints_vel[motor] = vel

    while pi.read(limit_pins[motor]) == 1:
        pi.write(motor_pul_pins[motor], 0)
        await asyncio.sleep(delay * 0.5)
        pi.write(motor_pul_pins[motor], 1)
        await asyncio.sleep(delay * 0.5)

    joints_curr[motor] = joints_limit[motor]
    print(f'cal: {motor}')


async def move_joint(motor, angle):
    diff_angle = angle - joints_curr[motor]
    step_diff = int(diff_angle * motor_cal[motor])
    print(f'curr: {joints_curr[motor]}, next: {angle} diff angle: {diff_angle}, diff steps: {step_diff}')

    if step_diff > 0:
        dir = 1
        pi.write(motor_dir_pins[motor], 0)
    else:
        dir = -1
        pi.write(motor_dir_pins[motor], 1)

    total_steps = abs(step_diff)

    vel = min_vel[motor]

    step_slow = total_steps / 2

    # start_time = time.perf_counter()

    for step in range(total_steps):
        if pi.read(limit_pins[motor]) == 0 and dir > 0 == joints_limit[motor] > math.pi:
            joints_curr[motor] = joints_limit[motor]
            return False
        # joints_vel[motor] = vel
        # if vel > 0:
        #     joints_curr[motor] += 1 / motor_cal[motor]
        # else:
        #     joints_curr[motor] -= 1 / motor_cal[motor]
        delay = 1 / vel
        pi.write(motor_pul_pins[motor], 0)
        await asyncio.sleep(delay * 0.5)
        pi.write(motor_pul_pins[motor], 1)
        await asyncio.sleep(delay * 0.5)

        if step < step_slow:
            vel += max_acc[motor] * delay
        elif step >= total_steps - step_slow:
            vel -= max_acc[motor] * delay

        if vel > max_vel[motor]:
            step_slow = step
            vel = max_vel[motor]
        elif vel < min_vel[motor]:
            vel = min_vel[motor]
            
    joints_curr[motor] += dir * total_steps / motor_cal[motor]
    return True


async def move(x, y):
    global right_hand

    tmp = x
    x = -y
    y = tmp

    if x == 0:
        angle_0ad = 0.5*math.pi
    else:
        angle_0ad = math.atan(y / x)

    if x < 0:
        angle_0ad += math.pi

    if angle_0ad < 0:
        angle_0ad += 2*math.pi

    len_ad = hypotenuse(x, y)

    angle_dab = cosine_angle(len_ad, len_ab, len_bd)

    angle_abd = cosine_angle(len_ab, len_bd, len_ad)

    if right_hand:
        shoulder = angle_0ad - angle_dab
    else:
        shoulder = angle_0ad + angle_dab

    if shoulder < joints_min[0] or shoulder > joints_max[0]:
        right_hand = not right_hand
        if right_hand:
            shoulder = angle_0ad - angle_dab
        else:
            shoulder = angle_0ad + angle_dab

    if shoulder < joints_min[0] or shoulder > joints_max[0]:
        return
    
    if right_hand:
        elbow = 2*math.pi - angle_abd + angle_cbd
    else:
        elbow = angle_abd + angle_cbd

    if elbow < joints_min[1] or elbow > joints_max[1]:
        return
    
    # print(f'shoulder: {shoulder}, elbow: {elbow}')
    
    # while True:
    #     move_shoulder = asyncio.create_task(move_joint(0, shoulder))
    #     move_elbow = asyncio.create_task(move_joint(1, elbow))

    #     if await move_shoulder and await move_elbow:
    #         break
        
    #     cal_shoulder = asyncio.create_task(cal_joint(0))
    #     cal_elbow = asyncio.create_task(cal_joint(1))
    #     await cal_shoulder
    #     await cal_elbow

    joints_next = [shoulder, elbow]

    print(joints_curr)
    print(joints_next)

    pi.wave_clear()

    for motor in range(2):
        joint_diff = joints_next[motor] - joints_curr[motor]
        step_diff = int(joint_diff * motor_cal[motor])
        joints_curr[motor] += step_diff / motor_cal[motor]

        high = 0
        low = (1<<motor_enable_pins[motor])
        if step_diff > 0:
            low = low | (1<<motor_dir_pins[motor])
        else:
            high = high | (1<<motor_dir_pins[motor])

        pulses = []

        pulses.append(pigpio.pulse(high, low, 100000))

        step_total = abs(step_diff)

        vel = min_vel[motor]

        step_slow = step_total / 2

        for step in range(step_total):
            delay = 1 / vel
            pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[motor], round(delay*500000)))
            pulses.append(pigpio.pulse(1<<motor_pul_pins[motor], 0, round(delay*500000)))

            if step < step_slow:
                vel += max_acc[motor] * delay
            elif step >= step_total - step_slow:
                vel -= max_acc[motor] * delay

            if vel > max_vel[motor]:
                step_slow = step
                vel = max_vel[motor]
            elif vel < min_vel[motor]:
                vel = min_vel[motor]

        # pulses.append(pigpio.pulse(1<<motor_enable_pins[motor], 0, 100000))

        pi.wave_add_generic(pulses)

    wave = pi.wave_create()
    pi.wave_send_once(wave)

    print(f'time: {(pi.wave_get_micros()/1000000):.2f} / {pi.wave_get_max_micros()//1000000}')
    print(f'pulses: {pi.wave_get_pulses()} / {pi.wave_get_max_pulses()}')
    print(f'cbs: {pi.wave_get_cbs()} / {pi.wave_get_max_cbs()}')

    while pi.wave_tx_busy():
        time.sleep(0.1)

    with open(path.join(folder, 'position.json'), 'w') as f:
        json.dump(joints_curr, f, indent=4)

loc = pathlib.Path(__file__).parent.absolute()
folder = str(loc)

file = pathlib.Path('position.json')
if file.exists():
    with open(path.join(folder, 'position.json'), 'r') as f:
        joints_curr = json.loads(f.read())
else:
    with open(path.join(folder, 'position.json'), 'w') as f:
        json.dump(joints_curr, f, indent=4)

async def start_async():
    if not args.nocal:
        cal_shoulder = asyncio.create_task(cal_joint(0))
        cal_elbow = asyncio.create_task(cal_joint(1))
        await cal_shoulder
        await cal_elbow

    with open(path.join(folder, 'position.json'), 'w') as f:
        json.dump(joints_curr, f, indent=4)

    await move(float(args.pos[0]), float(args.pos[1]))

asyncio.run(start_async())

# disable()
