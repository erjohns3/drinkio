import math
import time
import argparse
import signal
import sys

import pigpio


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
    print(f'{a}, {b}, {c} : {(a*a + b*b - c*c) / (2 * a * b)}')
    return math.acos((a*a + b*b - c*c) / (2 * a * b))

def cosine_opposite(a, b, y):
    return math.sqrt(a**2 + b**2 - 2*a*b*math.cos(y))

def cosine_adjacent(b, c, y):
    return b*math.cos(y) * math.sqrt(c**2 - b**2 * math.sin(y)**2)

len_ab = 15
len_bc = 12
len_cd = 2

len_bd = hypotenuse(len_bc, len_cd)
angle_cbd = math.atan(len_cd / len_bc)

joints_dir = [1, 1] # backlash detection
joints_curr = [0, 0]

joints_min = [0.1*math.pi, 0.1*math.pi]
joints_max = [1.9*math.pi, 1.9*math.pi]

motor_enable_pins = [5, 23]
motor_dir_pins = [6, 24]
motor_pul_pins = [13, 25]

motor_cal = [800/(2*math.pi), 1600/(2*math.pi)] # steps/radian

motor_backlash = [0, 0] # [extra total_step, extra total_step]

# min_vel = [10, 0.5]
max_acc = [1, 1]
max_vel = [2.7, 2]
for motor in range(2):
    # min_vel[motor] *= motor_cal[motor]
    max_vel[motor] *= motor_cal[motor]
    max_acc[motor] *= motor_cal[motor]

min_vel = [10,10]

right_hand = True

def move(x, y):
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

    joints_next = [shoulder, elbow]

    pi.wave_clear()

    for i in range(1):
        diff = joints_next[i] - joints_curr[i]
        total_step = int(diff * motor_cal[i])
        joints_curr[i] += total_step / motor_cal[i]

        high = 0
        low = (1<<motor_enable_pins[i])
        dir = 0
        if total_step > 0:
            high = high | (1<<motor_dir_pins[i])
            dir = 1
        else:
            low = low | (1<<motor_dir_pins[i])
            dir = -1

        pulses = []

        pulses.append(pigpio.pulse(high, low, 100000))

        total_step = abs(total_step)

        vel = min_vel[i]

        if joints_dir[i] != dir:
            for i in range(motor_backlash[i]):
                gap = 1 / vel
                pulses.append(pigpio.pulse(1<<motor_pul_pins[i], 0, round(gap*500000)))
                pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[i], round(gap*500000)))
        joints_dir[i] = dir

        slow_step = total_step / 2

        for curr_step in range(total_step):
            gap = 1 / vel
            pulses.append(pigpio.pulse(1<<motor_pul_pins[i], 0, round(gap*500000)))
            pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[i], round(gap*500000)))

            if curr_step < slow_step:
                vel += max_acc[i] * gap
            elif curr_step >= total_step - slow_step:
                vel -= max_acc[i] * gap

            if vel > max_vel[i]:
                slow_step = curr_step
                vel = max_vel[i]
            elif vel < min_vel[i]:
                vel = min_vel[i]

        # pulses.append(pigpio.pulse(1<<motor_enable_pins[i], 0, 100000))

        pi.wave_add_generic(pulses)

    wave = pi.wave_create()
    pi.wave_send_once(wave)

    print(f'cbs: {pi.wave_get_cbs()} / {pi.wave_get_max_cbs()}')
    print(f'time: {(pi.wave_get_micros()/1000000):.2f} / {pi.wave_get_max_micros()//1000000}')
    print(f'pulses: {pi.wave_get_pulses()} / {pi.wave_get_max_pulses()}')

    while pi.wave_tx_busy():
        time.sleep(0.1)

move(float(sys.argv[1]), float(sys.argv[2]))
disable()
