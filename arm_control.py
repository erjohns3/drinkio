import math
import time
import sys
import asyncio
from os import path
import json

import pathlib
import pigpio


CENTER_SQUARE = 'K15'

GRID_X = 1.58846
GRID_Y = 1.384

RAD_MIN = 8

calibrated = False

joints_curr = [0, 0]
joints_desired = [0, 0]
joints_vel = [0, 0]

joints_limit = [0.4727, 6.2282]
joints_min = [0.4727, 0.55]
joints_max = [6.0, 6.2282]

joint_enable_pins = [23, 5]
joint_dir_pins = [24, 6]
joint_pul_pins = [25, 13]

joint_limit_pins = [19, 20]

pi = pigpio.pi()

for motor in range(2):
    pi.set_mode(joint_enable_pins[motor], pigpio.OUTPUT)
    pi.set_mode(joint_pul_pins[motor], pigpio.OUTPUT)
    pi.set_mode(joint_dir_pins[motor], pigpio.OUTPUT)
    pi.set_mode(joint_limit_pins[motor], pigpio.INPUT)
    pi.set_pull_up_down(joint_limit_pins[motor], pigpio.PUD_UP)

joint_cal = [1600/(2*math.pi), 800/(2*math.pi)] # steps/radian

max_acc = [0.5, 1]
max_vel = [2, 2]
cal_vel = [0.3, 0.4]
for motor in range(2):
    max_vel[motor] *= joint_cal[motor]
    max_acc[motor] *= joint_cal[motor]
    cal_vel[motor] *= joint_cal[motor]

min_vel = [5,5]

right_hand = True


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


def get_coord(square):
    if len(square) < 2:
        return False
    try:
        col = int(square[1:])
        row = ord(square[0].upper()) - 65
    except:
        return False
    if row < 0 or row > 25 or col < 0:
        return False
    x = col * GRID_X - center_coord[0]
    y = row * GRID_Y - center_coord[1]
    return [x, y]


def save_positions():
    with open(path.join(folder, 'arm_status.json'), 'w') as f:
        json.dump(joints_curr, f, indent=4)


len_ab = 16.875
len_bc = 11.1875
len_cd = 0.875
len_bd = hypotenuse(len_bc, len_cd)
angle_cbd = math.atan2(len_cd, len_bc)

center_coord = [0,0]
center_coord = get_coord(CENTER_SQUARE)

loc = pathlib.Path(__file__).parent.absolute()
folder = str(loc)

file = pathlib.Path('arm_status.json')
if file.exists():
    with open(path.join(folder, 'arm_status.json'), 'r') as f:
        joints_curr = json.loads(f.read())
else:
    save_positions()


async def cal_joint(motor):
    if joints_limit[motor] < math.pi:
        pi.write(joint_dir_pins[motor], 1)
    else:
        pi.write(joint_dir_pins[motor], 0)

    vel = cal_vel[motor]
    delay = 1 / vel
    joints_vel[motor] = vel

    while pi.read(joint_limit_pins[motor]) == 1:
        pi.write(joint_pul_pins[motor], 0)
        await asyncio.sleep(delay * 0.5)
        pi.write(joint_pul_pins[motor], 1)
        await asyncio.sleep(delay * 0.5)

    if joints_limit[motor] < math.pi:
        pi.write(joint_dir_pins[motor], 0)
    else:
        pi.write(joint_dir_pins[motor], 1)

    await asyncio.sleep(0.5)

    while pi.read(joint_limit_pins[motor]) == 0:
        pi.write(joint_pul_pins[motor], 0)
        await asyncio.sleep(delay * 0.5)
        pi.write(joint_pul_pins[motor], 1)
        await asyncio.sleep(delay * 0.5)

    vel = cal_vel[motor] * 0.1
    delay = 1 / vel
    joints_vel[motor] = vel

    if joints_limit[motor] < math.pi:
        pi.write(joint_dir_pins[motor], 1)
    else:
        pi.write(joint_dir_pins[motor], 0)

    await asyncio.sleep(0.5)

    while pi.read(joint_limit_pins[motor]) == 1:
        pi.write(joint_pul_pins[motor], 0)
        await asyncio.sleep(delay * 0.5)
        pi.write(joint_pul_pins[motor], 1)
        await asyncio.sleep(delay * 0.5)

    joints_curr[motor] = joints_limit[motor]
    print(f'cal: {motor}')


async def calibrate():
    global right_hand, calibrated
    await enable()
    if not calibrated:
        cal_shoulder = asyncio.create_task(cal_joint(0))
        cal_elbow = asyncio.create_task(cal_joint(1))
        await cal_shoulder
        await cal_elbow
        save_positions()
        calibrated = True


async def stow():
    await move_angles(joints_limit)


async def move_angles(joints_next):
    pi.wave_clear()

    for motor in range(2):
        joint_diff = joints_next[motor] - joints_curr[motor]
        step_diff = int(joint_diff * joint_cal[motor])
        joints_curr[motor] += step_diff / joint_cal[motor]
        await move_joint(motor, step_diff)

    wave = pi.wave_create()
    pi.wave_send_once(wave)

    while pi.wave_tx_busy():
        await asyncio.sleep(0.1)

    save_positions()


async def move(pos):
    global right_hand

    await calibrate()

    x = pos[0]
    y = pos[1]

    angle_0ad = math.atan2(y, x)

    angle_0ad -= 0.25*math.pi

    angle_0ad = angle_0ad % (2*math.pi)

    len_ad = hypotenuse(x, y)
    try:
        angle_dab = cosine_angle(len_ad, len_ab, len_bd)
    except:
        print(f'position {pos} not possible with right hand')
        return
    try:
        angle_abd = cosine_angle(len_ab, len_bd, len_ad)
    except:
        print(f'position {pos} not possible with right hand')
        return

    if right_hand:
        shoulder = angle_0ad - angle_dab
    else:
        shoulder = angle_0ad + angle_dab

    # if shoulder < joints_min[0] or shoulder > joints_max[0]:
    #     right_hand = not right_hand
    #     if right_hand:
    #         shoulder = angle_0ad - angle_dab
    #     else:
    #         shoulder = angle_0ad + angle_dab

    if shoulder < joints_min[0] or shoulder > joints_max[0]:
        print(f'position {pos} not possible with right hand')
        return
    
    if right_hand:
        elbow = 2*math.pi - angle_abd + angle_cbd
    else:
        elbow = angle_abd + angle_cbd

    if elbow < joints_min[1] or elbow > joints_max[1]:
        print(f'position {pos} not possible with right hand')
        return
    
    print(f'shoulder: {shoulder}, elbow: {elbow}')

    joints_next = [shoulder, elbow]

    await move_angles(joints_next)


async def move_joint(motor, steps):
    pulses = []

    pulses.append(pigpio.pulse(0, 1<<joint_enable_pins[motor], 10000))

    if steps > 0:
        pulses.append(pigpio.pulse(0, 1<<joint_dir_pins[motor], 10000))
    else:
        pulses.append(pigpio.pulse(1<<joint_dir_pins[motor], 0, 10000))

    step_total = abs(steps)
    step_slow = step_total / 2

    vel = min_vel[motor]

    for step in range(step_total):
        delay = 1 / vel
        pulses.append(pigpio.pulse(0, 1<<joint_pul_pins[motor], round(delay*500000)))
        pulses.append(pigpio.pulse(1<<joint_pul_pins[motor], 0, round(delay*500000)))

        if step < step_slow:
            vel += max_acc[motor] * delay
        elif step >= step_total - step_slow:
            vel -= max_acc[motor] * delay

        if vel > max_vel[motor]:
            step_slow = step
            vel = max_vel[motor]
        elif vel < min_vel[motor]:
            vel = min_vel[motor]

    pi.wave_add_generic(pulses)



async def move_square(square):
    pos = get_coord(square)
    # radius = (pos[0]*pos[0] + pos[1]*pos[1])**0.5
    # if radius < RAD_MIN:
    #     mult = RAD_MIN / radius
    #     pos[0] *= mult
    #     pos[1] *= mult
    #     print(f'WARNING: SQUARE TOO CLOSE - {radius}')
    await move(pos)


async def enable():
    wait = False
    for motor in range(2):
        if pi.read(joint_enable_pins[motor]):
            pi.write(joint_pul_pins[motor], 1)
            pi.write(joint_enable_pins[motor], 0)
            wait = True
    if wait:
        await asyncio.sleep(0.5)


def disable():
    global calibrated
    calibrated = False
    pi.wave_tx_stop()
    for pin in joint_enable_pins:
        pi.write(pin, 1)


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--nocal', action='store_true')
    parser.add_argument('--coord', type=float, nargs=2)
    parser.add_argument('--square')
    parser.add_argument('--shoulder', type=int)
    parser.add_argument('--elbow', type=int)
    parser.add_argument('--stow', action='store_true')
    parser.add_argument('--calibrate', action='store_true')
    parser.add_argument('--disable', action='store_true')
    args = parser.parse_args()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        disable()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    
    async def start_async():
        global calibrated

        calibrated = args.nocal

        save_positions()

        if args.disable:
            disable()

        elif args.stow:
            await stow()

        elif args.calibrate:
            await calibrate()

        elif args.shoulder != None:
            await move_joint(0, args.shoulder)
            wave = pi.wave_create()
            pi.wave_send_once(wave)
            while pi.wave_tx_busy():
                await asyncio.sleep(0.1)

        elif args.elbow != None:
            await move_joint(1, args.elbow)
            wave = pi.wave_create()
            pi.wave_send_once(wave)
            while pi.wave_tx_busy():
                await asyncio.sleep(0.1)

        elif args.square:
            await move_square(args.square)

        elif args.coord:
            await move(args.coord)


    asyncio.run(start_async())