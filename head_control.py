import math
import time
import argparse
import signal
import sys

import pigpio


def stop():
    pi.wave_tx_stop()
    pi.stop()

def signal_handler(sig, frame):
    print('Ctrl+C')
    stop()
    sys.exit(0)

signal.signal(signal.SIGINT, signal_handler)

pi = pigpio.pi()

def hypotenuse(a, b):
    return math.sqrt(a**2 + b**2)

curr_polar = [0, 0] # [radians, meters]
curr_dir = [1, 1] # backlash detection

# motor_enable_pins = [22, 5, 23]
# motor_dir_pins = [27, 6, 24]
# motor_pul_pins = [17, 13, 25]

motor_enable_pins = [5, 23]
motor_dir_pins = [6, 24]
motor_pul_pins = [13, 25]

motor_inch = [1, 109.5] # [total_step/radian, total_step/inch]
motor_meter = [1, 4312] # [total_step/radian, total_step/meter]

motor_backlash = [0, 0] # [extra total_step, extra total_step]

min_vel = [10, 0.5]
max_acc = [50, 5]
max_vel = [50, 5]
for motor in range(2):
    min_vel[motor] *= motor_inch[motor]
    max_vel[motor] *= motor_inch[motor]
    max_acc[motor] *= motor_inch[motor]


def move(x):

    # theta = math.atan(y / x)
    # rad = hypotenuse(x, y)
    # next_polar = [theta, rad]

    next_polar = [0, x]

    pi.wave_clear()

    for i in range(2):
        diff = next_polar[i] - curr_polar[i]
        total_step = int(diff * motor_inch[i])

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

        if curr_dir[i] != dir:
            for i in range(motor_backlash[i]):
                gap = 1 / vel
                pulses.append(pigpio.pulse(1<<motor_pul_pins[i], 0, round(gap*500000)))
                pulses.append(pigpio.pulse(0, 1<<motor_pul_pins[i], round(gap*500000)))
        curr_dir[i] = dir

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

        pulses.append(pigpio.pulse(1<<motor_enable_pins[i], 0, 100000))

        pi.wave_add_generic(pulses)

        curr_polar[i] = next_polar[i]

    wave = pi.wave_create()
    pi.wave_send_once(wave)

    print(f'cbs: {pi.wave_get_cbs()} / {pi.wave_get_max_cbs()}')
    print(f'time: {(pi.wave_get_micros()/1000000):.2f} / {pi.wave_get_max_micros()//1000000}')
    print(f'pulses: {pi.wave_get_pulses()} / {pi.wave_get_max_pulses()}')

    while pi.wave_tx_busy():
        time.sleep(0.1)

move(float(sys.argv[1]))
