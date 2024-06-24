import math
import threading
import pigpio
import time
import sys
import json
import signal
from os import path

import argparse
import pathlib
import pigpio

parser = argparse.ArgumentParser()
parser.add_argument('--testing', action='store_true', default=False)
parser.add_argument('--nocal', action='store_true', default=False)
parser.add_argument('--pos', nargs="*")
args = parser.parse_args()

pi = pigpio.pi()

def stop():
    # pi.write(PUMP_ENABLE_PIN, 1)
    pi.wave_tx_stop()
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

PUMP_ENABLE_PIN = 23
PUMP_DIR_PIN = 24
PUMP_PULSE_PIN = 25

PUMP_MICRO_STEP = 16

STRAW_A_PIN = 12
STRAW_B_PIN = 16
STRAW_LIMIT_PIN = 21

STRAW_FREQ = 30

PRIME_VOLUME = 50

pi.set_mode(PUMP_ENABLE_PIN, pigpio.OUTPUT)
pi.set_mode(PUMP_DIR_PIN, pigpio.OUTPUT)
pi.set_mode(PUMP_PULSE_PIN, pigpio.OUTPUT)

pi.set_mode(STRAW_A_PIN, pigpio.OUTPUT)
pi.set_mode(STRAW_B_PIN, pigpio.OUTPUT)
pi.set_PWM_frequency(STRAW_A_PIN, STRAW_FREQ)
pi.set_PWM_frequency(STRAW_B_PIN, STRAW_FREQ)
pi.write(STRAW_A_PIN, 0)
pi.write(STRAW_B_PIN, 0)

pi.set_mode(STRAW_LIMIT_PIN, pigpio.INPUT)
pi.set_pull_up_down(STRAW_LIMIT_PIN, pigpio.PUD_UP)


ROLLER_STEPS = 200 / 3
roll_lut = [
    (0.000,	0.0),
    (0.046,	3.3),
    (0.106,	6.7),
    (0.152,	10.0),
    (0.185,	13.3),
    (0.199,	16.7),
    (0.212,	20.0),
    (0.212,	23.3),
    (0.212,	26.7),
    (0.258,	30.0),
    (0.311,	33.3),
    (0.364,	36.7),
    (0.437,	40.0),
    (0.497,	43.3),
    (0.563,	46.7),
    (0.636,	50.0),
    (0.722,	53.3),
    (0.781,	56.7),
    (0.861,	60.0),
    (0.947,	63.3),
    (1.000,	66.7),
]

WATER_DENSITY = 1
WATER_CARBON = 0
# (100000-2600)*((101.49-51.11)/(6000-2600))+51.11
water_lut = [
    (0.00, 0),
    (4.14, 200),
    (8.05, 400),
    (12.09, 600),
    (16.58, 800),
    (21.43, 1000),
    (25.91, 1200),
    (30.21, 1400),
    (34.32, 1600),
    (38.58, 1800),
    (42.13, 2000),
    (45.30, 2200),
    (48.12, 2400),
    (51.11, 2600),
    (1494.35, 100000),
]

SYRUP_DENSITY = 1.1484
# (100000-2600)*((91.50-49.15)/(6000-2600))+49.15
syrup_lut = [
    (0.00, 0),
    (3.93, 200),
    (7.72, 400),
    (11.42, 600),
    (16.02, 800),
    (20.68, 1000),
    (25.04, 1200),
    (29.35, 1400),
    (33.47, 1600),
    (37.77, 1800),
    (41.10, 2000),
    (44.28, 2200),
    (46.60, 2400),
    (49.15, 2600),
    (1262.35, 100000),
]

SELTZER_CARBON = 1
seltzer_lut = [
    (0.0, 0),
    (6.2, 400),
    (12.8, 800),
    (14.8, 1000),
    (21.0, 2000),
    (28.2, 3000),
    (32.5, 4000),
    (39.0, 5000),
    (44.7, 6000),
    (745, 100000),
]


def get_lut_steps(volume, lut):
    for i in range(1, len(lut)):
        if lut[i][0] > volume:
            volume_high = lut[i][0]
            volume_low = lut[i-1][0]
            step_high = lut[i][1]
            step_low = lut[i-1][1]
            step_rate = (step_high - step_low) / (volume_high - volume_low)
            steps = (volume - volume_low) * step_rate + step_low
            full_steps = steps // ROLLER_STEPS * ROLLER_STEPS
            roll_volume = (steps % ROLLER_STEPS) / ROLLER_STEPS
            mid_steps = get_roll_steps(roll_volume)
            return full_steps + mid_steps


def get_roll_steps(volume):
    for i in range(1, len(roll_lut)):
        if roll_lut[i][0] > volume:
            volume_high = roll_lut[i][0]
            volume_low = roll_lut[i-1][0]
            step_high = roll_lut[i][1]
            step_low = roll_lut[i-1][1]
            step_rate = (step_high - step_low) / (volume_high - volume_low)
            steps = (volume - volume_low) * step_rate + step_low
            return steps
        

def get_attribute_mult(attribute, step_offset, step_base, attribute_offset, attribute_base):
    step_rate = (step_offset - step_base) / (attribute_offset - attribute_base)
    steps = (attribute - attribute_base) * step_rate + step_base
    return steps / step_base


volume = float(sys.argv[1])
density = 1
carbonation = 0


def pump_steps(steps):
    pi.wave_clear()

    pulses = [pigpio.pulse(0, 1<<PUMP_ENABLE_PIN, 1000)]

    if steps > 0:
        pulses.append(pigpio.pulse(1<<PUMP_DIR_PIN, 0, 10000))
    else:
        pulses.append(pigpio.pulse(0, 1<<PUMP_DIR_PIN, 10000))

    pi.wave_add_generic(pulses)
    setup_wave = pi.wave_create()

    pulses = []

    STEP_GROUP = 2
    step_rounds = round(abs(steps) / STEP_GROUP)
    frequency = 1000

    PUMP_MICRO_STEPstep_period = round(1000000/(frequency*PUMP_MICRO_STEP)/2)

    for i in range(PUMP_MICRO_STEP * STEP_GROUP):
        pulses.append(pigpio.pulse(0, 1<<PUMP_PULSE_PIN, PUMP_MICRO_STEPstep_period))
        pulses.append(pigpio.pulse(1<<PUMP_PULSE_PIN, 0, PUMP_MICRO_STEPstep_period))
    pi.wave_add_generic(pulses)

    step_wave = pi.wave_create()

    pi.wave_chain([
        setup_wave,
        255, 0,
        step_wave,
        255, 1, step_rounds & 255, step_rounds >> 8
    ])

    while pi.wave_tx_busy():
        time.sleep(0.1)

    pi.wave_tx_stop()

    return step_rounds * STEP_GROUP


def pump_pour(volume):
    EXTRA_STEPS = 2000
    steps = get_lut_steps(volume, water_lut) + EXTRA_STEPS
    pump_steps(-steps)


def straw_down():
    pi.write(STRAW_B_PIN, 0)
    pi.set_PWM_dutycycle(STRAW_A_PIN, 120)
    time.sleep(5)
    pi.write(STRAW_A_PIN, 0) 

def straw_up():
    pi.write(STRAW_A_PIN, 0)
    pi.set_PWM_dutycycle(STRAW_B_PIN, 220)
    start_time = time.time()
    while pi.read(STRAW_LIMIT_PIN) == 1:
        if time.time() - start_time > 5:
            pi.set_PWM_dutycycle(STRAW_B_PIN, 255)
        time.sleep(0.1)
    pi.write(STRAW_B_PIN, 0)

curr_order = {}


def get_pump_steps(volume, density, carbonation):

    step_water = get_lut_steps(volume, water_lut)
    step_syrup = get_lut_steps(volume, syrup_lut)
    step_seltzer = get_lut_steps(volume, seltzer_lut)

    carbon_mult = get_attribute_mult(carbonation, step_seltzer, step_water, SELTZER_CARBON, WATER_CARBON)
    density_mult = get_attribute_mult(density, step_syrup, step_water, SYRUP_DENSITY, WATER_DENSITY)

    return step_water * carbon_mult * density_mult


def pump(volume, density, carbonation, x, y):

    move(x, y)

    straw_down()

    steps = get_pump_steps(volume, density, carbonation)
    steps = pump_steps(steps)

    straw_up()

    reset_steps = 200 - (steps % 200)
    clear_steps = get_pump_steps(PRIME_VOLUME, 1, 0)
    pump_steps(clear_steps + reset_steps)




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

joints_limit = [0.4727, 6.2204]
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
pi.set_pull_up_down(limit_pins[2], pigpio.PUD_UP)

# exit()

motor_cal = [1600/(2*math.pi), 800/(2*math.pi)] # steps/radian

max_acc = [0.5, 1]
max_vel = [2, 2]
cal_vel = [0.3, 0.3]
for motor in range(2):
    max_vel[motor] *= motor_cal[motor]
    max_acc[motor] *= motor_cal[motor]
    cal_vel[motor] *= motor_cal[motor]

min_vel = [5,5]

right_hand = True

for motor in range(2):
    pi.write(motor_pul_pins[motor], 1)
    pi.write(motor_enable_pins[motor], 0)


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


async def move(x, y):
    global right_hand

    # tmp = x
    # x = -y
    # y = tmp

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

    print(joints_curr)
    print(joints_next)

    pi.wave_clear()

    for motor in range(2):
        joint_diff = joints_next[motor] - joints_curr[motor]
        step_diff = int(joint_diff * motor_cal[motor])
        joints_curr[motor] += step_diff / motor_cal[motor]

        pulses = []

        pulses.append(pigpio.pulse(0, 1<<motor_enable_pins[motor], 10000))

        if step_diff > 0:
            pulses.append(pigpio.pulse(0, 1<<motor_dir_pins[motor], 10000))
        else:
            pulses.append(pigpio.pulse(1<<motor_dir_pins[motor], 0, 10000))

        step_total = abs(step_diff)
        step_slow = step_total / 2

        vel = min_vel[motor]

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

    save_positions()


def save_positions():
    with open(path.join(folder, 'position.json'), 'w') as f:
        json.dump(joints_curr, f, indent=4)


loc = pathlib.Path(__file__).parent.absolute()
folder = str(loc)

file = pathlib.Path('position.json')
if file.exists():
    with open(path.join(folder, 'position.json'), 'r') as f:
        joints_curr = json.loads(f.read())
else:
    save_positions()

async def start_async():
    if not args.nocal:
        cal_shoulder = asyncio.create_task(cal_joint(0))
        cal_elbow = asyncio.create_task(cal_joint(1))
        await cal_shoulder
        await cal_elbow

    save_positions()

    await move(float(args.pos[0]), float(args.pos[1]))

asyncio.run(start_async())
