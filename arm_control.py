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

arm_calibrated = False

joints_curr = [0, 0]
joints_desired = [0, 0]
joints_vel = [0, 0]

joints_limit = [0.4727, 6.2204]
joints_min = [0.1*math.pi, 0.1*math.pi]
joints_max = [1.9*math.pi, 1.9*math.pi]

joint_enable_pins = [17, 5]
joint_dir_pins = [27, 6]
joint_pul_pins = [22, 13]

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
cal_vel = [0.3, 0.3]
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


len_ab = 17
len_bc = 11.25
len_cd = 1
len_bd = hypotenuse(len_bc, len_cd)
angle_cbd = math.atan(len_cd / len_bc)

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

    joints_curr[motor] = joints_limit[motor]
    print(f'cal: {motor}')


async def move(pos):
    global right_hand, arm_calibrated

    await arm_enable()

    if not arm_calibrated:
        cal_shoulder = asyncio.create_task(cal_joint(0))
        cal_elbow = asyncio.create_task(cal_joint(1))
        await cal_shoulder
        await cal_elbow
        arm_calibrated = True

    save_positions()

    x = pos[0]
    y = pos[1]

    if x == 0:
        if y > 0:
            angle_0ad = 0.5*math.pi
        else:
            angle_0ad = -0.5*math.pi
    else:
        angle_0ad = math.atan(y / x)

    if x < 0:
        angle_0ad += math.pi

    angle_0ad -= 0.25*math.pi

    if angle_0ad < 0:
        angle_0ad += 2*math.pi
    elif angle_0ad >= 2*math.pi:
        angle_0ad -= 2*math.pi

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
    
    print(f'shoulder: {shoulder}, elbow: {elbow}')

    joints_next = [shoulder, elbow]

    pi.wave_clear()

    for motor in range(2):
        joint_diff = joints_next[motor] - joints_curr[motor]
        step_diff = int(joint_diff * joint_cal[motor])
        joints_curr[motor] += step_diff / joint_cal[motor]

        pulses = []

        pulses.append(pigpio.pulse(0, 1<<joint_enable_pins[motor], 10000))

        if step_diff > 0:
            pulses.append(pigpio.pulse(0, 1<<joint_dir_pins[motor], 10000))
        else:
            pulses.append(pigpio.pulse(1<<joint_dir_pins[motor], 0, 10000))

        step_total = abs(step_diff)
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

    wave = pi.wave_create()
    pi.wave_send_once(wave)

    while pi.wave_tx_busy():
        await asyncio.sleep(0.1)

    save_positions()


async def move_square(square):
    pos = get_coord(square)
    radius = (pos[0]*pos[0] + pos[1]*pos[1])**0.5
    if radius < RAD_MIN:
        mult = RAD_MIN / radius
        pos[0] *= mult
        pos[1] *= mult
        print(f'WARNING: SQUARE TOO CLOSE - {radius}')
    await move(pos)


async def arm_enable():
    wait = False
    for motor in range(2):
        if pi.read(joint_enable_pins[motor]):
            pi.write(joint_pul_pins[motor], 1)
            pi.write(joint_enable_pins[motor], 0)
            wait = True
    if wait:
        await asyncio.sleep(0.5)


def arm_disable():
    global arm_calibrated
    arm_calibrated = False
    pi.wave_tx_stop()
    for pin in joint_enable_pins:
        pi.write(pin, 1)


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--testing', action='store_true', default=False)
    parser.add_argument('--nocal', action='store_true', default=False)
    parser.add_argument('--pos', nargs="*")
    args = parser.parse_args()

    def signal_handler(sig, frame):
        print('Ctrl+C')
        arm_disable()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    
    async def start_async():
        global arm_calibrated

        arm_calibrated = args.nocal

        save_positions()

        if len(args.pos) == 1:
            if get_coord(args.pos[0]):
                await move_square(args.pos[0])
        elif len(args.pos) == 2:
            await move([float(args.pos[0]), float(args.pos[1])])


    asyncio.run(start_async())