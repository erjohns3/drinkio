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

JOINT_MIN = [0.29201251150253404, 6.019137095464972]
JOINT_MAX = [6.1029, 22.28]
JOINT_LIMIT = [JOINT_MIN[0], JOINT_MIN[1]]
JOINT_LIMIT_DIREC = [1, 1]

JOINT_ENABLE_PINS = [23, 5]
JOINT_DIREC_PINS = [24, 6]
JOINT_PULSE_PINS = [25, 13]
JOINT_LIMIT_PINS = [19, 20]

calibrated = False

joints_curr = [0, 0]
# joints_vel = [0, 0]

pi = pigpio.pi()

# def limit_callback(pin, level, tick):
#     print(f'pin: {pin}, level: {level}, tick {tick}')

for motor in range(2):
    pi.set_mode(JOINT_ENABLE_PINS[motor], pigpio.OUTPUT)
    pi.set_mode(JOINT_PULSE_PINS[motor], pigpio.OUTPUT)
    pi.set_mode(JOINT_DIREC_PINS[motor], pigpio.OUTPUT)
    pi.set_mode(JOINT_LIMIT_PINS[motor], pigpio.INPUT)
    pi.set_pull_up_down(JOINT_LIMIT_PINS[motor], pigpio.PUD_UP)
    # pi.callback(JOINT_LIMIT_PINS[motor], pigpio.EITHER_EDGE, limit_callback)


JOINT_STEPS_PER = [1600/(2*math.pi), 127.43] # steps/radian, step/inch

MAX_ACC = [0.5, 0]
MAX_VEL = [2, 1000]
CAL_VEL = [20, 30]
for motor in range(2):
    MAX_VEL[motor] *= JOINT_STEPS_PER[motor]
    MAX_ACC[motor] *= JOINT_STEPS_PER[motor]
    # CAL_VEL[motor] *= JOINT_STEPS_PER[motor]

MIN_VEL = [5, 1000]
# CAL_VEL[1] = 10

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


def save_positions():
    with open(path.join(folder, 'arm_status.json'), 'w') as f:
        json.dump(joints_curr, f, indent=4)

LEN_BC = 1.18

center_coord = [0,0]

loc = pathlib.Path(__file__).parent.absolute()
folder = str(loc)

file = pathlib.Path('arm_status.json')
if file.exists():
    with open(path.join(folder, 'arm_status.json'), 'r') as f:
        joints_curr = json.loads(f.read())
else:
    save_positions()



async def calibrate_limit(square):
    await enable()
    # for motor in range(2):
    #     while True:
    #         steps = input(f'Joint {motor} steps: ')
    #         if steps == '':
    #             break
    #         steps = int(steps)
    #         vel = CAL_VEL[motor]
    #         delay = 1 / vel
    #         if steps >= 0:
    #             pi.write(JOINT_DIREC_PINS[motor], 1-JOINT_LIMIT_DIREC[motor])
    #         else:
    #             pi.write(JOINT_DIREC_PINS[motor], JOINT_LIMIT_DIREC[motor])
    #         await asyncio.sleep(0.25)

    #         for i in range(abs(steps)):
    #             pi.write(JOINT_PULSE_PINS[motor], 0)
    #             await asyncio.sleep(delay * 0.5)
    #             pi.write(JOINT_PULSE_PINS[motor], 1)
    #             await asyncio.sleep(delay * 0.5)

    cal_shoulder = asyncio.create_task(calibrate_joint(0))
    cal_elbow = asyncio.create_task(calibrate_joint(1))
    steps = [await cal_shoulder, await cal_elbow]

    coord = get_coord(square)
    joints = get_joints(coord)
    limit = [0,0]

    for i in range(2):
        joint_diff = steps[i] / JOINT_STEPS_PER[i]
        limit[i] = joints[i] - joint_diff
        joints_curr[i] = limit[i]

    print(limit)


async def calibrate():
    global calibrated
    await enable()
    if not calibrated:
        cal_shoulder = asyncio.create_task(calibrate_joint(0))
        cal_elbow = asyncio.create_task(calibrate_joint(1))
        await cal_shoulder
        joints_curr[0] = JOINT_LIMIT[0]
        await cal_elbow
        joints_curr[1] = JOINT_LIMIT[1]
        save_positions()
        calibrated = True


async def calibrate_joint(motor):
    pi.write(JOINT_DIREC_PINS[motor], JOINT_LIMIT_DIREC[motor])

    vel = CAL_VEL[motor]
    delay = 1 / vel
    # joints_vel[motor] = vel

    steps = 0

    while pi.read(JOINT_LIMIT_PINS[motor]) == 1:
        pi.write(JOINT_PULSE_PINS[motor], 0)
        await asyncio.sleep(delay * 0.5)
        pi.write(JOINT_PULSE_PINS[motor], 1)
        await asyncio.sleep(delay * 0.5)
        steps += 1

    pi.write(JOINT_DIREC_PINS[motor], 1-JOINT_LIMIT_DIREC[motor])
    delay = 0.25

    await asyncio.sleep(0.5)

    while pi.read(JOINT_LIMIT_PINS[motor]) == 0:
        pi.write(JOINT_PULSE_PINS[motor], 0)
        await asyncio.sleep(delay * 0.5)
        pi.write(JOINT_PULSE_PINS[motor], 1)
        await asyncio.sleep(delay * 0.5)

    pi.write(JOINT_DIREC_PINS[motor], JOINT_LIMIT_DIREC[motor])
    delay = 0.25

    await asyncio.sleep(0.5)

    while pi.read(JOINT_LIMIT_PINS[motor]) == 1:
        pi.write(JOINT_PULSE_PINS[motor], 0)
        await asyncio.sleep(delay * 0.5)
        pi.write(JOINT_PULSE_PINS[motor], 1)
        await asyncio.sleep(delay * 0.5)

    print(f'cal: {motor}')
    return steps


async def stow():
    await move_joints(JOINT_LIMIT)


async def move_square(square):
    coord = get_coord(square)
    await move_coord(coord)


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


async def move_coord(coord):
    joints = get_joints(coord)
    await move_joints(joints)


def get_joints(coord):
    x = coord[0]
    y = coord[1]

    angle_0ac = math.atan2(y, x)
    angle_0ac = (angle_0ac + (0.5*math.pi)) % (2*math.pi)

    len_ac = hypotenuse(x, y)

    len_ab = adjacent(LEN_BC, len_ac)

    angle_cab = math.asin(LEN_BC / len_ac)
    
    angle_0ab = angle_0ac - angle_cab

    joints = [angle_0ab, len_ab]

    for i in range(2):
        if joints[i] < JOINT_MIN[i] or joints[i] > JOINT_MAX[i]:
            print(f'arm cant move to {joints}')
            exit()

    return joints


async def move_joints(joints):
    await calibrate()
    steps = get_steps(joints)
    await move_steps(steps)


def get_steps(joints_dest):
    steps = [0,0]
    for motor in range(2):
        joint_diff = joints_dest[motor] - joints_curr[motor]
        step_diff = int(joint_diff * JOINT_STEPS_PER[motor])
        joints_curr[motor] += step_diff / JOINT_STEPS_PER[motor]
        steps[motor] = step_diff
    return steps


async def move_steps(steps):
    pi.wave_clear()

    for motor in range(2):
        await add_joint_pulses(motor, steps[motor])

    wave = pi.wave_create()
    pi.wave_send_once(wave)

    while pi.wave_tx_busy():
        await asyncio.sleep(0.1)

    save_positions()


async def add_joint_pulses(motor, steps):
    pulses = []

    pulses.append(pigpio.pulse(0, 1<<JOINT_ENABLE_PINS[motor], 10000))

    if steps > 0:
        pulses.append(pigpio.pulse(0, 1<<JOINT_DIREC_PINS[motor], 10000))
    else:
        pulses.append(pigpio.pulse(1<<JOINT_DIREC_PINS[motor], 0, 10000))

    step_total = abs(steps)
    step_slow = step_total / 2

    vel = MIN_VEL[motor]

    for step in range(step_total):
        delay = 1 / vel
        pulses.append(pigpio.pulse(0, 1<<JOINT_PULSE_PINS[motor], round(delay*500000)))
        pulses.append(pigpio.pulse(1<<JOINT_PULSE_PINS[motor], 0, round(delay*500000)))

        if step < step_slow:
            vel += MAX_ACC[motor] * delay
        elif step >= step_total - step_slow:
            vel -= MAX_ACC[motor] * delay

        if vel > MAX_VEL[motor]:
            step_slow = step
            vel = MAX_VEL[motor]
        elif vel < MIN_VEL[motor]:
            vel = MIN_VEL[motor]

    pi.wave_add_generic(pulses)



async def enable():
    wait = False
    for motor in range(2):
        if pi.read(JOINT_ENABLE_PINS[motor]):
            pi.write(JOINT_PULSE_PINS[motor], 1)
            pi.write(JOINT_ENABLE_PINS[motor], 0)
            wait = True
    if wait:
        await asyncio.sleep(0.5)


def disable():
    global calibrated
    calibrated = False
    pi.wave_tx_stop()
    for pin in JOINT_ENABLE_PINS:
        pi.write(pin, 1)


center_coord = get_coord(CENTER_SQUARE)


if __name__ == "__main__":
    import argparse
    import signal

    parser = argparse.ArgumentParser()
    parser.add_argument('--nocal', action='store_true')
    parser.add_argument('--joints', type=float, nargs=2)
    parser.add_argument('--coord', type=float, nargs=2)
    parser.add_argument('--steps', type=int, nargs=2)
    parser.add_argument('--square')
    parser.add_argument('--get_square_joints')
    parser.add_argument('--shoulder', type=int)
    parser.add_argument('--elbow', type=int)
    parser.add_argument('--stow', action='store_true')
    parser.add_argument('--calibrate', action='store_true')
    parser.add_argument('--calibrate_limit')
    parser.add_argument('--listen', action='store_true')
    parser.add_argument('--disable', action='store_true')
    args = parser.parse_args()

    def signal_handler(sig, frame):
        print('Ctrl+C start')
        disable()
        print('Ctrl+C end')
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    
    async def start_async():
        global calibrated

        pi.wave_clear()
        calibrated = args.nocal

        save_positions()

        if args.disable:
            disable()

        elif args.stow:
            await stow()

        elif args.calibrate:
            await calibrate()

        elif args.calibrate_limit:
            await calibrate_limit(args.calibrate_limit)

        elif args.listen:
            while True:
                await asyncio.sleep(0.5)

        elif args.joints != None:
            await move_joints(args.joints)

        elif args.shoulder != None:
            await move_steps([args.shoulder, 0])

        elif args.elbow != None:
            await move_steps([0, args.elbow])

        elif args.square:
            await move_square(args.square)

        elif args.get_square_joints:
            coord = get_coord(args.get_square_joints)
            joints = get_joints(coord)
            print(joints)

        elif args.coord:
            await move_coord(args.coord)

        elif args.steps:
            await move_steps(args.steps)


    asyncio.run(start_async())